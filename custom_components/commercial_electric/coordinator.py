
"""Data update coordinator for Commercial Electric."""

import logging
import asyncio
import threading
import time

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
    STATE_ON,
    STATE_OFF,
)

from .exceptions import (
    AuthenticationError,
    CommercialElectricError,
    DeviceUnavailableError,
    MQTTConnectionError,
    MQTTAuthenticationError,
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

        # Protect blocking cloud operations.
        self._operation_lock = threading.RLock()

        # Serialize asynchronous polling and switch operations.
        self._async_operation_lock = asyncio.Lock()

        self._next_recovery = 0.0

    def _recover_connection(self):
        """Recover authentication and MQTT outside the event loop."""
        if time.monotonic() < self._next_recovery:
            raise MQTTConnectionError("Cloud recovery is cooling down")
        self._next_recovery = time.monotonic() + 60
        self.mqtt_client.disconnect()
        self.api.recover_authentication()
        try:
            self.mqtt_client.connect()
        except MQTTAuthenticationError:
            # Refresh may not rotate the MQTT password.
            self.api.login()
            self.mqtt_client.reconnect()
        self._next_recovery = 0.0
        _LOGGER.info("Commercial Electric cloud connection recovered")

    def _ensure_mqtt(self):
        if self.mqtt_client.authentication_rejected:
            self._recover_connection()
        elif not self.mqtt_client.credentials_current:
            try:
                self.mqtt_client.reconnect()
            except MQTTAuthenticationError:
                self._recover_connection()
        elif not self.mqtt_client.is_connected:
            try:
                self.mqtt_client.connect()
            except MQTTAuthenticationError:
                self._recover_connection()

    def _discover_devices(self):
        """Discover devices and recover invalid cloud sessions."""

        with self._operation_lock:

            # Check for rejected MQTT credentials before HTTP polling.
            if (
                self.mqtt_client.authentication_rejected
                or not self.api.is_authenticated
            ):
                _LOGGER.warning(
                    "Invalid cloud session detected; "
                    "attempting automatic recovery"
                )

                self._recover_connection()

            try:
                devices = self.api.discover_devices()

            except AuthenticationError:

                _LOGGER.warning(
                    "HTTP authentication failed; "
                    "attempting automatic recovery"
                )

                self._recover_connection()

                devices = self.api.discover_devices()

            # A temporary MQTT failure should not prevent HTTP monitoring.
            try:
                self._ensure_mqtt()

            except MQTTAuthenticationError:
                # Authentication failures must not be silently ignored.
                raise

            except MQTTConnectionError:
                _LOGGER.warning(
                    "MQTT temporarily unavailable; "
                    "continuing with HTTP device monitoring"
                )

            return devices

    def _get_current_device(self, device_id):
        with self._operation_lock:
            return self.api.get_device(device_id)

    async def _async_update_data(self) -> dict:
        """Retrieve the latest device states."""

        async with self._async_operation_lock:

            try:

                devices = await self.hass.async_add_executor_job(
                    self._discover_devices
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

        with self._operation_lock:
            if not self.api.is_authenticated:
                self._recover_connection()
            self._ensure_mqtt()
            if turn_on:
                self.mqtt_client.turn_on(device)
            else:
                self.mqtt_client.turn_off(device)


    async def async_set_device_state(
        self,
        device_id: str,
        turn_on: bool,
    ):
        """Serialize device control and state synchronization."""

        async with self._async_operation_lock:

            confirmed = await self._async_set_device_state_locked(
                device_id,
                turn_on,
            )

        # Request a refresh only after releasing the lock.
        if not confirmed:
            await self.async_request_refresh()


    async def _async_set_device_state_locked(
        self,
        device_id: str,
        turn_on: bool,
    ) -> bool:
        """Change device state while holding the async lock."""

        device = self.get_device(device_id)

        if not device.get("online"):
            raise DeviceUnavailableError(
                "Device is offline"
            )

        expected_state = STATE_ON if turn_on else STATE_OFF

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

        # Update the cached state after successful MQTT acknowledgement.
        updated_data = dict(self.data or {})

        updated_device = dict(
            updated_data.get(device_id, device)
        )

        updated_attributes = dict(
            updated_device.get("attr") or {}
        )

        updated_attributes[ATTR_ON_OFF] = str(expected_state)

        updated_device["attr"] = updated_attributes

        updated_data[device_id] = updated_device

        self.async_set_updated_data(updated_data)

        # Allow the cloud service time to synchronize.
        for attempt in range(5):

            await asyncio.sleep(2)

            try:

                current_device = (
                    await self.hass.async_add_executor_job(
                        self._get_current_device,
                        device_id,
                    )
                )

            except CommercialElectricError as error:

                _LOGGER.debug(
                    "State verification failed: %s",
                    error,
                )

                continue

            attributes = current_device.get("attr") or {}

            actual_state = attributes.get(ATTR_ON_OFF)

            if str(actual_state) == str(expected_state):

                updated_data = dict(self.data or {})

                updated_data[device_id] = current_device

                self.async_set_updated_data(updated_data)

                _LOGGER.debug(
                    "Device state confirmed after %d attempts",
                    attempt + 1,
                )

                return True

        _LOGGER.warning(
            "Cloud did not confirm the requested device state"
        )

        return False

