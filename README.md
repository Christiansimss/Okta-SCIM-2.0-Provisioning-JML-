# 🔄 Okta SCIM 2.0 Provisioning: Joiner → Mover → Leaver

I built a Python SCIM 2.0 server and connected it to Okta Lifecycle Management to automate Joiner / Mover / Leaver provisioning, including profile sync, deprovisioning and group push. I inspected the raw SCIM API traffic for each event to confirm provisioning worked at the protocol level, not just in the Okta console.

---

## 💡 Why I Built This

In IT support at Kaiser Permanente and Sutter Health, I handled the manual side of access: creating accounts for new hires, updating access when people changed roles, and chasing down accounts that were never disabled when someone left. This lab automates that entire lifecycle so the identity provider, not a ticket queue, keeps every downstream app in sync.

---

## ✅ What This Lab Demonstrates

- Automated **user provisioning and deprovisioning** with Okta Lifecycle Management
- How **SCIM 2.0** works at the API level (`POST`, `PUT`, `PATCH`, `GET`)
- **Joiner / Mover / Leaver** workflows end to end
- **Group Push** to manage downstream access through group membership
- Securing a provisioning connector with **bearer token authentication**
- Troubleshooting provisioning by reading **raw request logs**

---

## 🏗️ Architecture

```
┌──────────────┐     HTTPS (SCIM 2.0)      ┌──────────────┐     HTTP      ┌───────────────────────┐
│     Okta     │ ────────────────────────▶ │ ngrok tunnel │ ────────────▶ │ Python SCIM server    │
│ (Lifecycle   │   Bearer token in header  │  (public     │               │ (Flask, localhost:8080)│
│  Management) │ ◀──────────────────────── │   HTTPS URL) │ ◀──────────── │ + request log         │
└──────────────┘      JSON responses       └──────────────┘               └───────────────────────┘
```

| Component | Role |
|---|---|
| Okta (Integrator Free Plan) | Identity provider; source of truth for users and groups |
| `src/scim_server.py` | Target "app" that receives SCIM requests and stores users/groups |
| ngrok | Gives the local server a public HTTPS URL Okta can reach |
| `logs/scim_requests.log` | Every request Okta sends, with method, path, body and status |

---

## 🧰 Tech Stack

Okta Lifecycle Management · SCIM 2.0 · Python 3 · Flask · ngrok · REST APIs

---

## Phase 1: Build and Expose the SCIM Server

### Step 1: Set up the project

```bash
git clone https://github.com/Christiansimss/Okta-SCIM-2.0-Provisioning-JML-.git
cd Okta-SCIM-2.0-Provisioning-JML-
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### Step 2: Start the server with a bearer token

Generate a long random token. Okta will send it with every request, and the server rejects anything without it.

```bash
export SCIM_TOKEN=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
echo $SCIM_TOKEN        # copy this, you'll paste it into Okta in Step 6
python src/scim_server.py
```

![Step 2 – SCIM server running](screenshots/02-server-running.png)

### Step 3: Expose the server with ngrok

In a second terminal:

```bash
ngrok http 8080
```

Copy the `https://....ngrok-free.app` forwarding URL.

![Step 3 – ngrok tunnel](screenshots/03-ngrok-tunnel.png)

---

## Phase 2: Connect Okta

### Step 4: Create the app integration

**Okta Admin Console → Applications → Applications → Create App Integration → SAML 2.0**

- App name: `SCIM JML Lab`
- Single sign-on URL and Audience URI: placeholder values (e.g. `https://example.com/sso`). This lab tests provisioning, not SSO.

![Step 4 – App integration created](screenshots/04-app-integration.png)

### Step 5: Turn on SCIM provisioning

**General tab → App Settings → Edit → Provisioning: SCIM → Save**

![Step 5 – SCIM enabled](screenshots/05-scim-enabled.png)

### Step 6: Configure the SCIM connection

**Provisioning tab → Integration → Edit**

| Setting | Value |
|---|---|
| SCIM connector base URL | `https://<your-ngrok-url>/scim/v2` |
| Unique identifier field for users | `userName` |
| Supported provisioning actions | Push New Users, Push Profile Updates, Push Groups, Import New Users and Profile Updates |
| Authentication Mode | HTTP Header |
| Authorization | Bearer `<your SCIM_TOKEN>` |

Click **Test Connector Configuration**, then **Save**.

![Step 6 – Connector test passed](screenshots/06-connector-test.png)

### Step 7: Enable lifecycle actions

**Provisioning tab → To App → Edit** and enable:

- ✅ Create Users
- ✅ Update User Attributes
- ✅ Deactivate Users

![Step 7 – To App settings](screenshots/07-to-app-settings.png)

---

## Phase 3: Test the Lifecycle

For each test, take two screenshots: the action in Okta, and the request that showed up in the server log.

### Step 8: 🟢 Joiner (new hire)

Create a test user in Okta (**Directory → People → Add Person**) and assign them to `SCIM JML Lab`.

**Expected:** `POST /scim/v2/Users` → `201 Created`

![Step 8a – Joiner in Okta](screenshots/08a-joiner-okta.png)
![Step 8b – Joiner request log](screenshots/08b-joiner-log.png)

### Step 9: 🟡 Mover (role change)

Edit the user's profile in Okta (e.g. change **Title** or **Department**).

**Expected:** `PUT /scim/v2/Users/{id}` → `200 OK` with the updated attribute

![Step 9a – Mover in Okta](screenshots/09a-mover-okta.png)
![Step 9b – Mover request log](screenshots/09b-mover-log.png)

### Step 10: 🔴 Leaver (offboarding)

Deactivate the user in Okta (or unassign them from the app).

**Expected:** a `PATCH` or `PUT` setting `"active": false` → `200 OK`. The account is disabled, not deleted, which keeps the audit trail.

![Step 10a – Leaver in Okta](screenshots/10a-leaver-okta.png)
![Step 10b – Leaver request log](screenshots/10b-leaver-log.png)

### Step 11: 👥 Group Push

Create a group in Okta (e.g. `Lab-Sales`), add users, then **Push Groups tab → Push Groups → find by name**.

**Expected:** `POST /scim/v2/Groups` → `201 Created`, followed by `PATCH` requests for membership changes

![Step 11a – Group Push in Okta](screenshots/11a-group-push-okta.png)
![Step 11b – Group Push request log](screenshots/11b-group-push-log.png)

### Step 12: Verify the target app's state

Open `http://localhost:8080/` to see every user and group the server holds.

![Step 12 – Final state](screenshots/12-final-state.png)

---

## 📊 Results

| Lifecycle Event | Okta Action | SCIM Request | Result |
|---|---|---|---|
| Joiner | Assign user to app | `POST /Users` | <!-- e.g. 201 Created --> |
| Mover | Update profile attribute | `PUT /Users/{id}` | <!-- --> |
| Leaver | Deactivate / unassign user | `PATCH /Users/{id}` (`active: false`) | <!-- --> |
| Group Push | Push group + members | `POST /Groups`, `PATCH /Groups/{id}` | <!-- --> |

---

## 🛠️ Issues I Hit and How I Fixed Them

| Symptom | Cause | Fix |
|---|---|---|
| <!-- e.g. Connector test returned 401 --> | <!-- --> | <!-- --> |

---

## 🧠 What I Learned

- <!-- Write 3–4 bullets in your own words after finishing the lab -->

---

## 🔗 Related Projects

- [Hybrid Identity Sync: On-Prem AD → Entra ID → Okta](https://github.com/Christiansimss/Hybrid-Identity-Sync-On-Prem-AD---Entra-ID---Okta)
- [Full IAM portfolio](https://github.com/Christiansimss)
