"""Applies the battery control state (select and number entities) to the inverter."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.util import dt as dt_util

from .api import GrowattError
from .control import ControlState, inverter_mode, plan
from .coordinator import GrowattWebCoordinator

_LOGGER = logging.getLogger(__name__)

# A limit change arrives right before the mode change that uses it; one write covers both.
LIMIT_COOLDOWN = 3.0
# "[10001] Set Parameter Failure" came once right after a Home Assistant start and
# the same write succeeded on the next attempt.
BUSY_CODE = "[10001]"
BUSY_RETRY_DELAY = 5.0


class BatteryController:
    """Holds the wanted state and writes only the SPH settings that changed."""

    def __init__(self, hass: HomeAssistant, coordinator: GrowattWebCoordinator) -> None:
        self.coordinator = coordinator
        self.state = ControlState()
        self.last_write: datetime | None = None
        self.last_error: str | None = None
        self._written: dict[str, list[str]] = {}
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []
        self._debouncer = Debouncer(
            hass, _LOGGER, cooldown=LIMIT_COOLDOWN, immediate=False, function=self._apply_logged
        )

    @property
    def rated_w(self) -> float | None:
        data = self.coordinator.data
        value = data.settings.get("pmax") if data else None
        return float(value) if value not in (None, "", 0, "0") else None

    @property
    def inverter_mode(self) -> str | None:
        data = self.coordinator.data
        return inverter_mode(data.settings) if data else None

    def restore(self, **values) -> None:
        """Take over a restored entity value without writing."""
        self.state = replace(self.state, **values)

    async def set_mode(self, mode: str) -> None:
        """Write now: the select shows the mode only once the inverter took it."""
        self._debouncer.async_cancel()
        await self._apply(replace(self.state, mode=mode))

    async def set_value(self, **values) -> None:
        """Store a limit or SOC bound; written shortly after unless the mode write comes first."""
        self.state = replace(self.state, **values)
        self.notify()
        await self._debouncer.async_call()

    async def _apply_logged(self) -> None:
        try:
            await self._apply(self.state)
        except HomeAssistantError as err:
            _LOGGER.warning("%s", err)

    async def _apply(self, state: ControlState) -> None:
        rated = self.rated_w
        if rated is None:
            raise HomeAssistantError("Growatt rated power (pmax) not read yet; battery control waits")
        async with self._lock:
            try:
                for type_id, params in plan(state, rated):
                    if self._written.get(type_id) == params:
                        continue
                    await self._write(type_id, params)
                    self._written[type_id] = params
            except GrowattError as err:
                self.last_error = f"{type(err).__name__}: {err}"
                self.notify()
                raise HomeAssistantError(f"Growatt battery control failed: {err}") from err
            self.state = state
            self.last_write = dt_util.utcnow()
            self.last_error = None
            self.notify()

    async def _write(self, type_id: str, params: list[str]) -> None:
        try:
            await self.coordinator.source.write(type_id, params)
        except GrowattError as err:
            if BUSY_CODE not in str(err):
                raise
            _LOGGER.info("Growatt write %s refused (%s), retrying once", type_id, err)
            await asyncio.sleep(BUSY_RETRY_DELAY)
            await self.coordinator.source.write(type_id, params)

    @callback
    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def notify(self) -> None:
        """Refresh the control entities (also after every poll: pmax and the inverter mode)."""
        for listener in list(self._listeners):
            listener()
