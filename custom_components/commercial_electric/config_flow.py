
"""Configuration flow for Commercial Electric."""

import logging

import voluptuous as vol

from homeassistant import config_entries

from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import CommercialElectricAPI

from .const import (
    DOMAIN,
    CONF_EMAIL,
    CONF_PASSWORD,
)

from .exceptions import (
    AuthenticationError,
    CommercialElectricError,
)


_LOGGER = logging.getLogger(__name__)


STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD,
            )
        ),
    }
)


def validate_credentials(email: str, password: str) -> str:
    """Validate credentials and return the account ID."""

    api = CommercialElectricAPI(email, password)

    try:

        api.login()

        return str(api.user_id)

    finally:

        api.close()


class CommercialElectricConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    """Handle Commercial Electric configuration."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Handle the initial configuration step."""

        errors = {}

        if user_input is not None:

            email = user_input[CONF_EMAIL].strip()
            password = user_input[CONF_PASSWORD]

            try:

                user_id = (
                    await self.hass.async_add_executor_job(
                        validate_credentials,
                        email,
                        password,
                    )
                )

            except AuthenticationError:

                errors["base"] = "invalid_auth"

            except CommercialElectricError:

                errors["base"] = "cannot_connect"

            except Exception:

                _LOGGER.exception(
                    "Unexpected configuration error"
                )

                errors["base"] = "unknown"

            else:

                await self.async_set_unique_id(user_id)

                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=email,
                    data={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        """Handle an expired or invalid authentication session."""

        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input=None,
    ):
        """Allow the user to update their credentials."""

        entry = self._get_reauth_entry()

        errors = {}

        if user_input is not None:

            email = user_input[CONF_EMAIL].strip()
            password = user_input[CONF_PASSWORD]

            try:

                user_id = (
                    await self.hass.async_add_executor_job(
                        validate_credentials,
                        email,
                        password,
                    )
                )

            except AuthenticationError:

                errors["base"] = "invalid_auth"

            except CommercialElectricError:

                errors["base"] = "cannot_connect"

            except Exception:

                _LOGGER.exception(
                    "Unexpected reauthentication error"
                )

                errors["base"] = "unknown"

            else:

                await self.async_set_unique_id(user_id)

                self._abort_if_unique_id_mismatch(
                    reason="wrong_account"
                )

                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_EMAIL,
                    default=entry.data[CONF_EMAIL],
                ): str,
                vol.Required(CONF_PASSWORD): TextSelector(
                    TextSelectorConfig(
                        type=TextSelectorType.PASSWORD,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
        )
