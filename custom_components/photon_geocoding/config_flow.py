"""Config flow for Photon Geocoding integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import aiohttp_client, selector

from .client import PhotonClient, PhotonClientError, normalize_base_url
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
    SUPPORTED_LANGUAGES,
)


def _build_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_BASE_URL, default=defaults.get(CONF_BASE_URL, DEFAULT_BASE_URL)): str,
            vol.Required(CONF_LANGUAGE, default=defaults.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=SUPPORTED_LANGUAGES,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(CONF_RADIUS, default=defaults.get(CONF_RADIUS, DEFAULT_RADIUS)): vol.All(
                vol.Coerce(float), vol.Range(min=0.1, max=50.0)
            ),
            vol.Optional(
                CONF_TRACKED_ENTITIES,
                default=defaults.get(CONF_TRACKED_ENTITIES, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["person", "device_tracker"],
                    multiple=True,
                )
            ),
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(vol.Coerce(int), vol.Range(min=30, max=86400)),
        }
    )


class PhotonGeocodingConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Photon Geocoding."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                base_url = normalize_base_url(user_input[CONF_BASE_URL])
                session = aiohttp_client.async_get_clientsession(self.hass)
                client = PhotonClient(
                    session=session,
                    base_url=base_url,
                    language=user_input[CONF_LANGUAGE],
                    radius=float(user_input[CONF_RADIUS]),
                )
                await client.check_connection()
            except ValueError:
                errors[CONF_BASE_URL] = "invalid_url"
            except PhotonClientError:
                errors["base"] = "cannot_connect"
            else:
                user_input[CONF_BASE_URL] = base_url
                return self.async_create_entry(title=f"Photon ({base_url})", data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=_build_schema(user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> PhotonGeocodingOptionsFlow:
        return PhotonGeocodingOptionsFlow(config_entry)


class PhotonGeocodingOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Photon Geocoding."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        current = {**self._config_entry.data, **self._config_entry.options}

        if user_input is not None:
            try:
                base_url = normalize_base_url(user_input[CONF_BASE_URL])
                session = aiohttp_client.async_get_clientsession(self.hass)
                client = PhotonClient(
                    session=session,
                    base_url=base_url,
                    language=user_input[CONF_LANGUAGE],
                    radius=float(user_input[CONF_RADIUS]),
                )
                await client.check_connection()
            except ValueError:
                errors[CONF_BASE_URL] = "invalid_url"
            except PhotonClientError:
                errors["base"] = "cannot_connect"
            else:
                user_input[CONF_BASE_URL] = base_url
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=_build_schema(user_input or current),
            errors=errors,
        )
