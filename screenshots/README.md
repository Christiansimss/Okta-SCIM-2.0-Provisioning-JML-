# Screenshots

Save each screenshot here with exactly these names and it will appear in the main README automatically.

| File name | What to capture |
|---|---|
| `02-server-running.png` | Terminal showing the SCIM server started on port 8080 |
| `03-ngrok-tunnel.png` | ngrok window with the HTTPS forwarding URL |
| `04-app-integration.png` | The new `SCIM JML Lab` app in Okta |
| `05-scim-enabled.png` | General tab with Provisioning set to SCIM |
| `06-connector-test.png` | Integration settings + successful connector test |
| `07-to-app-settings.png` | To App tab with Create / Update / Deactivate enabled |
| `08a-joiner-okta.png` | User assigned to the app in Okta |
| `08b-joiner-log.png` | Server log showing `POST /scim/v2/Users` → 201 |
| `09a-mover-okta.png` | Profile change in Okta |
| `09b-mover-log.png` | Server log showing `PUT /scim/v2/Users/{id}` → 200 |
| `10a-leaver-okta.png` | User deactivated in Okta |
| `10b-leaver-log.png` | Server log showing `active: false` → 200 |
| `11a-group-push-okta.png` | Push Groups tab showing the pushed group |
| `11b-group-push-log.png` | Server log showing `POST /scim/v2/Groups` → 201 |
| `12-final-state.png` | Browser at `http://localhost:8080/` showing users and groups |

**Before you upload:** blur or crop your bearer token, Okta org URL and any real email addresses.
