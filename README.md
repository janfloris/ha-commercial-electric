# Commercial Electric for Home Assistant

An unofficial custom integration for controlling and monitoring Commercial Electric smart plugs in Home Assistant using the cloud service associated with the SP1 mobile app.

![Status](https://img.shields.io/badge/status-early%20development-orange)
![IoT class](https://img.shields.io/badge/IoT%20class-cloud%20polling-blue)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

## Features

- Automatic discovery of devices associated with your SP1 account.
- Turn smart plugs on and off from Home Assistant.
- Monitor plug state, including changes made using the physical button.
- Wi-Fi signal strength sensor (RSSI in dBm).
- Automatic device availability monitoring.
- Automatic cloud authentication and MQTT connection recovery.
- Configuration through the Home Assistant user interface.
- Downloadable integration diagnostics.

## Supported devices

| Device | Model | Status |
| --- | --- | --- |
| Commercial Electric Smart Plug 15A | HPPA11SW | Tested |

Other devices using the SP1 cloud service may work, but have not been verified. Compatibility with other Commercial Electric products or mobile apps is not guaranteed.

## Requirements

- A working Home Assistant installation.
- A Commercial Electric smart plug already configured using the SP1 app.
- A valid SP1 account and its email address and password.
- Internet access for both Home Assistant and the smart plug.

Development and manual testing have been performed on Home Assistant OS with Home Assistant Core 2026.11.3. Earlier versions have not been verified.

## Installation

### Manual installation

1. Download or clone this repository.
2. Copy the `custom_components/commercial_electric` directory into the `custom_components` directory inside your Home Assistant configuration directory.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services**.
5. Select **Add integration**.
6. Search for **Commercial Electric**.
7. Enter your SP1 account email address and password.
8. Complete the configuration process.

Your Home Assistant configuration should contain the following directory structure:

```text
config/
└── custom_components/
    └── commercial_electric/
        ├── __init__.py
        ├── api.py
        ├── config_flow.py
        ├── const.py
        ├── coordinator.py
        ├── diagnostics.py
        ├── exceptions.py
        ├── manifest.json
        ├── mqtt_client.py
        ├── sensor.py
        ├── strings.json
        ├── switch.py
        └── translations/
            └── en.json
```

Home Assistant installs the integration's declared Python dependencies automatically.

### HACS installation

HACS support is planned but has not yet been verified. Use manual installation for now.

## Entities

Each compatible device can expose the following entities:

| Entity | Type | Description |
| --- | --- | --- |
| Smart plug | Switch | Controls and monitors the outlet's on/off state. |
| Wi-Fi signal strength | Diagnostic sensor | Reports the device's Wi-Fi signal strength in dBm when available. |

Entity IDs are assigned by Home Assistant and depend on the device name and existing entities.

## How it works

The integration communicates with the Commercial Electric cloud using HTTPS for authentication, device discovery and state polling, and MQTT over secure WebSockets for device control.

Device state is normally polled every 30 seconds. After a switch command, the integration also attempts to confirm the requested state through the cloud API.

If a plug loses its internet connection, Home Assistant marks the device unavailable once the cloud reports it offline. The integration attempts to recover automatically when connectivity returns.

## Important limitations

- This is a cloud-dependent integration. Local LAN control is not currently supported.
- Both Home Assistant and the plug require internet access.
- Changes made using the physical button may take a polling cycle or longer to appear in Home Assistant.
- Signing in through the integration may invalidate an existing SP1 app session. Signing in again through the app may also interrupt the integration's session.
- Vendor cloud API changes or service outages may affect functionality.
- Extended cloud outages, other plug models and earlier Home Assistant releases have not been verified.

## Troubleshooting

### The integration cannot authenticate

Verify your SP1 account credentials and confirm that Home Assistant has internet access. If Home Assistant requests reauthentication, follow the prompts under **Settings → Devices & services**.

### The plug is unavailable

Check that the plug has power, is connected to Wi-Fi and has internet access. Confirm that Home Assistant can access the internet. Allow time for the next polling cycle and automatic reconnection before attempting to reload the integration.

### The plug does not respond to commands

Check whether the integration has a working MQTT connection. Device monitoring may continue over HTTPS during some MQTT connection failures even though control is temporarily unavailable.

### Enable debug logging

Open **Settings → Devices & services**, locate the Commercial Electric integration and select **Enable debug logging** from its menu. Reproduce the issue, then disable debug logging to retrieve the log.

Alternatively, add the following to `configuration.yaml`, merging it into any existing `logger` configuration:

```yaml
logger:
  logs:
    custom_components.commercial_electric: debug
```

Restart Home Assistant after changing the YAML configuration.

### Download diagnostics

Open the Commercial Electric integration under **Settings → Devices & services** and select **Download diagnostics** from the integration entry menu.

Diagnostics include connection status, device counts and selected device information. Review diagnostics and logs before sharing them publicly, as Home Assistant may include additional system metadata.

## Security and privacy

The integration uses HTTPS and secure MQTT WebSockets with TLS certificate verification. Account credentials are stored in the Home Assistant configuration entry to support authentication and automatic recovery. Protect your Home Assistant configuration and backups accordingly.

The integration communicates with the vendor cloud service; it is not a local-only solution. Do not include passwords, tokens, account identifiers or unreviewed logs in public issue reports.

## Development status

The integration is in early development. The HPPA11SW has been manually tested for discovery, switching, physical button synchronization, signal strength reporting, device power interruptions, internet interruptions and authentication recovery.

Automated testing and long-term reliability testing remain outstanding.

## Roadmap

- [ ] Complete security and resource lifecycle review.
- [ ] Add automated tests.
- [ ] Validate HACS compatibility.
- [ ] Verify compatibility with additional SP1 devices.
- [ ] Investigate local LAN control.

## Reporting issues

When reporting a problem, include your Home Assistant version, integration version, plug model, steps to reproduce the issue and relevant sanitized logs or diagnostics.

## License

This project is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.

## Disclaimer

This is an independent, unofficial project and is not affiliated with, endorsed by or supported by Commercial Electric, The Home Depot, Leedarson or the SP1 cloud service operator. Product names and trademarks belong to their respective owners.

The integration depends on an unofficial cloud protocol that may change without notice.

### Installation via HACS (Recommended)

1. Open HACS in Home Assistant.
2. Click the three-dot menu in the top-right corner.
3. Select **Custom repositories**.
4. Enter the following repository URL:

   https://github.com/janfloris/ha-commercial-electric

5. Select **Integration** as the category.
6. Click **Add**.
7. Search for **Commercial Electric** in HACS.
8. Select the integration and click **Download**.
9. Restart Home Assistant.
10. Navigate to **Settings → Devices & services**.
11. Click **Add integration**.
12. Search for **Commercial Electric**.
13. Enter your existing SP1 account credentials.

The integration will automatically discover supported devices
associated with your account.