
"""MQTT client for Commercial Electric smart devices."""

import json
import logging
import ssl
import threading
import secrets

from urllib.parse import urlsplit

import paho.mqtt.client as mqtt

from .api import CommercialElectricAPI

from .const import (
    MQTT_WEBSOCKET_PATH,
    MQTT_KEEPALIVE,
    MQTT_QOS,
    MQTT_CONNECT_TIMEOUT,
    MQTT_TOPIC_CLIENT,
    MQTT_REQUEST_TIMEOUT,
    METHOD_GET_ATTRIBUTES,
    METHOD_SET_ATTRIBUTES,
    ATTR_ON_OFF,
    STATE_ON,
    STATE_OFF,
    API_SUCCESS,
    MQTT_ALLOWED_HOSTS,
    MQTT_WEBSOCKET_PATH,
    MQTT_KEEPALIVE,
)

from .exceptions import (
    MQTTConnectionError,
    MQTTAuthenticationError,
    MQTTRequestError,
    MQTTTimeoutError,
)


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
        self._auth_rejected = threading.Event()
        self._credentials = None

        self._lock = threading.RLock()

        self._message_callback = None

        self._pending_requests = {}
        self._pending_lock = threading.Lock()        

    @property
    def is_connected(self) -> bool:
        """Return whether MQTT is connected and subscribed."""

        return (
            self._connected.is_set()
            and self._subscribed.is_set()
        )

    @property
    def authentication_rejected(self):
        return self._auth_rejected.is_set()

    @property
    def credentials_current(self):
        return self._api.is_authenticated and self._credentials == (
            self._api.user_id, self._api.mqtt_password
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

        self._credentials = (self._api.user_id, self._api.mqtt_password)
        client.username_pw_set(
            username=self._credentials[0], password=self._credentials[1]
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

            if reason_code.value in (134, 135):
                self._auth_rejected.set()
                # Stop Paho retrying credentials the broker has rejected.
                client.disconnect()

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
        self._fail_pending_requests()        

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

        method = data.get("method")
        seq = str(data.get("seq", ""))

        _LOGGER.debug(
            "MQTT message received: %s",
            method,
        )

        with self._pending_lock:

            request = self._pending_requests.get(seq)

            if (
                request is not None
                and method == request["expected_method"]
                and data.get("service") == "device"
                and message.topic == request["expected_topic"]
            ):

                request["response"] = data
                request["event"].set()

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
            self._auth_rejected.clear()

            config = self._api.get_mqtt_config()

            server = config.get("mqttServerUrl")

            if not isinstance(server, str) or not server.strip():
                raise MQTTConnectionError(
                    "Invalid MQTT broker URL"
                )

            server = server.strip()

            if "://" not in server:
                server = f"wss://{server}"

            try:
                parsed = urlsplit(server)
                host = parsed.hostname
                port = parsed.port

            except ValueError:
                raise MQTTConnectionError(
                    "Malformed MQTT broker URL"
                ) from None

            if (
                parsed.scheme != "wss"
                or not host
                or parsed.username is not None
                or parsed.password is not None
                or parsed.query
                or parsed.fragment
            ):
                raise MQTTConnectionError(
                    "Invalid MQTT broker URL"
                )

            if host not in MQTT_ALLOWED_HOSTS:
                raise MQTTConnectionError(
                    "Untrusted MQTT broker hostname"
                )

            if port is None:
                port = 443

            if not 1 <= port <= 65535:
                raise MQTTConnectionError(
                    "Invalid MQTT broker port"
                )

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

                if self.authentication_rejected:
                    raise MQTTAuthenticationError("MQTT credentials rejected")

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

        self._fail_pending_requests()            

    def reconnect(self):
        """Rebuild the connection using current credentials."""

        with self._lock:

            self.disconnect()
            self.connect()

    def _fail_pending_requests(self):
        """Release requests interrupted by disconnection."""

        with self._pending_lock:

            for request in self._pending_requests.values():

                if not request["event"].is_set():

                    request["error"] = MQTTConnectionError(
                        "MQTT disconnected during request"
                    )

                    request["event"].set()


    def send_request(
        self,
        device: dict,
        method: str,
        attributes: dict | None = None,
        timeout: int = MQTT_REQUEST_TIMEOUT,
    ) -> dict:
        """Send a device request and wait for its response."""

        dev_id = device.get("devId")

        if not dev_id:
            raise MQTTRequestError(
                "Device ID is missing"
            )

        if not method.endswith("Req"):
            raise MQTTRequestError(
                "Invalid request method"
            )

        parent_id = device.get("parentId") or dev_id

        expected_method = method[:-3] + "Resp"

        topic = (
            f"{MQTT_TOPIC_CLIENT}/{parent_id}"
            f"/device/{method}"
        )

        expected_topic = (
            f"{MQTT_TOPIC_CLIENT}/{self._api.user_id}"
            f"/device/{expected_method}"
        )

        payload = {
            "devId": dev_id,
        }

        if attributes is not None:
            payload["attr"] = attributes

        request = {
            "event": threading.Event(),
            "response": None,
            "error": None,
            "expected_method": expected_method,
            "expected_topic": expected_topic,
        }

        with self._lock:

            if not self.is_connected:
                raise MQTTConnectionError(
                    "MQTT is not connected"
                )

            client = self._client

            with self._pending_lock:

                while True:

                    seq = f"{secrets.randbelow(10**9):09d}"

                    if seq not in self._pending_requests:
                        break

                self._pending_requests[seq] = request

        message = {
            "service": "device",
            "method": method,
            "seq": seq,
            "srcAddr": f"0.{self._api.user_id}",
            "payload": payload,
        }

        try:

            _LOGGER.debug(
                "Sending MQTT request: %s",
                method,
            )

            result = client.publish(
                topic,
                json.dumps(
                    message,
                    separators=(",", ":"),
                ),
                qos=MQTT_QOS,
                retain=False,
            )

            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                raise MQTTRequestError(
                    f"MQTT publish failed: {result.rc}"
                )

            try:
                result.wait_for_publish(timeout=5)

            except (RuntimeError, ValueError) as error:
                raise MQTTRequestError(
                    "Unable to publish MQTT request"
                ) from error

            if not result.is_published():
                raise MQTTTimeoutError(
                    "MQTT publish was not acknowledged"
                )

            if not request["event"].wait(timeout):
                raise MQTTTimeoutError(
                    f"No response received for {method}"
                )

            if request["error"] is not None:
                raise request["error"]

            response = request["response"]

            if not isinstance(response, dict):
                raise MQTTRequestError(
                    "Invalid MQTT response"
                )

            ack = response.get("ack")

            if not isinstance(ack, dict):
                raise MQTTRequestError(
                    "Invalid MQTT acknowledgement"
                )

            code = ack.get("code")

            if not isinstance(code, (int, str)):
                raise MQTTRequestError(
                    "Invalid MQTT acknowledgement code"
                )

            if str(code) != str(API_SUCCESS):
                raise MQTTRequestError(
                    f"Device returned ACK code {code}"
                )

            _LOGGER.debug(
                "MQTT request successful: %s",
                method,
            )

            return response

        finally:

            with self._pending_lock:
                self._pending_requests.pop(seq, None)

    def get_attributes(
        self,
        device: dict,
    ) -> dict:
        """Request device attributes."""

        return self.send_request(
            device,
            METHOD_GET_ATTRIBUTES,
        )

    def set_attributes(
        self,
        device: dict,
        attributes: dict,
    ) -> dict:
        """Set device attributes."""

        return self.send_request(
            device,
            METHOD_SET_ATTRIBUTES,
            attributes=attributes,
        )

    def turn_on(self, device: dict):
        """Turn a device on."""

        return self.set_attributes(
            device,
            {
                ATTR_ON_OFF: STATE_ON,
            },
        )

    def turn_off(self, device: dict):
        """Turn a device off."""

        return self.set_attributes(
            device,
            {
                ATTR_ON_OFF: STATE_OFF,
            },
        )
    
    def close(self):
        """Close the MQTT client."""

        self.disconnect()

