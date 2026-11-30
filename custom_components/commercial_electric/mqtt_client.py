
"""MQTT client for Commercial Electric smart devices."""

import json
import logging
import ssl
import threading

from urllib.parse import urlsplit

import paho.mqtt.client as mqtt

from .api import CommercialElectricAPI

from .const import (
    MQTT_WEBSOCKET_PATH,
    MQTT_KEEPALIVE,
    MQTT_QOS,
    MQTT_CONNECT_TIMEOUT,
    MQTT_TOPIC_CLIENT,
)

from .exceptions import MQTTConnectionError


_LOGGER = logging.getLogger(__name__)


class CommercialElectricMQTT:
    """Manage the Commercial Electric MQTT connection."""

    def __init__(self, api: CommercialElectricAPI):

        self._api = api

        self._client = None

        self._connected = threading.Event()
        self._subscribed = threading.Event()
        self._connection_finished = threading.Event()

        self._connection_error = None

        self._lock = threading.RLock()

        self._message_callback = None

    @property
    def is_connected(self) -> bool:
        """Return whether MQTT is connected and subscribed."""

        return (
            self._connected.is_set()
            and self._subscribed.is_set()
        )

    def set_message_callback(self, callback):
        """Register an incoming message callback."""

        self._message_callback = callback

    def _create_client(self):
        """Create and configure the MQTT client."""

        client = mqtt.Client(
            callback_api_version=(
                mqtt.CallbackAPIVersion.VERSION2
            ),
            client_id=self._api.mqtt_client_id,
            protocol=mqtt.MQTTv311,
            transport="websockets",
            clean_session=True,
            reconnect_on_failure=True,
        )

        client.username_pw_set(
            username=self._api.user_id,
            password=self._api.mqtt_password,
        )

        client.tls_set_context(
            ssl.create_default_context()
        )

        client.ws_set_options(
            path=MQTT_WEBSOCKET_PATH
        )

        client.reconnect_delay_set(
            min_delay=2,
            max_delay=60,
        )

        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_subscribe = self._on_subscribe
        client.on_message = self._on_message
        client.on_connect_fail = self._on_connect_fail

        return client

    def _on_connect(
        self,
        client,
        userdata,
        flags,
        reason_code,
        properties,
    ):
        """Handle an MQTT connection."""

        self._subscribed.clear()

        if reason_code.is_failure:

            self._connected.clear()

            self._connection_error = str(reason_code)

            _LOGGER.warning(
                "MQTT connection rejected: %s",
                reason_code,
            )

            self._connection_finished.set()

            return

        self._connection_error = None
        self._connected.set()

        _LOGGER.debug("MQTT connected")

        topic = (
            f"{MQTT_TOPIC_CLIENT}/"
            f"{self._api.user_id}/#"
        )

        result, _ = client.subscribe(
            topic,
            qos=MQTT_QOS,
        )

        if result != mqtt.MQTT_ERR_SUCCESS:

            self._connection_error = (
                "MQTT subscription request failed"
            )

            self._connection_finished.set()

    def _on_subscribe(
        self,
        client,
        userdata,
        mid,
        reason_code_list,
        properties,
    ):
        """Handle subscription acknowledgement."""

        if any(
            code.is_failure
            for code in reason_code_list
        ):

            self._connection_error = (
                "MQTT subscription rejected"
            )

        else:

            self._subscribed.set()

            _LOGGER.debug(
                "MQTT subscription successful"
            )

        self._connection_finished.set()

    def _on_disconnect(
        self,
        client,
        userdata,
        disconnect_flags,
        reason_code,
        properties,
    ):
        """Handle MQTT disconnection."""

        self._connected.clear()
        self._subscribed.clear()

        if reason_code.is_failure:

            _LOGGER.warning(
                "Unexpected MQTT disconnection: %s",
                reason_code,
            )

        else:

            _LOGGER.debug(
                "MQTT disconnected normally"
            )

    def _on_connect_fail(
        self,
        client,
        userdata,
    ):
        """Handle a failed connection attempt."""

        _LOGGER.warning(
            "MQTT connection attempt failed"
        )

    def _on_message(
        self,
        client,
        userdata,
        message,
    ):
        """Handle incoming MQTT messages."""

        try:

            data = json.loads(
                message.payload.decode("utf-8")
            )

        except (ValueError, UnicodeDecodeError):

            _LOGGER.warning(
                "Invalid MQTT message received"
            )

            return

        if not isinstance(data, dict):
            return

        _LOGGER.debug(
            "MQTT message received: %s",
            data.get("method"),
        )

        if self._message_callback:

            try:

                self._message_callback(
                    message.topic,
                    data,
                )

            except Exception:

                _LOGGER.exception(
                    "MQTT message callback failed"
                )

    def connect(self):
        """Connect to the MQTT broker."""

        with self._lock:

            if self.is_connected:
                return

            if self._client is not None:
                self.disconnect()

            self._connected.clear()
            self._subscribed.clear()
            self._connection_finished.clear()

            self._connection_error = None

            config = self._api.get_mqtt_config()

            server = config["mqttServerUrl"]

            if "://" not in server:
                server = f"wss://{server}"

            parsed = urlsplit(server)

            if (
                parsed.scheme != "wss"
                or not parsed.hostname
            ):

                raise MQTTConnectionError(
                    "Invalid MQTT broker URL"
                )

            host = parsed.hostname
            port = parsed.port or 443

            self._client = self._create_client()

            if parsed.path and parsed.path != "/":

                self._client.ws_set_options(
                    path=parsed.path
                )

            _LOGGER.debug(
                "Connecting to MQTT broker %s:%s",
                host,
                port,
            )

            try:

                self._client.connect_async(
                    host,
                    port,
                    keepalive=MQTT_KEEPALIVE,
                )

                self._client.loop_start()

                if not self._connection_finished.wait(
                    MQTT_CONNECT_TIMEOUT
                ):

                    raise MQTTConnectionError(
                        "MQTT connection timed out"
                    )

                if self._connection_error:

                    raise MQTTConnectionError(
                        self._connection_error
                    )

                if not self.is_connected:

                    raise MQTTConnectionError(
                        "MQTT connection incomplete"
                    )

            except Exception as error:

                self.disconnect()

                if isinstance(
                    error,
                    MQTTConnectionError,
                ):
                    raise

                raise MQTTConnectionError(
                    "Unable to connect to MQTT broker"
                ) from error

    def disconnect(self):
        """Disconnect and release MQTT resources."""

        with self._lock:

            if self._client is not None:

                try:

                    self._client.disconnect()

                finally:

                    self._client.loop_stop()
                    self._client = None

            self._connected.clear()
            self._subscribed.clear()
            self._connection_finished.clear()

    def reconnect(self):
        """Rebuild the connection using current credentials."""

        with self._lock:

            self.disconnect()
            self.connect()

    def close(self):
        """Close the MQTT client."""

        self.disconnect()
