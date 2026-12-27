# Dedicated META user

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
