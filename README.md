# Okta SCIM 2.0 Provisioning Lab (Joiner / Mover / Leaver)

I wanted to see what actually happens when Okta provisions a user into an app, not just the green checkmark in the admin console. So I wrote a small SCIM 2.0 server in Python, put it behind an ngrok tunnel, and pointed Okta Lifecycle Management at it. Then I ran a new hire, a role change, an offboarding and a group push through it and logged every request Okta sent.

## Why

Most of the IAM job postings I've looked at mention user lifecycle automation or SCIM somewhere. I understood the idea (create the account when someone's hired, update it when they move, disable it when they leave), but I hadn't seen the API calls behind it. Building the receiving end myself was the easiest way to see them.

## Setup

```
Okta  --(HTTPS + bearer token)-->  ngrok  -->  scim_server.py (Flask, port 8080)
```

- **Okta Integrator Free Plan**: the identity provider
- **src/scim_server.py**: stands in for the "app". It stores users and groups in memory and logs every request to `logs/scim_requests.log`
- **ngrok**: gives the local server a public HTTPS URL so Okta can reach it

I used port 8080 instead of 5000 because macOS uses 5000 for AirPlay.

---

## Part 1: Get the server running

### 1. Install

```bash
git clone https://github.com/Christiansimss/Okta-SCIM-2.0-Provisioning-JML-.git
cd Okta-SCIM-2.0-Provisioning-JML-
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Start the server

The server won't start without a token, and it rejects any request that doesn't send it. I generated a random one:

```bash
export SCIM_TOKEN=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
echo $SCIM_TOKEN    # save this for step 6
python src/scim_server.py
```

![Server running](screenshots/02-server-running.png)

### 3. Open the tunnel

In a second terminal:

```bash
ngrok http 8080
```

Copy the `https://...ngrok-free.app` URL. It changes every time you restart ngrok on the free plan, so if you restart it, update the URL in Okta too.

![ngrok tunnel](screenshots/03-ngrok-tunnel.png)

---

## Part 2: Connect Okta

### 4. Create the app

In the Okta admin console: **Applications > Create App Integration > SAML 2.0**. I named it `SCIM JML Lab` and used placeholder SSO URLs, since I was only testing provisioning here.

![App created](screenshots/04-app-integration.png)

### 5. Turn on SCIM

**General > App Settings > Edit**, set Provisioning to **SCIM**, and save. A Provisioning tab shows up after this.

![SCIM enabled](screenshots/05-scim-enabled.png)

### 6. Point Okta at the server

**Provisioning > Integration > Edit**

| Setting | What I used |
|---|---|
| SCIM connector base URL | `https://<ngrok-url>/scim/v2` |
| Unique identifier field | `userName` |
| Provisioning actions | Push New Users, Push Profile Updates, Push Groups, Import New Users and Profile Updates |
| Authentication Mode | HTTP Header |
| Authorization | the `SCIM_TOKEN` from step 2 |

Then **Test Connector Configuration** and save.

![Connector test](screenshots/06-connector-test.png)

### 7. Turn on lifecycle actions

**Provisioning > To App > Edit**: enable Create Users, Update User Attributes and Deactivate Users.

![To App settings](screenshots/07-to-app-settings.png)

---

## Part 3: Run the lifecycle

For each test I took one screenshot in Okta and one of the server log so you can see both sides.

### 8. Joiner

Created a test user in **Directory > People** and assigned them to the app.

Okta sent `POST /scim/v2/Users` and the server returned `201`.

![Joiner in Okta](screenshots/08a-joiner-okta.png)
![Joiner log](screenshots/08b-joiner-log.png)

### 9. Mover

Changed the user's title and department in Okta.

Okta sent `PUT /scim/v2/Users/{id}` with the full updated profile, and the server returned `200`.

![Mover in Okta](screenshots/09a-mover-okta.png)
![Mover log](screenshots/09b-mover-log.png)

### 10. Leaver

Deactivated the user in Okta.

Okta didn't send a delete. It set `"active": false` on the user, so the account is disabled but still there. That makes sense for auditing.

![Leaver in Okta](screenshots/10a-leaver-okta.png)
![Leaver log](screenshots/10b-leaver-log.png)

### 11. Group push

Created a group called `Lab-Sales`, added the user, and pushed it from the **Push Groups** tab.

Okta created the group with `POST /scim/v2/Groups`, then sent `PATCH` requests whenever membership changed.

![Group push in Okta](screenshots/11a-group-push-okta.png)
![Group push log](screenshots/11b-group-push-log.png)

### 12. Check the end result

`http://localhost:8080/` shows everything the server is holding.

![Final state](screenshots/12-final-state.png)

---

## Results

| Event | What I did in Okta | Request Okta sent | Response |
|---|---|---|---|
| Joiner | Assigned user to app | `POST /Users` | |
| Mover | Changed title/department | `PUT /Users/{id}` | |
| Leaver | Deactivated user | `active: false` | |
| Group push | Pushed `Lab-Sales` | `POST /Groups`, then `PATCH` | |

## Problems I ran into

<!-- Write these as they happen, in your own words. Example: -->
<!-- - **Connector test failed with a 401.** I'd pasted the token with "Bearer " in front, so Okta sent "Bearer Bearer ...". Removed it and the test passed. -->

## What I took away from it

<!-- 3-4 short bullets, your own words -->

---

Other labs: [Hybrid Identity: AD → Entra ID → Okta](https://github.com/Christiansimss/Hybrid-Identity-Sync-On-Prem-AD---Entra-ID---Okta) · [all projects](https://github.com/Christiansimss)
