"""Cherubini ORA WRX cloud integration."""

import logging
from datetime import timedelta
from time import monotonic

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import LoginError, MetaClient, MetaError, Motor

DOMAIN = "cherubini_ora"
PLATFORMS = [Platform.COVER]
IDLE = timedelta(seconds=60)
MOVING = timedelta(seconds=3)
_LOGGER = logging.getLogger(__name__)


def client_for(hass, data):
    return MetaClient(
        async_get_clientsession(hass), data[CONF_USERNAME], data[CONF_PASSWORD]
    )


class OraCoordinator(DataUpdateCoordinator[dict[str, Motor]]):
    def __init__(self, hass, entry, client):
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=IDLE
        )
        self.client = client
        self.pending = {}
        self.busy = set()
        self._latest_command = {}

    async def _async_update_data(self):
        try:
            motors = await self.client.dashboard()
        except LoginError as err:
            raise ConfigEntryAuthFailed("Check the META system login") from err
        except MetaError as err:
            self.pending.clear()
            self.update_interval = IDLE
            raise UpdateFailed(str(err)) from err
        now = monotonic()
        for key, (target, deadline) in list(self.pending.items()):
            if (
                key not in motors
                or not motors[key].online
                or now >= deadline
                or motors[key].position == target
            ):
                del self.pending[key]
        self.update_interval = MOVING if self.pending else IDLE
        return motors

    async def move(self, key: str, level: int | None):
        motor = self.data.get(key)
        if not motor or not motor.online or not self.last_update_success:
            raise HomeAssistantError("Awning unavailable")
        if level is not None and (key in self.busy or key in self._latest_command):
            raise HomeAssistantError("A command is already in progress")
        if level is not None:
            self.busy.add(key)
        # Stop can overtake a movement. Only the newest request owns polling.
        request = object()
        self._latest_command[key] = request
        try:
            await self.client.command(motor, level)
        except MetaError as err:
            if self._latest_command.get(key) is request:
                self.pending.pop(key, None)
            self.config_entry.async_create_background_task(
                self.hass, self.async_refresh(), "Check ORA after command failure"
            )
            raise HomeAssistantError(
                "Command unconfirmed. Check the actual position."
            ) from err
        finally:
            latest = self._latest_command.get(key) is request
            if latest:
                del self._latest_command[key]
            if level is not None:
                self.busy.discard(key)
        if not latest:
            return
        target = 100 if level == 99 else level
        self.pending[key] = (target, monotonic() + (12 if level is None else 120))
        self.update_interval = MOVING
        self.config_entry.async_create_background_task(
            self.hass, self.async_refresh(), "Refresh ORA position"
        )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Reuse the validated session so setup does not displace another login.
    client = hass.data.setdefault(DOMAIN, {}).pop(entry.unique_id, None)
    coordinator = OraCoordinator(hass, entry, client or client_for(hass, entry.data))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def motor_id(key):
    from hashlib import sha256

    return sha256(key.encode()).hexdigest()
