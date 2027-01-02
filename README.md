# Cherubini ORA WRX for Home Assistant

Control your Cherubini ORA WRX awnings from Home Assistant. Each awning appears as a **cover** that you can open, close, stop or move to a percentage.

This unofficial integration uses the Cherubini META cloud. It needs internet access and an awning you can already control in META. Your phone can stay off once setup is complete.

## Before you start

In META, open **User profile → User access** and copy your **system username** (starts with `vrt@`). You’ll need that username and a password, even if you normally sign in by email link.

Sharing a login can sign your phone out. To keep the logins separate, give Home Assistant its own META user.

<details>
<summary>Create or remove a dedicated META user</summary>

A separate login lets Home Assistant use its own credentials. You need an account that can manage users in the existing META home.

1. Open that home in META. Tap **+ → User → Create new user**.
2. Enter an email address you control for Home Assistant. Tap **Create**.
3. Open the registration email on a phone with META installed. Complete registration and check that the new profile sees the intended awnings.
4. Tap **Settings → pencil beside your name → User access**. Copy the full **Username**. This differs from the email address and saved profile name.
5. If you normally use an email link, set a password under **New password → Confirm new password → Save**. Make sure you are editing the new profile.
6. In Home Assistant, enter that username and password when adding **Cherubini ORA WRX**.

If **User** is missing, ask the virtual gateway administrator to invite you. The virtual user form in META 1.16.0 takes an email address. Check the actual access granted, which may include the whole home. Use a standard user where possible.

To revoke access, remove the integration entry, then select **+ → User → Delete a user** in the managing META profile. Verify the account before confirming.

These menu paths come from the Android app. The separate invitation and simultaneous use of two accounts still need live verification.

</details>

## Install

1. In Home Assistant, go to **Settings → Marketplace → Add from link** and paste the repository URL.

   ```text
   https://github.com/XtracT/ha-cherubini-ora
   ```

2. Install **Cherubini ORA WRX**. Restart Home Assistant if prompted.
3. Go to **Settings → Devices & services → Add integration** and search for **Cherubini ORA WRX**.
4. Enter your META system username and password.

<details>
<summary>Manual installation</summary>

Copy [custom_components/cherubini_ora](custom_components/cherubini_ora) to `/config/custom_components/cherubini_ora` and restart Home Assistant. Continue from step 3 above.

</details>

## Check the direction

Before enabling automations, try a small position change while watching the awning. Keep the remote handy. **Stop and the 0% endpoint follow the META Android app’s commands but haven’t been tested on real motors.** If the awning moves the wrong way, choose **Configure → Reverse direction** and select that awning. This reverses both commands and the displayed position.

Home Assistant treats **0% as closed** and **100% as open**. META uses the same motor target for 99% and 100%.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Sign-in fails or returns a delayed HTTP 404 | Copy the full system username from META. Your email address and profile name won’t work as substitutes. |
| An awning is missing | Check that the same META user can see and control it in the app. |
| The position looks stale | Updates normally arrive once a minute. After a command, the integration checks about every three seconds for up to two minutes. |
| A command times out | Check the awning before sending another command. The motor may have moved. The integration never retries a movement automatically. |

If you [report a problem](https://github.com/XtracT/ha-cherubini-ora/issues), include your Home Assistant and integration versions. Remove credentials, tokens and device identifiers from logs.

## Technical details

<details>
<summary>Cloud connection and credential storage</summary>

The integration uses the private META API at `https://chcloud.it`, which may change. It requires no phone, ADB, radio bridge or local IP address during operation. Positions come from the motor’s reported state.

Home Assistant stores your credentials in the integration’s config entry. Protect your configuration and backups. All awnings in the entry share one session. The token stays in memory. The integration signs in at startup and renews the session if META rejects it during a dashboard read. The vendor hasn’t published a session lifetime.

</details>

<details>
<summary>Hardware tests and local test setup</summary>

- Two real ORA WRX motors moved from 100% to 80% and back through standalone Python requests. Intermediate positions and the final values were read from the cloud.
- The integration parser recognized both motors in a redacted dashboard from that installation.
- Home Assistant Core 2026.12.3 loaded the component locally. Tests use synthetic responses for authentication, entity setup, service calls, options and failure handling.

Use Python 3.14 and install `homeassistant==2026.12.3`, `pytest` and `pytest-asyncio` in a virtual environment. From the repository root, run `python -m pytest -q`. No real credentials or motor connection are needed.

</details>

## License

[MIT](LICENSE) © 2026 XtracT
