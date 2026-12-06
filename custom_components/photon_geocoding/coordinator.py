"""DataUpdateCoordinator for tracking person and device_tracker addresses."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import PhotonClient, PhotonClientError
from .const import DOMAIN, STORAGE_KEY, STORAGE_VERSION

_LOGGER = logging.getLogger(__name__)


class PhotonGeocodingCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Coordinate reverse geocoding for configured person/device_tracker entities."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: PhotonClient,
        tracked_entities: list[str],
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.tracked_entities = tracked_entities
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)

    async def async_load_cache(self) -> None:
        """Restore persisted geocoding cache from Home Assistant storage."""
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            for key, value in stored.items():
                if isinstance(value, dict) and "data" in value:
                    self.client.cache._entries[key] = value

    async def async_save_cache(self) -> None:
        """Persist current geocoding cache to Home Assistant storage."""
        await self._store.async_save(self.client.cache.export_data())

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        results: dict[str, dict[str, Any]] = dict(self.data or {})
        cache_dirty = False

        for entity_id in self.tracked_entities:
            state = self.hass.states.get(entity_id)
            if state is None:
                continue
            lat = state.attributes.get("latitude")
            lon = state.attributes.get("longitude")
            if lat is None or lon is None:
                continue
            try:
                resolved = await self.client.reverse(float(lat), float(lon))
                resolved["source_entity"] = entity_id
                results[entity_id] = resolved
                if not resolved.get("cached"):
                    cache_dirty = True
            except PhotonClientError as err:
                _LOGGER.warning("Photon reverse lookup failed for %s: %s", entity_id, err)
                if entity_id not in results:
                    raise UpdateFailed(str(err)) from err

        if cache_dirty:
            await self.async_save_cache()

        return results
