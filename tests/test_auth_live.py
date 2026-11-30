
"""Live authentication test for Commercial Electric."""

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
    print("Commercial Electric API Authentication Test")
    print("=" * 50)

    email = input("SP1 email: ").strip()
    password = getpass.getpass("SP1 password: ")

    api = CommercialElectricAPI(email, password)

    try:

        print("\nTesting authentication...")

        api.login()

        assert api.is_authenticated

        print("Authentication: PASSED")

        print("\nTesting token refresh...")

        api.refresh_tokens()

        assert api.is_authenticated

        print("Token refresh: PASSED")

        print("\nAll authentication tests passed!")

    except CommercialElectricError as error:

        print("\nTest failed:", error)
        return 1

    finally:

        api.close()

    assert not api.is_authenticated

    print("Client cleanup: PASSED")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
