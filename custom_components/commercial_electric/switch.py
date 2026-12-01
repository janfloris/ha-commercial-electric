
"""Switch platform for Commercial Electric."""

from typing import Any

from homeassistant.components.switch import (
    SwitchEntity,
    SwitchDeviceClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import (
    AddEntitiesCallback,
)
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
)

from .const import (
    DOMAIN,
    MANUFACTURER,
    ATTR_ON_OFF,
    STATE_ON,
    STATE_OFF,
)

from .coordinator import CommercialElectricCoordinator
from .exceptions import CommercialElectricError


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
):
    """Set up Commercial Electric switch entities."""

    coordinator = hass.data[DOMAIN][entry.entry_id]

    known_devices = set()

    def add_new_devices():
        """Add newly discovered switchable devices."""

        new_entities = []

        for device in coordinator.get_switches():

            device_id = device["devId"]

            if device_id in known_devices:
                continue

            known_devices.add(device_id)

            new_entities.append(
                CommercialElectricSwitch(
                    coordinator,
                    device_id,
                )
            )

        if new_entities:
            async_add_entities(new_entities)

    add_new_devices()

    entry.async_on_unload(
        coordinator.async_add_listener(
            add_new_devices
        )
    )


class CommercialElectricSwitch(
    CoordinatorEntity,
    SwitchEntity,
):
    """Representation of a Commercial Electric smart plug."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = SwitchDeviceClass.OUTLET

    def __init__(
        self,
        coordinator: CommercialElectricCoordinator,
        device_id: str,
    ):

        super().__init__(coordinator)

        self._device_id = device_id

        self._attr_unique_id = device_id

        device = coordinator.get_device(device_id)

        self._attr_device_info = DeviceInfo(
            identifiers={
                (DOMAIN, device_id),
            },
            name=device.get("name") or "Smart Plug",
            manufacturer=MANUFACTURER,
            model=device.get("devType") or "Smart Plug",
            suggested_area=device.get("homeName"),
        )

    @property
    def device(self) -> dict:
        """Return the latest cached device information."""

        return (
            self.coordinator.data or {}
        ).get(self._device_id, {})

    @property
    def available(self) -> bool:
        """Return whether the device is available."""

        return (
            super().available
            and bool(self.device)
            and self.device.get("online") is True
        )

    @property
    def is_on(self) -> bool | None:
        """Return the current switch state."""

        attributes = self.device.get("attr") or {}

        state = str(attributes.get(ATTR_ON_OFF))

        if state == str(STATE_ON):
            return True

        if state == str(STATE_OFF):
            return False

        return None

    async def async_turn_on(self, **kwargs: Any):
        """Turn the smart plug on."""

        try:

            await self.coordinator.async_set_device_state(
                self._device_id,
                True,
            )

        except CommercialElectricError as error:

            raise HomeAssistantError(
                f"Unable to turn on smart plug: {error}"
            ) from error

    async def async_turn_off(self, **kwargs: Any):
        """Turn the smart plug off."""

        try:

            await self.coordinator.async_set_device_state(
                self._device_id,
                False,
            )

        except CommercialElectricError as error:

            raise HomeAssistantError(
                f"Unable to turn off smart plug: {error}"
            ) from error
