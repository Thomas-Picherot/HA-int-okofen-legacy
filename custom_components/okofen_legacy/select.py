"""Choix du mode de chauffage."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import OkofenError
from .const import DOMAIN, SENSORS


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([HeatingModeSelect(entry.runtime_data, entry)])


class HeatingModeSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "mode_chauffage"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_select_mode_chauffage"
        self.entity_id = "select.pellematic_mode_chauffage"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def options(self) -> list[str]:
        return self.coordinator.options

    @property
    def current_option(self) -> str:
        return self.coordinator.data["mode_chauffage"]

    async def async_select_option(self, option: str) -> None:
        try:
            await self.coordinator.client.set_value(
                SENSORS["mode_chauffage"][0], str(self.options.index(option)))
        except OkofenError as err:
            raise HomeAssistantError(f"Changement de mode impossible : {err}") from err
        await self.coordinator.async_request_refresh()
