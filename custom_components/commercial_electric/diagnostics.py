"""Diagnostics support for Commercial Electric."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, ATTR_ON_OFF, ATTR_RSSI


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict:
    """Return anonymized integration diagnostics."""

    coordinator = hass.data[DOMAIN][entry.entry_id]

    devices = coordinator.data or {}

    device_diagnostics = []

    for device in devices.values():

        attributes = device.get("attr") or {}

        device_diagnostics.append({
            "device_type": device.get("devType"),
            "product_id": device.get("productId"),
            "online": device.get("online"),
            "supports_switch": ATTR_ON_OFF in attributes,
            "switch_state": attributes.get(ATTR_ON_OFF),
            "wifi_signal_strength": attributes.get(ATTR_RSSI),
        })

    return {
        "integration": {
            "domain": DOMAIN,
            "config_entry_version": entry.version,
        },
        "connection": {
            "cloud_authenticated": (
                coordinator.api.is_authenticated
            ),
            "mqtt_connected": (
                coordinator.mqtt_client.is_connected
            ),
            "mqtt_authentication_rejected": (
                coordinator.mqtt_client.authentication_rejected
            ),
            "last_update_success": (
                coordinator.last_update_success
            ),
        },
        "statistics": {
            "total_devices": len(devices),
            "online_devices": sum(
                1 for device in devices.values()
                if device.get("online") is True
            ),
            "offline_devices": sum(
                1 for device in devices.values()
                if device.get("online") is False
            ),
        },
        "devices": device_diagnostics,
    }