"""Client de l'interface web Okofen. Ne dépend pas de Home Assistant."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Any

import aiohttp
from yarl import URL

CLOCK_VAR = "CAPPL:LOCAL.L_fernwartung_datum_zeit_sek"
_LOGGER = logging.getLogger(__name__)
SESSION_MAX_AGE = 240  # s ; le script se reconnectait après 5 min


class OkofenError(Exception):
    """Erreur de communication ou de réponse."""


def decode(item: dict[str, Any]) -> float | str:
    """Applique le diviseur, puis la liste de libellés s'il y en a une."""
    try:
        number = float(item["value"]) / float(item.get("divisor") or 1)
        texts = item.get("formatTexts")
        if texts:
            return texts.split("|")[int(number)]
    except (KeyError, ValueError, IndexError, ZeroDivisionError) as err:
        raise OkofenError(f"Valeur illisible : {item}") from err
    return number


class OkofenClient:
    """La session doit utiliser CookieJar(unsafe=True) : l'hôte est une IP."""

    def __init__(self, session: aiohttp.ClientSession, host: str,
                 port: str, username: str, password: str) -> None:
        self._session = session
        self._base = f"http://{host}:{port}"
        self._credentials = {
            "username": username,
            "password": password,
            "language": "fr",
            "submit": "Accès",
        }
        self._logged_at: float | None = None
        self._lock = asyncio.Lock()

    async def _login(self) -> None:
        self._session.cookie_jar.clear()
        _LOGGER.debug("Tentative de connexion à %s/index.cgi", self._base)
        async with self._session.post(
            f"{self._base}/index.cgi", data=self._credentials,
            allow_redirects=False,
            headers={"User-Agent": "Mozilla/5.0"},
        ) as resp:
            _LOGGER.debug(
                "Réponse de connexion de %s : statut=%s, cookies=%s",
                self._base,
                resp.status,
                len(resp.cookies),
            )
            if resp.status >= 400 or not resp.cookies:
                raise OkofenError("Connexion refusée par la chaudière")
        self._logged_at = time.monotonic()

    async def _post(self, query: str, payload: Any) -> str:
        # encoded=True conserve le %26 exactement comme le script bash
        _LOGGER.debug("Requête vers %s/?%s", self._base, query)
        async with self._session.post(
            URL(f"{self._base}/?{query}", encoded=True),
            data=json.dumps(payload, separators=(",", ":")).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded",
                     "Accept-Language": "fr"},
        ) as resp:
            _LOGGER.debug("Réponse de %s/?%s : statut=%s", self._base, query,
                          resp.status)
            resp.raise_for_status()
            raw = await resp.read()
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("latin-1")

    async def _request(self, query: str, payload: Any, is_read: bool) -> Any:
        async with self._lock:
            for attempt in (1, 2):
                try:
                    async with asyncio.timeout(15):
                        if (self._logged_at is None
                                or time.monotonic() - self._logged_at > SESSION_MAX_AGE):
                            await self._login()
                        text = await self._post(query, payload)
                    if not is_read:
                        return text
                    data = json.loads(text)
                    if not isinstance(data, list) or len(data) != len(payload):
                        raise OkofenError("Réponse inattendue")
                    return data
                except (aiohttp.ClientError, TimeoutError, ValueError, OkofenError) as err:
                    self._logged_at = None  # reconnexion au prochain essai
                    _LOGGER.debug(
                        "Echec de la communication avec %s (tentative %s/2) : %s",
                        self._base,
                        attempt,
                        err,
                        exc_info=True,
                    )
                    if attempt == 2:
                        raise OkofenError(str(err) or type(err).__name__) from err

    async def read(self, names: list[str]) -> dict[str, dict[str, Any]]:
        data = await self._request("action=get%26attr=1", names, True)
        # à défaut de champ "name", on se fie à l'ordre de la demande
        return {item.get("name", name): item for name, item in zip(names, data)}

    async def set_value(self, name: str, value: str) -> None:
        """Écrit une variable, puis relit pour vérifier que c'est appliqué."""
        await self._request("action=set", {name: value}, False)
        await asyncio.sleep(2)
        item = (await self.read([name]))[name]
        if str(item.get("value")) != value:
            self._logged_at = None
            raise OkofenError(f"La chaudière n'a pas appliqué {name}={value}")

    async def _clock_error(self, now: datetime, started: float) -> float:
        """Heure locale attendue moins heure de la chaudière, en secondes."""
        item = (await self.read([CLOCK_VAR]))[CLOCK_VAR]
        try:
            raw = int(float(item["value"]))
        except (KeyError, ValueError) as err:
            raise OkofenError("Horloge illisible") from err
        local = now.timestamp() + now.utcoffset().total_seconds()
        return local + (time.monotonic() - started) - raw

    async def _set_clock(self, value: int, offset: int) -> None:
        await self._request("action=set", {
            "CAPPL:LOCAL.L_fernwartung_uhrzeit_neu": str(value),
            "CAPPL:LOCAL.L_fernwartung_setze_uhrzeit": str(offset // 3600),
        }, False)

    async def sync_clock(self, now: datetime, tolerance: int = 30) -> float:
        """Recale l'horloge, relit, puis corrige l'écart restant.

        Renvoie l'écart constaté avant recalage, en secondes.
        """
        started = time.monotonic()
        offset = int(now.utcoffset().total_seconds())
        drift = await self._clock_error(now, started)
        if abs(drift) <= tolerance:
            return abs(drift)
        # premier essai : la chaudière semble ajouter 2 h à la valeur reçue
        value = int(now.timestamp()) + offset - 7200
        await self._set_clock(value, offset)
        await asyncio.sleep(3)
        error = await self._clock_error(now, started)
        if abs(error) > tolerance:
            value += round(error)
            await self._set_clock(value, offset)
            await asyncio.sleep(3)
            left = await self._clock_error(now, started)
            if abs(left) > tolerance:
                raise OkofenError(f"Recalage en échec, écart restant {left:.0f} s")
        _LOGGER.info("Décalage appliqué par la chaudière : %.0f s (UTC%+d)",
                     now.timestamp() + offset - value, offset // 3600)
        return abs(drift)
