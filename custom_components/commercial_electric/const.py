
"""Constants for the Commercial Electric integration."""

from datetime import timedelta

# Integration
DOMAIN = "commercial_electric"
INTEGRATION_NAME = "Commercial Electric"
MANUFACTURER = "Commercial Electric"

# Cloud API
API_BASE_URL = "https://smarthome.arnoo.com:443"
APP_ID = "196"
TENANT_ID = "1"
CLIENT_VERSION = "1.0.1"
API_TIMEOUT = 30

# Authentication endpoints
ENDPOINT_LOGIN = "/user/login"
ENDPOINT_REFRESH_TOKEN = "/user/refreshUserToken"

# Device discovery endpoints
ENDPOINT_HOMES = "/home/getHomeList"
ENDPOINT_DEVICES = "/deviceController/getDevList"

# MQTT configuration
ENDPOINT_MQTT_CONFIG = "/commonController/getServerUrlConfig"
MQTT_WEBSOCKET_PATH = "/mqtt"
MQTT_KEEPALIVE = 60
MQTT_QOS = 1
MQTT_CONNECT_TIMEOUT = 20
MQTT_REQUEST_TIMEOUT = 15

# MQTT topics
MQTT_TOPIC_CLIENT = "iot/v1/c"
MQTT_TOPIC_SERVER = "iot/v1/s"
MQTT_TOPIC_BROADCAST = "iot/v1/cb"

# MQTT methods
METHOD_GET_ATTRIBUTES = "getDevAttrReq"
METHOD_SET_ATTRIBUTES = "setDevAttrReq"

# Device attributes
ATTR_ON_OFF = "OnOff"
ATTR_RSSI = "Rssi"
ATTR_COUNTDOWN = "CountDown"
ATTR_COUNTDOWN_ENABLE = "CountDownEnable"

# Device states
STATE_ON = 1
STATE_OFF = 0

# API response codes
API_SUCCESS = 200
API_TOKEN_EXPIRED = 21026
API_SESSION_INVALID = 21025

# State polling
UPDATE_INTERVAL = timedelta(seconds=30)

# Home Assistant configuration
CONF_EMAIL = "email"
CONF_PASSWORD = "password"

# Supported platforms
PLATFORMS = ["switch", "sensor"]

MQTT_ALLOWED_HOSTS = frozenset({
    "azuremqtt.arnoo.com",
})