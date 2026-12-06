"""Sensor platform for Photon Geocoding tracked entities."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PhotonGeocodingCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Photon address sensors for tracked person/device_tracker entities."""
    coordinator: PhotonGeocodingCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        PhotonAddressSensor(coordinator, entry.entry_id, entity_id)
        for entity_id in coordinator.tracked_entities
    ]
    async_add_entities(entities)


class PhotonAddressSensor(CoordinatorEntity[PhotonGeocodingCoordinator], SensorEntity):
    """Sensor exposing the reverse-geocoded address of a tracked entity."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:map-marker-radius"

    def __init__(
        self,
        coordinator: PhotonGeocodingCoordinator,
        entry_id: str,
        tracked_entity_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._tracked_entity_id = tracked_entity_id
        slug = tracked_entity_id.replace(".", "_")
        self._attr_unique_id = f"{entry_id}_{slug}_address"
        self._attr_name = f"{tracked_entity_id.split('.', 1)[-1].replace('_', ' ').title()} Address"

    @property
    def native_value(self) -> str | None:
        data = (self.coordinator.data or {}).get(self._tracked_entity_id)
        return data.get("formatted") if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = (self.coordinator.data or {}).get(self._tracked_entity_id)
        if not data:
            return {"source_entity": self._tracked_entity_id}
        return dict(data)
