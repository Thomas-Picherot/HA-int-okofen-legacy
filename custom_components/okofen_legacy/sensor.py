"""Capteurs."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SENSORS


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities(
        OkofenSensor(entry.runtime_data, entry, key, is_temp)
        for key, (_, is_temp) in SENSORS.items())


class OkofenSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key: str, is_temp: bool) -> None:
        super().__init__(coordinator)
        self._key = key
        self.entity_id = f"sensor.pellematic_{key}"  # garde l'historique
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="ÖkoFEN", name="Chaudière Okofen")
        if is_temp:
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    @property
    def native_value(self):
        return self.coordinator.data[self._key]
