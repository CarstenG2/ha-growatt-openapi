"""Growatt OpenAPI: Growatt SPH inverter values and settings via the official API, portal as fallback."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import GrowattDevice, GrowattWebClient
from .battery import BatteryController
from .const import (
    CONF_API_TOKEN,
    CONF_MODEL,
    CONF_PLANT_ID,
    CONF_SERIAL,
    live_interval,
    settings_interval_seconds,
)
from .coordinator import GrowattWebCoordinator
from .openapi import OpenApiClient
from .services import async_register_services
from .source import SourceController

PLATFORMS = [Platform.SENSOR, Platform.SELECT, Platform.NUMBER]

type GrowattWebConfigEntry = ConfigEntry[GrowattWebCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: GrowattWebConfigEntry) -> bool:
    """Set up Growatt OpenAPI from a config entry."""
    # A dedicated session: the portal login lives in this session's cookie jar.
    session = async_create_clientsession(hass)
    client = GrowattWebClient(session, entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD])
    device = GrowattDevice(
        plant_id=entry.data[CONF_PLANT_ID],
        serial=entry.data[CONF_SERIAL],
        model=entry.data.get(CONF_MODEL),
    )

    def save_token(token: str) -> None:
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_API_TOKEN: token})

    source = SourceController(
        client,
        OpenApiClient(session),
        device,
        entry.data.get(CONF_API_TOKEN),
        save_token,
        settings_interval=settings_interval_seconds(entry.options),
    )
    coordinator = GrowattWebCoordinator(hass, entry, source, device, live_interval(entry.options))
    # Not async_config_entry_first_refresh: a failed first poll would make Home
    # Assistant retry the whole setup within seconds, with a fresh controller and
    # a fresh portal login each time. A failed poll leaves the sensors unavailable;
    # the controller's own backoff decides when to try again.
    await coordinator.async_refresh()
    coordinator.battery = BatteryController(hass, coordinator)
    entry.async_on_unload(coordinator.async_add_listener(coordinator.battery.notify))
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_register_services(hass)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: GrowattWebConfigEntry) -> None:
    """New poll intervals take effect through a reload."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: GrowattWebConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
