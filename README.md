# Cherubini ORA WRX

Control ORA WRX awnings from Home Assistant through the Cherubini META cloud. Each awning appears as a cover with open, close, stop and position controls.

1. In **Settings → Marketplace → Add from link**, paste `https://github.com/XtracT/ha-cherubini-ora`.
2. Install **Cherubini ORA WRX**. Restart Home Assistant if prompted.
3. Go to **Settings → Devices & services → Add integration → Cherubini ORA WRX**.
4. Enter your META **system username** (`vrt@…`) and password. Find it under **User profile → User access**.

A shared login can sign the phone out. [Set up a dedicated user](docs/account.md) if needed.

Positions follow META. Use **Configure → Reverse direction** for awnings that run the other way. Check direction before enabling automations.

[Testing and limitations](docs/testing.md)
