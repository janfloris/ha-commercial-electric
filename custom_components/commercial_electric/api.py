
"""Cloud API client for Commercial Electric smart devices."""

import hashlib
import logging
import threading

import requests

from .const import (
    API_BASE_URL,
    APP_ID,
    TENANT_ID,
    API_TIMEOUT,
    API_SUCCESS,
    API_TOKEN_EXPIRED,
    API_SESSION_INVALID,
    ENDPOINT_LOGIN,
    ENDPOINT_REFRESH_TOKEN,
    ENDPOINT_HOMES,
    ENDPOINT_DEVICES,
    ENDPOINT_MQTT_CONFIG,
    CLIENT_VERSION,
)

from .exceptions import (
    AuthenticationError,
    TokenExpiredError,
    SessionInvalidError,
    CloudAPIError,
    ConnectionError,
    DeviceUnavailableError,
)

_LOGGER = logging.getLogger(__name__)


class CommercialElectricAPI:
    """Client for the Commercial Electric cloud service."""

    def __init__(self, email: str, password: str):

        self._email = email.strip()
        self._password = password

        self._user_id = None
        self._access_token = None
        self._refresh_token = None
        self._mqtt_password = None

        self._lock = threading.RLock()

        self._session = requests.Session()

        self._session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json",
            "terminal": "app",
            "tenantId": TENANT_ID,
            "active-language": "en_US",
        })

    @property
    def user_id(self):
        """Return the authenticated user ID."""
        return self._user_id

    @property
    def is_authenticated(self) -> bool:
        """Return whether authentication credentials are available."""
        return bool(
            self._user_id
            and self._access_token
            and self._refresh_token
            and self._mqtt_password
        )

    @staticmethod
    def _hash_password(password: str) -> str:
        """Hash the password using the SP1 protocol."""
        return hashlib.md5(
            password.encode("utf-8")
        ).hexdigest()

    def _request(
        self,
        method: str,
        endpoint: str,
        *,
        authenticated: bool = True,
        retry: bool = True,
        **kwargs,
    ) -> dict:
        """Send a request to the cloud API."""

        with self._lock:

            if authenticated and not self.is_authenticated:
                raise AuthenticationError(
                    "Client is not authenticated"
                )

            try:

                response = self._session.request(
                    method=method,
                    url=f"{API_BASE_URL}{endpoint}",
                    timeout=API_TIMEOUT,
                    allow_redirects=False,
                    **kwargs,
                )

                try:
                    result = response.json()

                except ValueError as error:

                    if response.status_code == 401:
                        raise AuthenticationError(
                            "Cloud authentication rejected"
                        ) from error

                    if response.status_code != 200:
                        raise CloudAPIError(
                            f"HTTP status: {response.status_code}"
                        ) from error

                    raise CloudAPIError(
                        "Invalid JSON response"
                    ) from error

                if response.status_code != 200:

                    api_code = (
                        result.get("code")
                        if isinstance(result, dict)
                        else None
                    )

                    if api_code not in (
                        API_TOKEN_EXPIRED,
                        API_SESSION_INVALID,
                    ):

                        if response.status_code == 401:
                            raise AuthenticationError(
                                "Cloud authentication rejected"
                            )

                        raise CloudAPIError(
                            f"HTTP status: {response.status_code}"
        )

            except requests.exceptions.RequestException as error:

                raise ConnectionError(
                    "Unable to communicate with the cloud API"
                ) from error

            except ValueError as error:

                raise CloudAPIError(
                    "Invalid JSON response"
                ) from error

            if not isinstance(result, dict):
                raise CloudAPIError(
                    "Unexpected API response format"
                )

            code = result.get("code")

            if code == API_TOKEN_EXPIRED:

                if authenticated and retry:

                    _LOGGER.debug(
                        "Access token expired; refreshing"
                    )

                    self.refresh_tokens()

                    return self._request(
                        method,
                        endpoint,
                        authenticated=authenticated,
                        retry=False,
                        **kwargs,
                    )

                raise TokenExpiredError(
                    "Access token has expired"
                )

            if code == API_SESSION_INVALID:

                self._clear_authentication()

                raise SessionInvalidError(
                    "Authentication session is invalid"
                )

            if code != API_SUCCESS:

                if endpoint == ENDPOINT_LOGIN:
                    raise AuthenticationError(
                        f"Login failed with API code {code}"
                    )

                raise CloudAPIError(
                    f"Cloud API returned code {code}"
                )

            data = result.get("data")

            if not isinstance(data, dict):
                raise CloudAPIError(
                    "Unexpected API response data"
                )

            return data

    def _clear_authentication(self):
        """Clear authentication information."""

        self._user_id = None
        self._access_token = None
        self._refresh_token = None
        self._mqtt_password = None

        self._session.headers.pop("token", None)

    def login(self):
        """Authenticate with the cloud service."""

        with self._lock:

            self._clear_authentication()

            payload = {
                "userName": self._email,
                "passWord": self._hash_password(
                    self._password
                ),
                "terminalMark": "app",
                "phoneId": "",
                "os": "2",
                "appId": APP_ID,
                "tenantId": TENANT_ID,
            }

            data = self._request(
                "POST",
                ENDPOINT_LOGIN,
                authenticated=False,
                retry=False,
                json=payload,
            )

            user_id = data.get("userId")
            access_token = data.get("accessToken")
            refresh_token = data.get("refreshToken")
            mqtt_password = data.get("mqttPassword")

            if not all((
                user_id,
                access_token,
                refresh_token,
                mqtt_password,
            )):
                raise AuthenticationError(
                    "Incomplete authentication response"
                )

            self._user_id = str(user_id)

            self._access_token = access_token.replace(
                "\x00", ""
            )

            self._refresh_token = refresh_token
            self._mqtt_password = mqtt_password

            self._session.headers.update({
                "token": self._access_token,
            })

            _LOGGER.debug(
                "Cloud authentication successful"
            )

    def refresh_tokens(self):
        """Refresh the cloud authentication tokens."""

        with self._lock:

            if not self._refresh_token:
                raise AuthenticationError(
                    "No refresh token available"
                )

            data = self._request(
                "GET",
                ENDPOINT_REFRESH_TOKEN,
                authenticated=False,
                retry=False,
                params={
                    "refreshToken": self._refresh_token,
                },
            )

            access_token = data.get("accessToken")
            refresh_token = data.get("refreshToken")

            if not access_token or not refresh_token:
                raise AuthenticationError(
                    "Incomplete token refresh response"
                )

            self._access_token = access_token.replace(
                "\x00", ""
            )

            self._refresh_token = refresh_token

            if data.get("mqttPassword"):
                self._mqtt_password = data["mqttPassword"]

            self._session.headers.update({
                "token": self._access_token,
            })

            _LOGGER.debug(
                "Authentication tokens refreshed"
            )


    def recover_authentication(self):
        """Refresh credentials, or log in if the session cannot be renewed."""
        with self._lock:
            if self.is_authenticated:
                try:
                    self.refresh_tokens()
                    return
                except (AuthenticationError, CloudAPIError):
                    _LOGGER.debug("Token refresh failed; attempting fresh login")
            self.login()

    def get_homes(self) -> list[dict]:
        """Retrieve all homes associated with the account."""

        data = self._request(
            "POST",
            ENDPOINT_HOMES,
            headers={
                "appId": APP_ID,
                "suuid": "",
            },
            json={
                "offset": 0,
                "pageSize": 100,
            },
        )

        homes = data.get("homes")

        if not isinstance(homes, list):
            raise CloudAPIError(
                "Invalid home list received"
            )

        _LOGGER.debug(
            "Discovered %d homes", len(homes)
        )

        return homes

    def get_devices(
        self,
        home_id,
        suuid: str = "",
    ) -> list[dict]:
        """Retrieve all devices belonging to a home."""

        data = self._request(
            "GET",
            ENDPOINT_DEVICES,
            headers={
                "appId": APP_ID,
                "suuid": str(suuid or ""),
            },
            params={
                "homeId": home_id,
            },
        )

        devices = data.get("dev")

        if not isinstance(devices, list):
            raise CloudAPIError(
                "Invalid device list received"
            )

        _LOGGER.debug(
            "Discovered %d devices in home %s",
            len(devices),
            home_id,
        )

        return devices

    def discover_devices(self) -> list[dict]:
        """Discover devices across all accessible homes."""

        discovered = {}

        for home in self.get_homes():

            home_id = home.get("homeId")

            if not home_id:
                continue

            devices = self.get_devices(
                home_id,
                home.get("belongUserUuid", ""),
            )

            for device in devices:

                dev_id = device.get("devId")

                if not dev_id:
                    continue

                discovered[dev_id] = {
                    **device,
                    "homeId": home_id,
                    "homeName": home.get("name", ""),
                }

        _LOGGER.debug(
            "Discovered %d unique devices",
            len(discovered),
        )

        return list(discovered.values())

    def discover_switches(self) -> list[dict]:
        """Discover devices supporting ON/OFF control."""

        switches = []

        for device in self.discover_devices():

            attributes = device.get("attr") or {}

            if "OnOff" in attributes:
                switches.append(device)

        _LOGGER.debug(
            "Discovered %d switchable devices",
            len(switches),
        )

        return switches

    def get_device(self, device_id: str) -> dict:
        """Retrieve the latest information for a device."""

        for device in self.discover_devices():

            if device.get("devId") == device_id:
                return device

        raise DeviceUnavailableError(
            f"Device {device_id} was not found"
        )


    @property
    def mqtt_password(self) -> str:
        """Return the MQTT authentication password."""

        if not self._mqtt_password:
            raise AuthenticationError(
                "MQTT credentials are unavailable"
            )

        return self._mqtt_password

    @property
    def mqtt_client_id(self) -> str:
        """Return the MQTT client identifier."""

        if not self._user_id:
            raise AuthenticationError(
                "Client is not authenticated"
            )

        return f"app-{self._user_id}"

    def get_mqtt_config(self) -> dict:
        """Retrieve the MQTT broker configuration."""

        data = self._request(
            "GET",
            ENDPOINT_MQTT_CONFIG,
            params={
                "clientId": self.mqtt_client_id,
                "version": CLIENT_VERSION,
            },
        )

        if not data.get("mqttServerUrl"):
            raise CloudAPIError(
                "MQTT server URL is missing"
            )

        return data

    def close(self):
        """Close the cloud API client."""

        with self._lock:

            self._clear_authentication()
            self._session.close()
