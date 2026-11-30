
"""Live MQTT connection test."""

import getpass
import logging

from custom_components.commercial_electric.api import (
    CommercialElectricAPI,
)

from custom_components.commercial_electric.mqtt_client import (
    CommercialElectricMQTT,
)

from custom_components.commercial_electric.exceptions import (
    CommercialElectricError,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)

logging.getLogger(
    "custom_components.commercial_electric"
).setLevel(logging.DEBUG)


def handle_message(topic, data):
    """Display incoming message information."""

    print("\nMQTT message received")
    print("Method:", data.get("method"))
    print("Sequence:", data.get("seq"))
    print("ACK:", data.get("ack", {}).get("code"))


def main():

    print("=" * 50)
    print("Commercial Electric MQTT Connection Test")
    print("=" * 50)

    email = input("SP1 email: ").strip()
    password = getpass.getpass("SP1 password: ")

    api = CommercialElectricAPI(email, password)

    mqtt_client = CommercialElectricMQTT(api)

    try:

        api.login()

        print("\nAuthentication: PASSED")

        config = api.get_mqtt_config()

        print(
            "MQTT server:",
            config["mqttServerUrl"],
        )

        print("MQTT configuration: PASSED")

        mqtt_client.set_message_callback(
            handle_message
        )

        print("\nTesting MQTT connection...")

        mqtt_client.connect()

        assert mqtt_client.is_connected

        print("MQTT connection: PASSED")

        print("\nTesting disconnection...")

        mqtt_client.disconnect()

        assert not mqtt_client.is_connected

        print("MQTT disconnection: PASSED")

        print("\nTesting reconnection...")

        mqtt_client.reconnect()

        assert mqtt_client.is_connected

        print("MQTT reconnection: PASSED")

        print("\nTesting token refresh and reconnection...")

        api.refresh_tokens()

        mqtt_client.reconnect()

        assert mqtt_client.is_connected

        print("Reconnection after token refresh: PASSED")

        while True:

            print("\n" + "=" * 40)
            print("1. Check connection status")
            print("2. Reconnect")
            print("0. Exit")
            print("=" * 40)

            choice = input(
                "Select option: "
            ).strip()

            if choice == "1":

                print(
                    "MQTT connected:",
                    mqtt_client.is_connected,
                )

            elif choice == "2":

                mqtt_client.reconnect()

                print(
                    "MQTT connected:",
                    mqtt_client.is_connected,
                )

            elif choice == "0":

                break

        print("\nAll MQTT tests passed!")

        return 0

    except CommercialElectricError as error:

        print("\nTest failed:", error)

        return 1

    except KeyboardInterrupt:

        print("\nTest stopped.")

        return 0

    finally:

        mqtt_client.close()
        api.close()


if __name__ == "__main__":
    raise SystemExit(main())
