
"""Exceptions for the Commercial Electric integration."""


class CommercialElectricError(Exception):
    """Base exception for Commercial Electric errors."""


class AuthenticationError(CommercialElectricError):
    """Authentication failed."""


class TokenExpiredError(AuthenticationError):
    """The access token has expired."""


class SessionInvalidError(AuthenticationError):
    """The authentication session is no longer valid."""


class CloudAPIError(CommercialElectricError):
    """The cloud API returned an error."""


class ConnectionError(CommercialElectricError):
    """Unable to connect to the cloud service."""


class MQTTConnectionError(ConnectionError):
    """Unable to establish an MQTT connection."""


class MQTTRequestError(CommercialElectricError):
    """An MQTT request failed."""


class MQTTTimeoutError(MQTTRequestError):
    """An MQTT request timed out."""


class DeviceUnavailableError(CommercialElectricError):
    """The requested device is unavailable."""


class MQTTAuthenticationError(MQTTConnectionError):
    """The MQTT broker rejected authentication credentials."""
