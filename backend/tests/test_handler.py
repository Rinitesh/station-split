"""API tests with an in-memory DynamoDB table and a fake Cognito. No AWS account needed."""
import json
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("TABLE_NAME", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")

try:
    import boto3  # noqa: F401
    from botocore.exceptions import ClientError
except ImportError:  # boto3 is present in Lambda and the SAM CLI's Python, maybe not locally
    raise unittest.SkipTest("boto3 not installed; API tests skipped")

STORE = {}


class FakeTable:
    def get_item(self, Key, ConsistentRead=False):
        it = STORE.get(Key["pk"])
        return {"Item": dict(it)} if it else {}

    def put_item(self, Item, ConditionExpression=None, ExpressionAttributeValues=None):
        cur = STORE.get(Item["pk"])
        ok = (cur is None) if "attribute_not_exists" in ConditionExpression else \
            (cur is not None and cur["version"] == ExpressionAttributeValues[":v"])
        if not ok:
            raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem")
        STORE[Item["pk"]] = Item


class FakeCognito:
    def get_user(self, AccessToken):
        email, name = AccessToken.split("|")
        return {"UserAttributes": [{"Name": "sub", "Value": "sub-" + email},
                                   {"Name": "email", "Value": email},
                                   {"Name": "email_verified", "Value": "true"},
                                   {"Name": "given_name", "Value": name}]}


with mock.patch.object(boto3, "resource", lambda *a, **k: types.SimpleNamespace(Table=lambda n: FakeTable())), \
     mock.patch.object(boto3, "client", lambda *a, **k: FakeCognito()):
    import handler  # noqa: E402
import matcher as m  # noqa: E402


def call(method, path, user=None, body=None, qs=None):
    ev = {"requestContext": {"http": {"method": method}}, "rawPath": path,
          "queryStringParameters": qs or {}, "headers": {},
          "body": json.dumps(body) if body is not None else None}
    if user:
        ev["headers"]["authorization"] = "Bearer " + user
    res = handler.lambda_handler(ev, None)
    return res["statusCode"], json.loads(res["body"]) if res["headers"]["content-type"].startswith("application/json") else res["body"]


ALICE = "alice@du.ac.in|Alice"
BOB = "bob@gmail.com|Bob"
CARA = "cara@iitk.ac.in|Cara"
DEV = "dev@tcs.com|Dev"
EVE = "eve@yahoo.com|Eve"


class ApiTest(unittest.TestCase):
    def setUp(self):
        STORE.clear()
        handler._user_cache.clear()

    def test_auth_required(self):
        self.assertEqual(call("GET", "/state", qs={"station": "NDLS"})[0], 401)

    def test_meta_public(self):
        code, body = call("GET", "/meta")
        self.assertEqual(code, 200)
        self.assertNotIn("DEMO", body["stations"])
        self.assertIn("LKO", body["stations"])
        self.assertIn("lucknow:hazratganj", body["cities"]["lucknow"]["zones"])

    def test_badges(self):
        self.assertEqual(handler.badge_for("a@iitd.ac.in"), "student")
        self.assertEqual(handler.badge_for("a@gmail.com"), "email")
        self.assertEqual(handler.badge_for("a@mailinator.com"), "email")
        self.assertEqual(handler.badge_for("a@infosys.com"), "work")

    def test_demo_routes_are_gone(self):
        for path in ["/demo/reset", "/demo/clock", "/demo/delay", "/demo/leave", "/demo/rider"]:
            self.assertEqual(call("POST", path, ALICE, {"station": "NDLS"})[0], 404, path)
        self.assertEqual(call("GET", "/state", ALICE, qs={"station": "DEMO"})[0], 400)

    def test_three_friends_group_instantly_and_see_names(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        eta = v["now"] + 40 * m.MIN
        call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "12302", "eta": eta, "zone": "delhi:noida18"})
        _, v = call("POST", "/join", BOB, {"station": "NDLS", "trainNo": "12302", "eta": eta + 30 * m.MIN,
                                           "zone": "delhi:noida62"})  # same train, different time typed
        self.assertEqual(v["trains"]["12302"]["eta"], eta)  # Bob's join didn't move Alice's train
        self.assertEqual(sorted(x["name"] for x in v["myPool"]["members"]), ["Alice", "Bob"])
        _, v = call("POST", "/join", CARA, {"station": "NDLS", "trainNo": "13052", "eta": eta + 10 * m.MIN,
                                            "zone": "delhi:mayurvihar"})
        self.assertEqual(sorted(x["name"] for x in v["myPool"]["members"]), ["Alice", "Bob", "Cara"])
        _, a = call("GET", "/state", ALICE, qs={"station": "NDLS"})  # Alice's next refresh sees everyone
        self.assertEqual(len(a["myPool"]["members"]), 3)

    def test_waiting_user_sees_why(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "1", "eta": v["now"] + 40 * m.MIN,
                                      "zone": "delhi:cp", "trust": "official"})
        _, v = call("POST", "/join", BOB, {"station": "NDLS", "trainNo": "2", "eta": v["now"] + 40 * m.MIN, "zone": "delhi:cp"})
        self.assertIsNone(v["myPool"])
        self.assertIn("official", v["others"][0]["reason"])

    def join(self, who, station="NDLS", zone="delhi:cp", **extra):
        _, v = call("GET", "/state", who, qs={"station": station})
        return call("POST", "/join", who, {"station": station, "trainNo": "1", "eta": v["now"] + 40 * m.MIN,
                                           "zone": zone, **extra})

    def test_approval_flow_over_api(self):
        self.join(CARA, trust="ask")                    # Cara: college email, asks about personal emails
        _, v = self.join(BOB)                           # Bob: Gmail
        self.assertIsNone(v["myPool"])
        _, c = call("GET", "/state", CARA, qs={"station": "NDLS"})
        req = [o for o in c["others"] if o.get("request")]
        self.assertEqual([o["name"] for o in req], ["Bob"])
        code, c = call("POST", "/approve", CARA, {"station": "NDLS", "riderId": req[0]["riderId"], "accept": True})
        self.assertEqual(code, 200, c)
        self.assertEqual(sorted(x["name"] for x in c["myPool"]["members"]), ["Bob", "Cara"])

    def test_decline_over_api(self):
        self.join(CARA, trust="ask")
        self.join(BOB)
        _, c = call("GET", "/state", CARA, qs={"station": "NDLS"})
        rid = [o for o in c["others"] if o.get("request")][0]["riderId"]
        _, c = call("POST", "/approve", CARA, {"station": "NDLS", "riderId": rid, "accept": False})
        self.assertIsNone(c["myPool"])
        self.assertFalse(any(o.get("request") for o in c["others"]))
        self.assertEqual(call("POST", "/approve", ALICE, {"station": "NDLS", "riderId": rid, "accept": True})[0], 400)  # not joined

    def test_group_chat(self):
        self.join(ALICE)
        self.join(BOB)
        code, v = call("POST", "/chat", ALICE, {"station": "NDLS", "text": "  At the main exit,\n red jacket  "})
        self.assertEqual(code, 200, v)
        self.assertEqual([(x["name"], x["text"]) for x in v["chat"]], [("Alice", "At the main exit, red jacket")])
        _, b = call("GET", "/state", BOB, qs={"station": "NDLS"})
        self.assertEqual(b["chat"][0]["text"], "At the main exit, red jacket")    # the other member sees it
        call("POST", "/chat", BOB, {"station": "NDLS", "text": "<b>On my way</b>"})
        _, a = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        self.assertEqual([x["name"] for x in a["chat"]], ["Alice", "Bob"])
        self.assertEqual(a["chat"][1]["text"], "<b>On my way</b>")             # stored as text; the UI escapes it

    def test_chat_rules(self):
        self.join(ALICE)
        self.assertEqual(call("POST", "/chat", ALICE, {"station": "NDLS", "text": "hi"})[0], 400)  # no group yet
        self.join(BOB)
        self.assertEqual(call("POST", "/chat", ALICE, {"station": "NDLS", "text": "   "})[0], 400)
        self.assertEqual(call("POST", "/chat", ALICE, {"station": "NDLS", "text": "x" * 301})[0], 400)
        self.assertEqual(call("POST", "/chat", ALICE, {"station": "NDLS", "text": "one"})[0], 200)
        self.assertEqual(call("POST", "/chat", ALICE, {"station": "NDLS", "text": "two"})[0], 429)  # too fast
        _, d = self.join(DEV)   # Dev's trip fits, but he's not in Alice's group until matched
        _, outsider = call("GET", "/state", EVE, qs={"station": "NDLS"})
        self.assertEqual(outsider["chat"], [])                                # not joined: sees nothing
        self.assertEqual(call("POST", "/chat", EVE, {"station": "NDLS", "text": "hey"})[0], 400)

    def test_chat_keeps_last_60_messages(self):
        self.join(ALICE)
        self.join(BOB)
        pool = call("GET", "/state", ALICE, qs={"station": "NDLS"})[1]["myPool"]["id"]
        for i in range(65):
            with mock.patch.object(handler, "real_ms", return_value=10_000_000 + i * 2000):
                self.assertEqual(call("POST", "/chat", ALICE, {"station": "NDLS", "text": f"m{i}"})[0], 200)
        msgs = handler.load_chat(pool)[0]
        self.assertEqual((len(msgs), msgs[0]["text"], msgs[-1]["text"]), (60, "m5", "m64"))
        self.assertIn("expiresAt", STORE["CHAT#" + pool])                      # DynamoDB deletes old chats

    def test_chat_hidden_after_leaving_group(self):
        self.join(ALICE)
        self.join(BOB)
        call("POST", "/chat", ALICE, {"station": "NDLS", "text": "hello"})
        call("POST", "/leave", BOB, {"station": "NDLS"})
        _, b = call("GET", "/state", BOB, qs={"station": "NDLS"})
        self.assertEqual(b["chat"], [])

    def test_zone_from_another_city_rejected(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        code, body = call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "1", "eta": v["now"] + 40 * m.MIN,
                                                   "zone": "patna:boringroad"})
        self.assertEqual((code, body["error"]), (400, "Choose an area in Delhi NCR."))

    def test_other_city_station_works(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "PNBE"})
        call("POST", "/join", ALICE, {"station": "PNBE", "trainNo": "1", "eta": v["now"] + 40 * m.MIN, "zone": "patna:boringroad"})
        _, v = call("POST", "/join", BOB, {"station": "PNBE", "trainNo": "2", "eta": v["now"] + 50 * m.MIN, "zone": "patna:gandhimaidan"})
        self.assertIsNotNone(v["myPool"])

    def test_old_format_data_is_discarded_not_crashing(self):
        STORE["NDLS"] = {"pk": "NDLS", "version": 7, "doc": json.dumps({
            "station": "NDLS", "riders": {"r1": {"id": "r1", "zone": "noida18", "trainNo": "1"}},
            "trains": {"1": {"eta": 1}}, "pools": {}, "events": [], "seq": 0})}
        code, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        self.assertEqual((code, v["waitingCount"]), (200, 0))
        _, v = call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "1", "eta": v["now"] + 40 * m.MIN, "zone": "delhi:cp"})
        self.assertEqual(v["me"]["status"], "waiting")

    def test_lone_user_waits(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        _, v = call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "1", "eta": v["now"] + 60 * m.MIN, "zone": "delhi:cp"})
        self.assertIsNone(v["myPool"])
        self.assertEqual(v["waitingCount"], 1)

    def test_real_station_flow_and_lock_on_read(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        eta = v["now"] + 16 * m.MIN
        call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "12302", "eta": eta, "zone": "delhi:noida18"})
        code, v = call("POST", "/join", BOB, {"station": "NDLS", "trainNo": "12424", "eta": eta, "zone": "delhi:noida18"})
        self.assertEqual(v["myPool"]["status"], "open")
        self.assertEqual(sorted(x["name"] for x in v["myPool"]["members"]), ["Alice", "Bob"])  # names right away
        self.assertNotIn("riders", v)  # shared stations never show the full board
        # two minutes later, nobody clicks anything: a plain read must fix the group
        with mock.patch.object(handler, "real_ms", return_value=eta - 14 * m.MIN + 1), \
             mock.patch("time.time", return_value=(eta - 14 * m.MIN + 1) / 1000):
            _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        self.assertEqual(v["myPool"]["status"], "locked")
        self.assertEqual(sorted(x["name"] for x in v["myPool"]["members"]), ["Alice", "Bob"])

    def test_cannot_block_outside_group(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "1", "eta": v["now"] + 60 * m.MIN, "zone": "delhi:cp"})
        self.assertEqual(call("POST", "/block", ALICE, {"station": "NDLS", "riderId": "nope"})[0], 400)
        self.assertEqual(call("POST", "/simleave", ALICE, {"station": "NDLS", "riderId": "x"})[0], 404)
        self.assertEqual(call("POST", "/reset", ALICE, {"station": "NDLS"})[0], 404)

    def test_validation_errors_are_400(self):
        _, v = call("GET", "/state", ALICE, qs={"station": "NDLS"})
        code, body = call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "1", "eta": "soon", "zone": "delhi:cp"})
        self.assertEqual(code, 400)
        code, body = call("POST", "/join", ALICE, {"station": "NDLS", "trainNo": "1", "eta": v["now"] - 99 * m.MIN, "zone": "delhi:cp"})
        self.assertEqual((code, body["error"]), (400, "That arrival time has already passed."))
        self.assertEqual(call("POST", "/join", ALICE, {"station": "XYZ"})[0], 400)

    def test_static_files_and_headers(self):
        STATIC_DIR = handler.STATIC_DIR
        os.makedirs(STATIC_DIR, exist_ok=True)
        created = not os.path.exists(os.path.join(STATIC_DIR, "index.html"))
        if created:
            open(os.path.join(STATIC_DIR, "index.html"), "w").write("<!DOCTYPE html>")
        try:
            res = handler.lambda_handler({"requestContext": {"http": {"method": "GET"}}, "rawPath": "/"}, None)
            self.assertEqual(res["statusCode"], 200)
            self.assertIn("content-security-policy", res["headers"])
            head = handler.lambda_handler({"requestContext": {"http": {"method": "HEAD"}}, "rawPath": "/"}, None)
            self.assertEqual((head["statusCode"], head["body"]), (200, ""))
            cfg = handler.lambda_handler({"requestContext": {"http": {"method": "GET"}}, "rawPath": "/config.js"}, None)
            self.assertIn("clientId", cfg["body"])
        finally:
            if created:
                os.remove(os.path.join(STATIC_DIR, "index.html"))


if __name__ == "__main__":
    unittest.main()
