
"""Diagnostic sensors for Commercial Electric devices."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_RSSI,
    DOMAIN,
    MANUFACTURER,
)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Commercial Electric sensors."""

    coordinator = hass.data[DOMAIN][entry.entry_id]

    known_devices = set()

    def add_new_devices():
        """Add sensors for newly discovered devices."""

        entities = []

        for device_id, device in (coordinator.data or {}).items():

            if device_id in known_devices:
                continue

            attributes = device.get("attr") or {}

            if ATTR_RSSI not in attributes:
                continue

            entities.append(
                CommercialElectricRSSISensor(
                    coordinator,
                    device_id,
                )
            )

            known_devices.add(device_id)

        if entities:
            async_add_entities(entities)

    add_new_devices()

    entry.async_on_unload(
        coordinator.async_add_listener(add_new_devices)
    )


class CommercialElectricRSSISensor(
    CoordinatorEntity,
    SensorEntity,
):
    """Wi-Fi signal strength sensor."""

    _attr_has_entity_name = True
    _attr_name = "Wi-Fi signal strength"

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT

    _attr_native_unit_of_measurement = (
        SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    )

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, device_id):
        """Initialize the sensor."""

        super().__init__(coordinator)

        self._device_id = device_id

        self._attr_unique_id = f"{device_id}_rssi"

        device = coordinator.data[device_id]

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=device.get("devName") or device_id,
            manufacturer=MANUFACTURER,
            model=device.get("devType"),
            suggested_area=device.get("homeName"),
        )

    @property
    def device(self):
        """Return the current device data."""

        return (self.coordinator.data or {}).get(
            self._device_id
        )

    @property
    def available(self):
        """Return whether the sensor is available."""

        return (
            super().available
            and self.device is not None
            and self.device.get("online") is True
            and self.native_value is not None
        )

    @property
    def native_value(self):
        """Return the Wi-Fi signal strength."""

        if not self.device:
            return None

        attributes = self.device.get("attr") or {}

        value = attributes.get(ATTR_RSSI)

        try:
            return int(value)
        except (TypeError, ValueError):
            return None
