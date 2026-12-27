# Operation and testing

The integration uses the private META cloud API at `https://chcloud.it`. It needs internet access. No phone, ADB, radio bridge or local IP address is required during operation.

Home Assistant stores the credentials in its config entry. Protect your configuration and backups. The session token stays in memory. All awnings in the entry share one session. The client signs in at startup and renews an explicitly rejected session when reading the dashboard. It never retries a movement automatically. Check the actual position after a timeout.

The dashboard is polled every minute and about every three seconds after a command, for up to two minutes. Position comes from the device's reported state. META reports 99 at the 100% endpoint, so 99 and 100 use the same motor target.

## Evidence

- Two real ORA WRX motors moved from 100% to 80% and back through standalone Python requests. Intermediate positions and the final values were read from the cloud.
- The integration parser recognized both motors in a redacted dashboard from that installation.
- Home Assistant Core 2026.12.3 loaded the component locally. Tests use synthetic responses for authentication, entity setup, service calls, options and failure handling.
- Stop and the 0% endpoint follow the META Android app's commands. They have not yet been exercised on real motors. Check the physical direction under supervision and keep the manual remote available.
- The vendor does not publish a session lifetime here. The cloud API may change. A delayed HTTP 404 was observed with the wrong login details. Check the system username first.

## Local tests

Use Python 3.14 and install `homeassistant==2026.12.3`, `pytest` and `pytest-asyncio` in a virtual environment. From the repository root, run `python -m pytest -q`. No real credentials or motor connection are needed.

## Manual installation

Copy `custom_components/cherubini_ora` to `/config/custom_components/cherubini_ora` and restart Home Assistant. Add the integration under **Settings → Devices & services**.
