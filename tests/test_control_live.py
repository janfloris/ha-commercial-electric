
"""Live device control test for Commercial Electric."""

import getpass
import logging
import time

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


def verify_state(api, device_id, expected):
    """Verify the reported device state."""

    for attempt in range(5):

        device = api.get_device(device_id)

        attributes = device.get("attr") or {}

        actual = str(attributes.get("OnOff"))

        if actual == str(expected):

            print(
                "State verification: PASSED"
            )

            return True

        if attempt < 4:
            time.sleep(2)

    print(
        f"State verification: FAILED "
        f"(expected {expected}, received {actual})"
    )

    return False


def main():

    print("=" * 50)
    print("Commercial Electric Device Control Test")
    print("=" * 50)

    email = input("SP1 email: ").strip()
    password = getpass.getpass("SP1 password: ")

    api = CommercialElectricAPI(email, password)

    mqtt_client = CommercialElectricMQTT(api)

    try:

        api.login()

        print("\nAuthentication: PASSED")

        switches = api.discover_switches()

        if not switches:
            print("No switchable devices found.")
            return 1

        print("\nAvailable devices:")

        for index, device in enumerate(switches, 1):

            print(
                f"{index}. {device.get('name')}"
                f" (Online: {device.get('online')})"
            )

        selection = int(input("\nSelect device: "))

        if not 1 <= selection <= len(switches):
            print("Invalid selection.")
            return 1

        device = switches[selection - 1]
        device_id = device["devId"]

        mqtt_client.connect()

        print("\nMQTT connection: PASSED")

        while True:

            print("\n" + "=" * 40)
            print("1. Turn ON")
            print("2. Turn OFF")
            print("3. Read current state")
            print("4. Read MQTT attributes")
            print("5. Refresh authentication and reconnect")
            print("0. Exit")
            print("=" * 40)

            choice = input(
                "Select option: "
            ).strip()

            try:

                if choice == "1":

                    mqtt_client.turn_on(device)

                    print("Turn ON command: PASSED")

                    verify_state(
                        api,
                        device_id,
                        1,
                    )

                elif choice == "2":

                    mqtt_client.turn_off(device)

                    print("Turn OFF command: PASSED")

                    verify_state(
                        api,
                        device_id,
                        0,
                    )

                elif choice == "3":

                    current = api.get_device(
                        device_id
                    )

                    attr = current.get("attr") or {}

                    state = {
                        "1": "ON",
                        "0": "OFF",
                    }.get(
                        str(attr.get("OnOff")),
                        "UNKNOWN",
                    )

                    print("Online:", current.get("online"))
                    print("State:", state)

                elif choice == "4":

                    response = mqtt_client.get_attributes(
                        device
                    )

                    payload = response.get("payload") or {}

                    print(
                        "Attributes:",
                        payload.get("attr"),
                    )

                elif choice == "5":

                    api.refresh_tokens()

                    mqtt_client.reconnect()

                    print(
                        "Token refresh and reconnection: PASSED"
                    )

                elif choice == "0":

                    break

                else:

                    print("Invalid option.")

            except CommercialElectricError as error:

                print("\nCommand failed:", error)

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
