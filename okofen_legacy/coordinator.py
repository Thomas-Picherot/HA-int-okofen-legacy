"""Interrogation périodique de la chaudière."""
from __future__ import annotations

import logging
import time
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import OkofenClient, OkofenError, decode
from .const import CONF_SYNC_CLOCK, DOMAIN, SCAN_INTERVAL_SECONDS, SENSORS

_LOGGER = logging.getLogger(__name__)


class OkofenCoordinator(DataUpdateCoordinator[dict[str, float | str]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: OkofenClient) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.client = client
        self.options: list[str] = []  # libellés du mode chauffage
        self._last_correction = float("-inf")

    async def _async_update_data(self) -> dict[str, float | str]:
        try:
            raw = await self.client.read([var for var, _ in SENSORS.values()])
            data = {key: decode(raw[var]) for key, (var, _) in SENSORS.items()}
            self.options = raw[SENSORS["mode_chauffage"][0]]["formatTexts"].split("|")
        except (OkofenError, KeyError) as err:
            raise UpdateFailed(f"Lecture impossible : {err}") from err
        await self._check_clock()
        return data

    async def _check_clock(self) -> None:
        # au plus une correction par heure, pour éviter de boucler
        if not self.config_entry.data.get(CONF_SYNC_CLOCK):
            return
        if time.monotonic() - self._last_correction < 3600:
            return
        try:
            drift = await self.client.sync_clock(dt_util.now())
        except OkofenError as err:
            self._last_correction = time.monotonic()  # pas de réécriture en boucle
            _LOGGER.warning("Horloge non vérifiée : %s", err)
            return
        if drift > 30:
            self._last_correction = time.monotonic()
            _LOGGER.warning("Horloge recalée (écart de %.0f s)", drift)
