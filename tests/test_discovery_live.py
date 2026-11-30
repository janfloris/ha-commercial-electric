
"""Live device discovery test for Commercial Electric."""

import getpass
import logging

from custom_components.commercial_electric.api import (
    CommercialElectricAPI,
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


def main():

    print("=" * 50)
    print("Commercial Electric Device Discovery Test")
    print("=" * 50)

    email = input("SP1 email: ").strip()
    password = getpass.getpass("SP1 password: ")

    api = CommercialElectricAPI(email, password)

    try:

        api.login()

        print("\nAuthentication: PASSED")

        print("\nDiscovering switchable devices...")

        switches = api.discover_switches()

        print("Switches found:", len(switches))

        if not switches:
            print("No switchable devices found.")
            return 1

        for device in switches:

            attributes = device.get("attr") or {}

            print("\n" + "-" * 50)
            print("Name:", device.get("name"))
            print("Device ID:", device.get("devId"))
            print("Device type:", device.get("devType"))
            print("Product ID:", device.get("productId"))
            print("Home:", device.get("homeName"))
            print("Online:", device.get("online"))
            print("OnOff:", attributes.get("OnOff"))
            print("RSSI:", attributes.get("Rssi"))

        print("\nDevice discovery: PASSED")

        print("\nTesting discovery after token refresh...")

        api.refresh_tokens()

        switches = api.discover_switches()

        assert switches, "No devices after token refresh"

        print("Discovery after token refresh: PASSED")

        device_id = switches[0]["devId"]

        while True:

            choice = input(
                "\nPress ENTER to refresh device state "
                "or Q to exit: "
            ).strip().lower()

            if choice == "q":
                break

            device = api.get_device(device_id)

            attributes = device.get("attr") or {}

            on_off = attributes.get("OnOff")

            state = {
                "1": "ON",
                "0": "OFF",
            }.get(str(on_off), "UNKNOWN")

            print("\nDevice:", device.get("name"))
            print("Online:", device.get("online"))
            print("State:", state)

        print("\nAll discovery tests passed!")

        return 0

    except CommercialElectricError as error:

        print("\nTest failed:", error)
        return 1

    except KeyboardInterrupt:

        print("\nTest stopped.")
        return 0

    finally:

        api.close()


if __name__ == "__main__":
    raise SystemExit(main())
