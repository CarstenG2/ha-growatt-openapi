"""Battery power limits and SOC bounds for the Growatt OpenAPI integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntityDescription,
    NumberMode,
    RestoreNumber,
)
from homeassistant.const import PERCENTAGE, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import GrowattWebConfigEntry
from .sensor import _device_info


@dataclass(frozen=True, kw_only=True)
class BatteryNumberDescription(NumberEntityDescription):
    """``field`` is the ControlState field the number sets; ``rated`` caps it at pmax."""

    field: str
    rated: bool = False


NUMBERS = (
    BatteryNumberDescription(
        key="battery_charge_limit", name="Battery charge limit", field="charge_w", rated=True,
        device_class=NumberDeviceClass.POWER, native_unit_of_measurement=UnitOfPower.WATT,
        native_min_value=0, native_step=100,
    ),
    BatteryNumberDescription(
        key="battery_discharge_limit", name="Battery discharge limit", field="discharge_w",
        rated=True, device_class=NumberDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT, native_min_value=0, native_step=100,
    ),
    BatteryNumberDescription(
        key="battery_min_soc", name="Battery minimum SOC", field="min_soc",
        native_unit_of_measurement=PERCENTAGE, native_min_value=0, native_max_value=100,
        native_step=1,
    ),
    BatteryNumberDescription(
        key="battery_max_soc", name="Battery maximum SOC", field="max_soc",
        native_unit_of_measurement=PERCENTAGE, native_min_value=0, native_max_value=100,
        native_step=1,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GrowattWebConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(BatteryNumber(entry, d) for d in NUMBERS)


class BatteryNumber(RestoreNumber):
    """A stored control value; the controller writes it to the inverter."""

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    entity_description: BatteryNumberDescription

    def __init__(self, entry: GrowattWebConfigEntry, description: BatteryNumberDescription) -> None:
        coordinator = entry.runtime_data
        self._controller = coordinator.battery
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.device.serial}_{description.key}"
        self._attr_device_info = _device_info(coordinator)

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_number_data()
        if last and last.native_value is not None:
            self._controller.restore(**{self.entity_description.field: self._cast(last.native_value)})
        self.async_on_remove(self._controller.add_listener(self.async_write_ha_state))

    def _cast(self, value: float) -> float | int:
        return value if self.entity_description.rated else int(value)

    @property
    def available(self) -> bool:
        return not self.entity_description.rated or self._controller.rated_w is not None

    @property
    def native_max_value(self) -> float:
        if self.entity_description.rated:
            return self._controller.rated_w or 0
        return self.entity_description.native_max_value

    @property
    def native_value(self) -> float:
        return getattr(self._controller.state, self.entity_description.field)

    async def async_set_native_value(self, value: float) -> None:
        await self._controller.set_value(**{self.entity_description.field: self._cast(value)})
