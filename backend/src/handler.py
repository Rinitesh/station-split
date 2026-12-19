"""
Station Split: one Lambda behind a Lambda Function URL serves the website and the API
(no API Gateway or CloudFront, so it stays inside the always-free tier).

Routes
  GET  /, /app.js, /styles.css  the website (copied from frontend/ at deploy time)
  GET  /config.js               Cognito app client id for the browser
  GET  /meta                    cities, stations, drop zones and rules (public)
  GET  /state?station=X         what the signed-in user may see (also runs time-based updates)
  POST /join    {station, trainNo, eta, zone, bags, isWoman, womenOnly, trust}
  POST /leave   {station}
  POST /delay   {station, eta}                 new arrival time for the caller's own train
  POST /block   {station, riderId}             someone in my group
  POST /approve {station, riderId, accept}     someone with a personal email who asked to ride with me
  POST /chat    {station, text}                message to my group

Storage: one DynamoDB item per station, plus one item per group chat ("CHAT#<group id>"). Every write is conditional on the version that
was read (optimistic locking): if two people act at the same moment, one write fails,
re-reads and retries, so nobody can end up in two groups and no group is over-filled.
"""

import json
import os
import random
import time
import uuid

import boto3
from botocore.exceptions import ClientError

import matcher as m

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
COGNITO = boto3.client("cognito-idp")

PUBLIC_EMAIL = {"gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "outlook.com",
                "outlook.in", "hotmail.com", "live.com", "msn.com", "icloud.com", "me.com", "mac.com",
                "aol.com", "proton.me", "protonmail.com", "pm.me", "rediffmail.com", "ymail.com",
                "zoho.com", "zohomail.in", "gmx.com", "mail.com", "yandex.com", "tutanota.com"}
DISPOSABLE_EMAIL = {"mailinator.com", "yopmail.com", "guerrillamail.com", "guerrillamail.info",
                    "sharklasers.com", "10minutemail.com", "temp-mail.org", "tempmail.com",
                    "tempmail.dev", "throwawaymail.com", "trashmail.com", "getnada.com", "maildrop.cc",
                    "dispostable.com", "mohmal.com", "emailondeck.com", "fakeinbox.com", "mintemail.com",
                    "spamgourmet.com", "mailnesia.com", "tempail.com", "burnermail.io", "inboxkitten.com"}
ACADEMIC_SUFFIXES = (".ac.in", ".edu", ".edu.in", ".ac.uk", ".edu.au")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "application/javascript; charset=utf-8"),
          "/styles.css": ("styles.css", "text/css; charset=utf-8")}
SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "x-frame-options": "DENY",
    "content-security-policy": ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                "connect-src 'self' https://cognito-idp.ap-south-1.amazonaws.com; "
                                "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
}

_user_cache = {}  # access token -> (expiry, user)

CHAT_MAX_MESSAGES = 60        # oldest messages are dropped beyond this
CHAT_MAX_CHARS = 300
CHAT_TTL_S = 2 * 24 * 3600    # DynamoDB deletes a chat two days after its last message


class HttpError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status, self.msg = status, msg


def static_response(path):
    if path == "/config.js":
        cfg = {"apiUrl": "", "region": os.environ.get("AWS_REGION", "ap-south-1"),
               "clientId": os.environ.get("USER_POOL_CLIENT_ID", "")}
        body, ctype = "window.SS_CONFIG = " + json.dumps(cfg) + ";", "application/javascript; charset=utf-8"
    else:
        name, ctype = STATIC[path]
        with open(os.path.join(STATIC_DIR, name), encoding="utf-8") as f:
            body = f.read()
    return {"statusCode": 200, "body": body,
            "headers": {"content-type": ctype, "cache-control": "public, max-age=60", **SECURITY_HEADERS}}


# ---------------------------------------------------------------- auth

def badge_for(email):
    """student: academic domain. work: a company domain (not 'verified'). email: everything else."""
    domain = email.rsplit("@", 1)[-1].lower()
    if domain in DISPOSABLE_EMAIL:
        return "email"
    if domain.endswith(ACADEMIC_SUFFIXES):
        return "student"
    if domain in PUBLIC_EMAIL:
        return "email"
    return "work"


def current_user(event):
    auth = (event.get("headers") or {}).get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HttpError(401, "Please sign in.")
    token = auth[7:].strip()
    hit = _user_cache.get(token)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        res = COGNITO.get_user(AccessToken=token)  # Cognito validates the token
    except ClientError:
        raise HttpError(401, "Your session expired. Please sign in again.")
    attrs = {a["Name"]: a["Value"] for a in res["UserAttributes"]}
    if attrs.get("email_verified") != "true":
        raise HttpError(403, "Please verify your email first.")
    email = attrs.get("email", "")
    user = {"id": attrs["sub"], "email": email,
            "name": (attrs.get("given_name") or email.split("@")[0]).strip()[:24] or "Traveller",
            "badge": badge_for(email)}
    if len(_user_cache) > 2000:
        _user_cache.clear()
    _user_cache[token] = (time.time() + 300, user)
    return user


# ---------------------------------------------------------------- storage

def real_ms():
    return int(time.time() * 1000)


def load(station):
    item = TABLE.get_item(Key={"pk": station}, ConsistentRead=True).get("Item")
    if not item:
        return m.new_state(station), 0
    state = json.loads(item["doc"])
    if state.get("schema") != m.SCHEMA:  # data from an older version of the app: start fresh
        state = m.new_state(station)
    return state, int(item["version"])


def save(station, state, version):
    args = {"Item": {"pk": station, "version": version + 1,
                     "doc": json.dumps(state, separators=(",", ":"))}}
    if version == 0:
        args["ConditionExpression"] = "attribute_not_exists(pk)"
    else:
        args["ConditionExpression"] = "version = :v"
        args["ExpressionAttributeValues"] = {":v": version}
    TABLE.put_item(**args)


def mutate(station, fn):
    """Read -> change -> conditional write, retried on conflict."""
    for attempt in range(6):
        state, version = load(station)
        fn(state, real_ms())
        try:
            save(station, state, version)
            return state
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            time.sleep(0.05 * (attempt + 1) + random.random() * 0.05)
    raise HttpError(409, "Lots of activity right now. Please try again.")


def read_fresh(station):
    """Load a station and apply time-based updates (fix groups, expire old entries)."""
    state, version = load(station)
    before = json.dumps(state, sort_keys=True)
    m.recompute(state, real_ms())
    if json.dumps(state, sort_keys=True) != before:
        try:
            save(station, state, version)
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            state, _ = load(station)  # someone else just saved; theirs is newer
    return state


# ---------------------------------------------------------------- group chat

def load_chat(pool_id):
    item = TABLE.get_item(Key={"pk": "CHAT#" + pool_id}, ConsistentRead=True).get("Item")
    return (json.loads(item["doc"]), int(item["version"])) if item else ([], 0)


def clean_message(text):
    text = " ".join(str(text or "").split())  # collapse whitespace and newlines
    text = "".join(ch for ch in text if ch.isprintable())
    if not text:
        raise HttpError(400, "Type a message first.")
    if len(text) > CHAT_MAX_CHARS:
        raise HttpError(400, f"Messages can be up to {CHAT_MAX_CHARS} characters.")
    return text


def post_chat(pool_id, rider, text):
    msg_text = clean_message(text)
    for attempt in range(6):
        msgs, version = load_chat(pool_id)
        now = real_ms()
        mine = [x for x in msgs if x["rid"] == rider["id"]]
        if mine and now - mine[-1]["t"] < 1000:
            raise HttpError(429, "You're sending messages too quickly.")
        msgs.append({"id": uuid.uuid4().hex[:10], "rid": rider["id"], "name": rider["name"],
                     "text": msg_text, "t": now})
        msgs = msgs[-CHAT_MAX_MESSAGES:]
        args = {"Item": {"pk": "CHAT#" + pool_id, "version": version + 1,
                         "doc": json.dumps(msgs, separators=(",", ":")),
                         "expiresAt": int(time.time()) + CHAT_TTL_S}}
        if version == 0:
            args["ConditionExpression"] = "attribute_not_exists(pk)"
        else:
            args["ConditionExpression"] = "version = :v"
            args["ExpressionAttributeValues"] = {":v": version}
        try:
            TABLE.put_item(**args)
            return
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            time.sleep(0.05 * (attempt + 1) + random.random() * 0.05)
    raise HttpError(409, "Lots of activity right now. Please try again.")


# ---------------------------------------------------------------- routes

def body_of(event):
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        import base64
        raw = base64.b64decode(raw).decode()
    if len(raw) > 4096:
        raise HttpError(413, "Request too large.")
    try:
        data = json.loads(raw)
    except ValueError:
        raise HttpError(400, "Bad request.")
    if not isinstance(data, dict):
        raise HttpError(400, "Bad request.")
    return data


def station_of(value):
    station = str(value or "").upper()
    if station not in m.STATIONS:
        raise HttpError(400, "Unknown station.")
    return station


def as_int(value, what):
    if isinstance(value, bool):
        raise HttpError(400, f"Enter a valid {what}.")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise HttpError(400, f"Enter a valid {what}.")


def my_rider(state, user_id):
    return next((r for r in state["riders"].values() if r["userId"] == user_id), None)


def view(state, user):
    v = m.view_for(state, user["id"], real_ms())
    v["user"] = {"name": user["name"], "badge": user["badge"]}
    v["chat"] = load_chat(v["myPool"]["id"])[0] if v["myPool"] else []
    return v


def route(event):
    method = event["requestContext"]["http"]["method"]
    path = event.get("rawPath", "/").rstrip("/") or "/"
    qs = event.get("queryStringParameters") or {}

    if method == "GET" and path == "/meta":
        return {"cities": m.CITIES, "stations": m.STATIONS, "zones": m.ZONES,
                "rules": {"etaWindowMin": m.ETA_WINDOW_MS // m.MIN, "maxZoneKm": m.MAX_ZONE_KM,
                          "maxRiders": m.MAX_RIDERS, "maxBags": m.MAX_BAGS,
                          "lockBeforeMin": m.LOCK_BEFORE_MS // m.MIN,
                          "expireAfterMin": m.WAITING_EXPIRES_AFTER_MS // m.MIN}}

    user = current_user(event)

    if method == "GET" and path == "/state":
        return view(read_fresh(station_of(qs.get("station"))), user)

    action = path.lstrip("/")
    if method != "POST" or action not in ("join", "leave", "delay", "block", "approve", "chat"):
        raise HttpError(404, "Not found.")
    data = body_of(event)
    station = station_of(data.get("station"))

    if action == "chat":
        state = read_fresh(station)
        r = my_rider(state, user["id"])
        if not r or not r["poolId"]:
            raise HttpError(400, "Chat opens once you're in a group.")
        post_chat(r["poolId"], r, data.get("text"))
        return view(state, user)

    def fn(state, now):
        if action == "join":
            m.add_rider(state, now, user_id=user["id"], name=user["name"], badge=user["badge"],
                        train_no=data.get("trainNo", ""), eta=as_int(data.get("eta"), "arrival time"),
                        zone=data.get("zone"), bags=data.get("bags", 1), is_woman=data.get("isWoman"),
                        women_only=data.get("womenOnly"), trust=data.get("trust", "any"))
        elif action == "leave":
            r = my_rider(state, user["id"])
            if r:
                m.leave(state, now, r["id"])
        elif action == "delay":
            r = my_rider(state, user["id"])
            if not r:
                raise HttpError(400, "Join first, then update your train's time.")
            m.report_delay(state, now, r["trainNo"], as_int(data.get("eta"), "arrival time"), r["name"])
        elif action == "block":
            r = my_rider(state, user["id"])
            other = state["riders"].get(str(data.get("riderId")))
            if not r or not other or not r["poolId"] or other["poolId"] != r["poolId"] or other is r:
                raise HttpError(400, "You can only block someone in your own group.")
            m.block(state, now, r["id"], other["id"])
        elif action == "approve":
            r = my_rider(state, user["id"])
            if not r:
                raise HttpError(400, "Join first.")
            m.approve(state, now, r["id"], str(data.get("riderId")), data.get("accept") is True)

    try:
        state = mutate(station, fn)
    except m.RuleError as e:
        raise HttpError(400, str(e))
    return view(state, user)


def lambda_handler(event, _context):
    method = event["requestContext"]["http"]["method"]
    path = event.get("rawPath", "/")
    if method in ("GET", "HEAD") and (path in STATIC or path == "/config.js"):
        res = static_response(path)
        if method == "HEAD":
            res["body"] = ""
        return res
    try:
        status, payload = 200, route(event)
    except HttpError as e:
        status, payload = e.status, {"error": e.msg}
    except m.RuleError as e:
        status, payload = 400, {"error": str(e)}
    except Exception as e:  # noqa: BLE001
        print("ERROR", repr(e))
        status, payload = 500, {"error": "Something went wrong. Please try again."}
    return {"statusCode": status,
            "headers": {"content-type": "application/json", "cache-control": "no-store", **SECURITY_HEADERS},
            "body": json.dumps(payload)}
