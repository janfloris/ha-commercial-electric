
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
)

from .exceptions import (
    AuthenticationError,
    TokenExpiredError,
    SessionInvalidError,
    CloudAPIError,
    ConnectionError,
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

                if response.status_code != 200:
                    raise CloudAPIError(
                        f"HTTP status: {response.status_code}"
                    )

                result = response.json()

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

    def close(self):
        """Close the cloud API client."""

        with self._lock:

            self._clear_authentication()
            self._session.close()
