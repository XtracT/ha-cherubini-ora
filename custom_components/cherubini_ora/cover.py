"""Expose each ORA as a native awning cover."""

from homeassistant.components.cover import (
    ATTR_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN, OraCoordinator, motor_id

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    known = set()

    @callback
    def add_new():
        new = coordinator.data.keys() - known
        if new:
            known.update(new)
            async_add_entities(
                [OraCover(coordinator, key, entry.options) for key in sorted(new)]
            )

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class OraCover(CoordinatorEntity[OraCoordinator], CoverEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = CoverDeviceClass.AWNING
    _attr_supported_features = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
        | CoverEntityFeature.SET_POSITION
    )

    def __init__(self, coordinator, key, options):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = motor_id(key)
        self.inverted = self._attr_unique_id in options.get("inverted", [])
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._attr_unique_id)},
            name=coordinator.data[key].name,
            manufacturer="Cherubini",
            model="ORA WRX",
        )

    @property
    def available(self):
        motor = self.coordinator.data.get(self.key)
        return super().available and motor is not None and motor.online

    @property
    def current_cover_position(self):
        motor = self.coordinator.data.get(self.key)
        if motor is None:
            return None
        return 100 - motor.position if self.inverted else motor.position

    @property
    def is_closed(self):
        pos = self.current_cover_position
        return None if pos is None else pos == 0

    async def async_open_cover(self, **kwargs):
        await self._move(100)

    async def async_close_cover(self, **kwargs):
        await self._move(0)

    async def async_set_cover_position(self, **kwargs):
        await self._move(kwargs[ATTR_POSITION])

    async def async_stop_cover(self, **kwargs):
        await self.coordinator.move(self.key, None)

    async def _move(self, position):
        await self.coordinator.move(
            self.key, 100 - position if self.inverted else position
        )
