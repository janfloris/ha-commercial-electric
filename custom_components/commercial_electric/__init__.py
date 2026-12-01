
"""Commercial Electric integration for Home Assistant."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
)

from .api import CommercialElectricAPI
from .mqtt_client import CommercialElectricMQTT
from .coordinator import CommercialElectricCoordinator

from .const import (
    DOMAIN,
    CONF_EMAIL,
    CONF_PASSWORD,
    PLATFORMS,
)

from .exceptions import (
    AuthenticationError,
    CommercialElectricError,
)


_LOGGER = logging.getLogger(__name__)


def _close_clients(
    api: CommercialElectricAPI,
    mqtt_client: CommercialElectricMQTT,
):
    """Release cloud and MQTT resources."""

    try:
        mqtt_client.close()

    finally:
        api.close()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Set up Commercial Electric from a config entry."""

    api = CommercialElectricAPI(
        email=entry.data[CONF_EMAIL],
        password=entry.data[CONF_PASSWORD],
    )

    mqtt_client = CommercialElectricMQTT(api)

    coordinator = CommercialElectricCoordinator(
        hass,
        entry,
        api,
        mqtt_client,
    )

    try:

        await hass.async_add_executor_job(
            api.login
        )

        await hass.async_add_executor_job(
            mqtt_client.connect
        )

        await coordinator.async_config_entry_first_refresh()

        hass.data.setdefault(DOMAIN, {})

        hass.data[DOMAIN][entry.entry_id] = coordinator

        await hass.config_entries.async_forward_entry_setups(
            entry,
            PLATFORMS,
        )

    except AuthenticationError as error:

        await hass.async_add_executor_job(
            _close_clients,
            api,
            mqtt_client,
        )

        raise ConfigEntryAuthFailed(
            "Commercial Electric authentication failed"
        ) from error

    except CommercialElectricError as error:

        await hass.async_add_executor_job(
            _close_clients,
            api,
            mqtt_client,
        )

        raise ConfigEntryNotReady(
            f"Unable to initialize Commercial Electric: {error}"
        ) from error

    except BaseException:

        hass.data.get(DOMAIN, {}).pop(
            entry.entry_id,
            None,
        )

        await hass.async_add_executor_job(
            _close_clients,
            api,
            mqtt_client,
        )

        raise

    _LOGGER.debug(
        "Commercial Electric integration initialized"
    )

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Unload a Commercial Electric config entry."""

    unload_ok = (
        await hass.config_entries.async_unload_platforms(
            entry,
            PLATFORMS,
        )
    )

    if unload_ok:

        coordinator = hass.data[DOMAIN].pop(
            entry.entry_id
        )

        await hass.async_add_executor_job(
            _close_clients,
            coordinator.api,
            coordinator.mqtt_client,
        )

        if not hass.data[DOMAIN]:
            hass.data.pop(DOMAIN)

        _LOGGER.debug(
            "Commercial Electric integration unloaded"
        )

    return unload_ok
