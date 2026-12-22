"""Battery mode select for the Growatt OpenAPI integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import GrowattWebConfigEntry
from .control import MODES
from .sensor import _device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GrowattWebConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([BatteryModeSelect(entry)])


class BatteryModeSelect(SelectEntity, RestoreEntity):
    """The battery operating mode. Shows a new mode only after the inverter accepted it."""

    _attr_has_entity_name = True
    _attr_name = "Battery mode"
    _attr_options = list(MODES)

    def __init__(self, entry: GrowattWebConfigEntry) -> None:
        self._controller = entry.runtime_data.battery
        coordinator = entry.runtime_data
        self._attr_unique_id = f"{coordinator.device.serial}_battery_mode"
        self._attr_device_info = _device_info(coordinator)

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        if last and last.state in MODES:
            self._controller.restore(mode=last.state)
        self.async_on_remove(self._controller.add_listener(self.async_write_ha_state))

    @property
    def current_option(self) -> str:
        return self._controller.state.mode

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        c = self._controller
        return {
            "inverter_mode": c.inverter_mode,
            "last_write": c.last_write.isoformat() if c.last_write else None,
            "last_error": c.last_error,
        }

    async def async_select_option(self, option: str) -> None:
        await self._controller.set_mode(option)
