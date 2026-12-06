"""
Minimal SCIM 2.0 server for testing Okta Lifecycle Management (Joiner / Mover / Leaver).

- Stores users and groups in memory (resets when the server restarts).
- Requires a bearer token on every request (set SCIM_TOKEN before starting).
- Logs every request Okta sends (method, path, body) to the console and to logs/scim_requests.log,
  so you can see exactly what happens at the protocol level for each lifecycle event.

Run:
    export SCIM_TOKEN="your-long-random-token"
    python src/scim_server.py
"""

import json
import logging
import os
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, request

PORT = int(os.environ.get("SCIM_PORT", 8080))
TOKEN = os.environ.get("SCIM_TOKEN")
if not TOKEN:
    raise SystemExit("Set SCIM_TOKEN before starting, e.g. export SCIM_TOKEN='a-long-random-string'")

USER_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:User"
GROUP_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:Group"
LIST_SCHEMA = "urn:ietf:params:scim:api:messages:2.0:ListResponse"
ERROR_SCHEMA = "urn:ietf:params:scim:api:messages:2.0:Error"

users = {}   # id -> user resource
groups = {}  # id -> group resource

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(os.path.join(LOG_DIR, "scim_requests.log"))],
)
log = logging.getLogger("scim")

app = Flask(__name__)


# ---------- helpers ----------

def now():
    return datetime.now(timezone.utc).isoformat()


def scim_error(status, detail):
    return jsonify({"schemas": [ERROR_SCHEMA], "status": str(status), "detail": detail}), status


def list_response(resources, start=1):
    return jsonify({
        "schemas": [LIST_SCHEMA],
        "totalResults": len(resources),
        "startIndex": start,
        "itemsPerPage": len(resources),
        "Resources": resources,
    })


def parse_eq_filter(expr):
    """Supports the simple filters Okta sends, e.g.  userName eq "jane@example.com" """
    if not expr or " eq " not in expr:
        return None, None
    attr, value = expr.split(" eq ", 1)
    return attr.strip(), value.strip().strip('"')


@app.before_request
def check_auth_and_log():
    body = request.get_json(silent=True)
    log.info("%s %s %s", request.method, request.full_path.rstrip("?"),
             json.dumps(body) if body else "")
    if request.path.startswith("/scim/v2"):
        if request.headers.get("Authorization", "") != f"Bearer {TOKEN}":
            log.info("  -> 401 Unauthorized (bad or missing bearer token)")
            return scim_error(401, "Unauthorized")


@app.after_request
def log_status(response):
    log.info("  -> %s", response.status)
    return response


# ---------- Users ----------

@app.get("/scim/v2/Users")
def list_users():
    attr, value = parse_eq_filter(request.args.get("filter"))
    result = list(users.values())
    if attr == "userName":
        result = [u for u in result if u["userName"].lower() == value.lower()]
    return list_response(result)


@app.get("/scim/v2/Users/<uid>")
def get_user(uid):
    user = users.get(uid)
    return jsonify(user) if user else scim_error(404, "User not found")


@app.post("/scim/v2/Users")
def create_user():  # JOINER
    data = request.get_json()
    if any(u["userName"].lower() == data["userName"].lower() for u in users.values()):
        return scim_error(409, "User already exists")
    uid = str(uuid.uuid4())
    user = {**data, "id": uid, "schemas": [USER_SCHEMA],
            "active": data.get("active", True),
            "meta": {"resourceType": "User", "created": now(), "lastModified": now()}}
    users[uid] = user
    return jsonify(user), 201


@app.put("/scim/v2/Users/<uid>")
def replace_user(uid):  # MOVER (profile update) or LEAVER (active=false)
    if uid not in users:
        return scim_error(404, "User not found")
    data = request.get_json()
    created = users[uid]["meta"]["created"]
    users[uid] = {**data, "id": uid, "schemas": [USER_SCHEMA],
                  "meta": {"resourceType": "User", "created": created, "lastModified": now()}}
    return jsonify(users[uid])


@app.patch("/scim/v2/Users/<uid>")
def patch_user(uid):  # Okta often sends PATCH {active:false} to deactivate (LEAVER)
    user = users.get(uid)
    if not user:
        return scim_error(404, "User not found")
    for op in request.get_json().get("Operations", []):
        value = op.get("value")
        path = op.get("path")
        if path:
            user[path] = value
        elif isinstance(value, dict):
            user.update(value)
    user["meta"]["lastModified"] = now()
    return jsonify(user)


@app.delete("/scim/v2/Users/<uid>")
def delete_user(uid):
    users.pop(uid, None)
    return "", 204


# ---------- Groups (Group Push) ----------

@app.get("/scim/v2/Groups")
def list_groups():
    attr, value = parse_eq_filter(request.args.get("filter"))
    result = list(groups.values())
    if attr == "displayName":
        result = [g for g in result if g["displayName"] == value]
    return list_response(result)


@app.get("/scim/v2/Groups/<gid>")
def get_group(gid):
    group = groups.get(gid)
    return jsonify(group) if group else scim_error(404, "Group not found")


@app.post("/scim/v2/Groups")
def create_group():
    data = request.get_json()
    gid = str(uuid.uuid4())
    group = {"schemas": [GROUP_SCHEMA], "id": gid, "displayName": data["displayName"],
             "members": data.get("members", []),
             "meta": {"resourceType": "Group", "created": now(), "lastModified": now()}}
    groups[gid] = group
    return jsonify(group), 201


@app.put("/scim/v2/Groups/<gid>")
def replace_group(gid):
    if gid not in groups:
        return scim_error(404, "Group not found")
    data = request.get_json()
    groups[gid].update({"displayName": data["displayName"], "members": data.get("members", [])})
    groups[gid]["meta"]["lastModified"] = now()
    return jsonify(groups[gid])


@app.patch("/scim/v2/Groups/<gid>")
def patch_group(gid):  # membership add / remove / rename
    group = groups.get(gid)
    if not group:
        return scim_error(404, "Group not found")
    for op in request.get_json().get("Operations", []):
        kind = op.get("op", "").lower()
        path = op.get("path") or ""
        value = op.get("value")
        if kind == "add" and path == "members":
            existing = {m["value"] for m in group["members"]}
            group["members"] += [m for m in value if m["value"] not in existing]
        elif kind == "remove" and path.startswith("members"):
            # path looks like: members[value eq "user-id"]
            target = path.split('"')[1] if '"' in path else None
            group["members"] = [m for m in group["members"] if m["value"] != target]
        elif kind == "replace":
            if path == "members":
                group["members"] = value
            elif isinstance(value, dict) and "displayName" in value:
                group["displayName"] = value["displayName"]
    group["meta"]["lastModified"] = now()
    return jsonify(group)


@app.delete("/scim/v2/Groups/<gid>")
def delete_group(gid):
    groups.pop(gid, None)
    return "", 204


# ---------- Quick view (no auth) ----------

@app.get("/")
def dashboard():
    return jsonify({"users": list(users.values()), "groups": list(groups.values())})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
