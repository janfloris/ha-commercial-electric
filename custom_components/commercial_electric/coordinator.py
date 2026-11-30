
"""Data update coordinator for Commercial Electric."""

import logging

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import ConfigEntryAuthFailed

from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import CommercialElectricAPI
from .mqtt_client import CommercialElectricMQTT

from .const import (
    DOMAIN,
    UPDATE_INTERVAL,
    ATTR_ON_OFF,
)

from .exceptions import (
    AuthenticationError,
    CommercialElectricError,
    DeviceUnavailableError,
    MQTTConnectionError,
)


_LOGGER = logging.getLogger(__name__)


class CommercialElectricCoordinator(DataUpdateCoordinator):
    """Coordinate Commercial Electric device updates."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: CommercialElectricAPI,
        mqtt_client: CommercialElectricMQTT,
    ):

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )

        self.api = api
        self.mqtt_client = mqtt_client

    async def _async_update_data(self) -> dict:
        """Retrieve the latest device states."""

        try:

            devices = await self.hass.async_add_executor_job(
                self.api.discover_devices
            )

        except AuthenticationError as error:

            raise ConfigEntryAuthFailed(
                "Commercial Electric authentication failed"
            ) from error

        except CommercialElectricError as error:

            raise UpdateFailed(
                f"Unable to retrieve devices: {error}"
            ) from error

        return {
            device["devId"]: device
            for device in devices
            if device.get("devId")
        }

    def get_device(self, device_id: str) -> dict:
        """Return a device from the coordinator cache."""

        device = (self.data or {}).get(device_id)

        if device is None:
            raise DeviceUnavailableError(
                "Device is unavailable"
            )

        return device

    def get_switches(self) -> list[dict]:
        """Return devices supporting switch control."""

        return [
            device
            for device in (self.data or {}).values()
            if ATTR_ON_OFF in (device.get("attr") or {})
        ]

    def _set_device_state(
        self,
        device: dict,
        turn_on: bool,
    ):
        """Execute a blocking device control operation."""

        if not self.mqtt_client.is_connected:

            self.mqtt_client.reconnect()

        if turn_on:

            self.mqtt_client.turn_on(device)

        else:

            self.mqtt_client.turn_off(device)

    async def async_set_device_state(
        self,
        device_id: str,
        turn_on: bool,
    ):
        """Change a device state and refresh coordinator data."""

        device = self.get_device(device_id)

        if not device.get("online"):
            raise DeviceUnavailableError(
                "Device is offline"
            )

        try:

            await self.hass.async_add_executor_job(
                self._set_device_state,
                device,
                turn_on,
            )

        except MQTTConnectionError:

            _LOGGER.warning(
                "MQTT connection unavailable during control"
            )

            raise

        await self.async_request_refresh()
