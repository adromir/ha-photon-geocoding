"""The Photon Geocoding integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import aiohttp_client
import homeassistant.helpers.config_validation as cv

from .client import PhotonClient, PhotonClientError
from .const import (
    CONF_BASE_URL,
    CONF_LANGUAGE,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_TRACKED_ENTITIES,
    DEFAULT_BASE_URL,
    DEFAULT_LANGUAGE,
    DEFAULT_RADIUS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    SERVICE_FORWARD,
    SERVICE_REVERSE,
)
from .coordinator import PhotonGeocodingCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]

REVERSE_SCHEMA = vol.Schema(
    {
        vol.Required("latitude"): vol.Coerce(float),
        vol.Required("longitude"): vol.Coerce(float),
        vol.Optional("language"): cv.string,
        vol.Optional("radius"): vol.Coerce(float),
    }
)

FORWARD_SCHEMA = vol.Schema(
    {
        vol.Required("query"): cv.string,
        vol.Optional("language"): cv.string,
        vol.Optional("limit", default=5): vol.All(vol.Coerce(int), vol.Range(min=1, max=20)),
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Photon Geocoding from a config entry."""
    cfg = {**entry.data, **entry.options}
    session = aiohttp_client.async_get_clientsession(hass)
    client = PhotonClient(
        session=session,
        base_url=cfg.get(CONF_BASE_URL, DEFAULT_BASE_URL),
        language=cfg.get(CONF_LANGUAGE, DEFAULT_LANGUAGE),
        radius=float(cfg.get(CONF_RADIUS, DEFAULT_RADIUS)),
    )
    coordinator = PhotonGeocodingCoordinator(
        hass=hass,
        client=client,
        tracked_entities=list(cfg.get(CONF_TRACKED_ENTITIES, [])),
        scan_interval=int(cfg.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
    )
    await coordinator.async_load_cache()
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _async_register_services(hass)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, SERVICE_REVERSE)
            hass.services.async_remove(DOMAIN, SERVICE_FORWARD)
    return unload_ok


def _get_active_client(hass: HomeAssistant) -> PhotonClient:
    coordinators: dict[str, PhotonGeocodingCoordinator] = hass.data.get(DOMAIN, {})
    if not coordinators:
        raise HomeAssistantError("Photon Geocoding is not configured")
    return next(iter(coordinators.values())).client


def _async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_REVERSE):
        return

    async def handle_reverse(call: ServiceCall) -> ServiceResponse:
        client = _get_active_client(hass)
        try:
            result = await client.reverse(
                latitude=call.data["latitude"],
                longitude=call.data["longitude"],
                language=call.data.get("language"),
                radius=call.data.get("radius"),
            )
        except PhotonClientError as err:
            raise HomeAssistantError(str(err)) from err
        return dict(result)

    async def handle_forward(call: ServiceCall) -> ServiceResponse:
        client = _get_active_client(hass)
        try:
            results = await client.forward(
                query=call.data["query"],
                language=call.data.get("language"),
                limit=call.data.get("limit", 5),
            )
        except (PhotonClientError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err
        return {"results": results}

    hass.services.async_register(
        DOMAIN,
        SERVICE_REVERSE,
        handle_reverse,
        schema=REVERSE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_FORWARD,
        handle_forward,
        schema=FORWARD_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
