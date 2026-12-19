"""Run: python3 -m unittest discover -s backend/tests"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import matcher as m  # noqa: E402

MIN = m.MIN
T0 = 1_800_000_000_000  # "01:30" in the story


def add(state, name, train, mins, zone, bags=1, woman=False, women_only=False,
        trust="any", badge="student", now=T0):
    if ":" not in zone:
        zone = m.STATIONS[state["station"]]["city"] + ":" + zone
    _, rid = m.add_rider(state, now, user_id="u-" + name, name=name, badge=badge, train_no=train,
                         eta=T0 + mins * MIN, zone=zone, bags=bags, is_woman=woman,
                         women_only=women_only, trust=trust)
    return rid


def groups(state):
    return sorted(sorted(state["riders"][x]["name"] for x in p["members"])
                  for p in state["pools"].values())


def waiting(state):
    return sorted(r["name"] for r in state["riders"].values() if r["status"] == "waiting")


def story():
    s = m.new_state("NDLS")
    ids = {}
    ids["Riya"] = add(s, "Riya", "T-101", 30, "noida18", woman=True)
    ids["Aman"] = add(s, "Aman", "T-202", 40, "mayurvihar")
    ids["Neha"] = add(s, "Neha", "T-303", 50, "noida18", woman=True)
    ids["Karan"] = add(s, "Karan", "T-101", 30, "cybercity", bags=2, badge="work")
    ids["Sara"] = add(s, "Sara", "T-202", 40, "cybercity", bags=3, woman=True)
    ids["Dev"] = add(s, "Dev", "T-404", 55, "gurgaon29", bags=2)
    ids["Arjun"] = add(s, "Arjun", "T-505", 105, "noida18")
    return s, ids


def assert_consistent(tc, s):
    seen = [x for p in s["pools"].values() for x in p["members"]]
    tc.assertEqual(len(seen), len(set(seen)), "someone is in two groups")
    for p in s["pools"].values():
        tc.assertGreaterEqual(len(p["members"]), 2)
        tc.assertTrue(m.fits(s, [s["riders"][x] for x in p["members"]]))
        for x in p["members"]:
            tc.assertEqual(s["riders"][x]["poolId"], p["id"])
    for r in s["riders"].values():
        if r["status"] == "waiting":
            tc.assertIsNone(r["poolId"])
        tc.assertIn(r["trainNo"], s["trains"])


class StoryTest(unittest.TestCase):
    def test_initial_groups(self):
        s, _ = story()
        self.assertEqual(groups(s), [["Aman", "Neha", "Riya"], ["Karan", "Sara"]])
        self.assertEqual(waiting(s), ["Arjun", "Dev"])  # Dev: too much luggage, Arjun: much later
        assert_consistent(self, s)

    def test_slip_moves_only_the_late_rider(self):
        s, _ = story()
        m.report_delay(s, T0, "T-303", T0 + 95 * MIN, "test")
        self.assertEqual(groups(s), [["Aman", "Riya"], ["Arjun", "Neha"], ["Karan", "Sara"]])
        assert_consistent(self, s)

    def test_dropout_heals(self):
        s, ids = story()
        m.leave(s, T0, ids["Sara"])
        self.assertEqual(groups(s), [["Aman", "Neha", "Riya"], ["Dev", "Karan"]])
        self.assertNotIn(ids["Sara"], s["riders"])  # people who leave are removed, not kept forever
        assert_consistent(self, s)

    def test_lock_after_clock(self):
        s, _ = story()
        m.recompute(s, T0 + 15 * MIN)  # 01:45, Riya/Karan arrive 02:00
        self.assertTrue(all(p["status"] == "locked" for p in s["pools"].values()))

    def test_locked_group_takes_no_new_riders(self):
        s, _ = story()
        m.recompute(s, T0 + 15 * MIN)
        rid = add(s, "Late", "T-101", 30, "noida18", now=T0 + 15 * MIN)
        self.assertEqual(s["riders"][rid]["status"], "waiting")


class RulesTest(unittest.TestCase):
    def test_women_only(self):
        s = m.new_state("NDLS")
        add(s, "Priya", "T1", 30, "cp", woman=True, women_only=True)
        add(s, "Rahul", "T1", 30, "cp")
        self.assertEqual(groups(s), [])
        add(s, "Anjali", "T2", 35, "karolbagh", woman=True)
        self.assertEqual(groups(s), [["Anjali", "Priya"]])

    def test_women_only_requires_woman(self):
        s = m.new_state("NDLS")
        rid = add(s, "Z", "T", 30, "cp", women_only=True)
        self.assertFalse(s["riders"][rid]["womenOnly"])

    def test_official_only_excludes_personal_email(self):
        s = m.new_state("NDLS")
        add(s, "A", "T1", 30, "cp", trust="official")
        add(s, "C", "T1", 30, "cp", badge="email")
        self.assertEqual(groups(s), [])
        add(s, "B", "T1", 30, "cp", badge="work")  # work email counts as official
        self.assertEqual(groups(s), [["A", "B"]])

    def test_bad_trust_rejected(self):
        with self.assertRaises(m.RuleError):
            add(m.new_state("NDLS"), "A", "T1", 30, "cp", trust="everyone")


class ApprovalTest(unittest.TestCase):
    def setUp(self):
        self.s = m.new_state("NDLS")
        self.a = add(self.s, "A", "T1", 30, "cp", trust="ask")
        self.p = add(self.s, "P", "T1", 30, "cp", badge="email")

    def test_personal_email_waits_for_approval(self):
        self.assertEqual(groups(self.s), [])
        v = m.view_for(self.s, "u-A", T0)
        req = v["others"][0]
        self.assertTrue(req["request"])
        self.assertEqual((req["riderId"], req["name"], req["badge"]), (self.p, "P", "email"))
        self.assertIn("their approval", m.view_for(self.s, "u-P", T0)["others"][0]["reason"])

    def test_accept_forms_group(self):
        m.approve(self.s, T0, self.a, self.p, True)
        self.assertEqual(groups(self.s), [["A", "P"]])
        assert_consistent(self, self.s)

    def test_decline_blocks_for_good(self):
        m.approve(self.s, T0, self.a, self.p, False)
        self.assertEqual(groups(self.s), [])
        self.assertFalse(any(o.get("request") for o in m.view_for(self.s, "u-A", T0)["others"]))
        self.assertIn("declined", m.view_for(self.s, "u-P", T0)["others"][0]["reason"])

    def test_official_emails_join_without_asking(self):
        add(self.s, "W", "T1", 30, "cp", badge="work")
        self.assertEqual(groups(self.s), [["A", "W"]])

    def test_request_only_when_trip_fits(self):
        add(self.s, "Far", "T2", 30, "dwarka", badge="email")
        reqs = [o for o in m.view_for(self.s, "u-A", T0)["others"] if o.get("request")]
        self.assertEqual([o["name"] for o in reqs], ["P"])

    def test_approved_person_joins_existing_group(self):
        add(self.s, "W", "T1", 30, "cp", badge="work")      # A + W form a group
        m.approve(self.s, T0, self.a, self.p, True)
        self.assertEqual(groups(self.s), [["A", "P", "W"]])

    def test_cannot_approve_missing_or_self(self):
        with self.assertRaises(m.RuleError):
            m.approve(self.s, T0, self.a, "nope", True)
        with self.assertRaises(m.RuleError):
            m.approve(self.s, T0, self.a, self.a, True)

    def test_block(self):
        s = m.new_state("NDLS")
        a = add(s, "A", "T1", 30, "cp")
        b = add(s, "B", "T1", 30, "cp")
        self.assertEqual(groups(s), [["A", "B"]])
        m.block(s, T0, a, b)
        self.assertEqual(groups(s), [])

    def test_far_zones_never_pool(self):
        s = m.new_state("NDLS")
        add(s, "A", "T1", 30, "dwarka")
        add(s, "B", "T1", 30, "ghaziabad")
        self.assertEqual(groups(s), [])

    def test_join_twice_rejected(self):
        s = m.new_state("NDLS")
        add(s, "A", "T1", 30, "cp")
        with self.assertRaises(m.RuleError):
            add(s, "A", "T1", 30, "cp")


class ValidationTest(unittest.TestCase):
    def test_eta_in_past_rejected(self):
        with self.assertRaises(m.RuleError):
            add(m.new_state("NDLS"), "A", "T1", -60, "cp")

    def test_eta_far_future_rejected(self):
        with self.assertRaises(m.RuleError):
            add(m.new_state("NDLS"), "A", "T1", 13 * 60, "cp")

    def test_bad_zone_and_bags(self):
        with self.assertRaises(m.RuleError):
            add(m.new_state("NDLS"), "A", "T1", 30, "mars")
        with self.assertRaises(m.RuleError):
            add(m.new_state("NDLS"), "A", "T1", 30, "cp", bags=9)

    def test_train_number_cleaned(self):
        s = m.new_state("NDLS")
        rid = add(s, "A", " 12302<script> ", 30, "cp")
        self.assertEqual(s["riders"][rid]["trainNo"], "12302SCRIPT")

    def test_station_capacity(self):
        s = m.new_state("NDLS")
        for i in range(m.MAX_ACTIVE_RIDERS):
            add(s, f"P{i}", f"T{i % 20}", 30 + i % 50, "dwarka" if i % 2 else "ghaziabad")
        with self.assertRaises(m.RuleError):
            add(s, "OneMore", "T1", 30, "cp")
        self.assertLess(len(json.dumps(s)), 200_000)  # far below DynamoDB's 400 KB item limit


class TrainUpdateTest(unittest.TestCase):
    def test_join_never_moves_a_known_train(self):
        s = m.new_state("NDLS")
        add(s, "A", "T1", 30, "cp")
        add(s, "B", "T1", 30, "karolbagh")
        self.assertEqual(groups(s), [["A", "B"]])
        add(s, "C", "T1", 75, "cp")  # C types a different time for the same train
        self.assertEqual(s["trains"]["T1"]["eta"], T0 + 30 * MIN)
        self.assertEqual(groups(s), [["A", "B", "C"]])  # the existing group is not broken

    def test_explicit_update_is_logged_and_regroups(self):
        s = m.new_state("NDLS")
        add(s, "A", "T1", 30, "cp")
        add(s, "B", "T2", 35, "cp")
        m.report_delay(s, T0, "T2", T0 + 120 * MIN, "B")
        self.assertEqual(groups(s), [])
        self.assertEqual(s["trains"]["T2"]["updates"], 1)
        self.assertTrue(any(e["kind"] == "delay" and "reported by B" in e["text"] for e in s["events"]))

    def test_small_update_ignored(self):
        s = m.new_state("NDLS")
        add(s, "A", "T1", 30, "cp")
        m.report_delay(s, T0, "T1", T0 + 33 * MIN, "A")
        self.assertEqual(s["trains"]["T1"]["updates"], 0)


class CityTest(unittest.TestCase):
    def test_many_cities_and_stations(self):
        self.assertGreaterEqual(len(m.CITIES), 27)
        self.assertGreaterEqual(len(m.STATIONS), 50)
        for c in m.CITIES.values():
            self.assertTrue(c["name"] and c["state"])
        for code, st in m.STATIONS.items():
            self.assertIn(code, m.CITIES[st["city"]]["stations"])
            self.assertGreaterEqual(len(m.CITIES[st["city"]]["zones"]), 5)

    def test_station_names_are_properly_formatted(self):
        import re
        for code, st in m.STATIONS.items():
            self.assertRegex(code, r"^[A-Z]{2,5}$")
            self.assertEqual(st["name"], f"{st['short']} ({code})")
            self.assertRegex(st["short"], r"^[A-Z][A-Za-z .()/-]+$")
            self.assertEqual(st["short"], st["short"].strip())
            self.assertFalse(re.search(r"\s{2,}", st["short"]))

    def test_every_area_has_a_neighbour_within_reach(self):
        for z, info in m.ZONES.items():
            self.assertTrue(any(o != z and m.ZONES[o]["city"] == info["city"] and m.zone_km(z, o) <= m.MAX_ZONE_KM
                                for o in m.ZONES), z)

    def test_zone_must_be_in_the_stations_city(self):
        with self.assertRaises(m.RuleError):
            add(m.new_state("NDLS"), "A", "T1", 30, "lucknow:hazratganj")

    def test_matching_in_another_city(self):
        s = m.new_state("LKO")
        add(s, "A", "T1", 30, "hazratganj")
        add(s, "B", "T2", 45, "gomtinagar")
        self.assertEqual(groups(s), [["A", "B"]])

    def test_every_zone_reachable_from_its_station(self):
        for code, st in m.STATIONS.items():
            for z in m.CITIES[st["city"]]["zones"]:
                self.assertLess(m.zone_km(z, z), 0.01)
                self.assertTrue(m.solo_fare(code, z) > 0)

    def test_noida_sectors_match(self):  # the pair friends tested with
        s = m.new_state("NDLS")
        add(s, "A", "T1", 30, "noida18")
        add(s, "B", "T2", 30, "noida62")
        self.assertEqual(groups(s), [["A", "B"]])


class HousekeepingTest(unittest.TestCase):
    def test_finished_groups_leave_and_trains_are_dropped(self):
        s, _ = story()
        m.recompute(s, T0 + 3 * 60 * MIN)  # 04:30, everyone arrived long ago
        self.assertEqual(s["riders"], {})
        self.assertEqual(s["pools"], {})
        self.assertEqual(s["trains"], {})

    def test_lonely_rider_expires(self):
        s = m.new_state("NDLS")
        add(s, "Solo", "T1", 30, "cp")
        m.recompute(s, T0 + 30 * MIN + m.WAITING_EXPIRES_AFTER_MS)
        self.assertEqual(s["riders"], {})

    def test_yesterdays_rider_not_matched_tonight(self):
        s = m.new_state("NDLS")
        add(s, "Old", "T1", 30, "cp")
        tonight = T0 + 24 * 60 * MIN
        m.add_rider(s, tonight, user_id="u-New", name="New", badge="student", train_no="T9",
                    eta=tonight + 30 * MIN, zone="delhi:cp", bags=1, is_woman=False, women_only=False)
        self.assertEqual([r["name"] for r in s["riders"].values()], ["New"])

    def test_many_join_leave_cycles_do_not_grow_state(self):
        s = m.new_state("NDLS")
        for i in range(1000):
            rid = add(s, f"P{i}", f"T{i % 50}", 30 + i % 40, "cp")
            m.leave(s, T0, rid)
        self.assertLess(len(json.dumps(s)), 20_000)


class ViewTest(unittest.TestCase):
    def test_group_members_see_names_immediately(self):
        s, _ = story()
        v = m.view_for(s, "u-Riya", T0)
        self.assertEqual(sorted(x["name"] for x in v["myPool"]["members"]), ["Aman", "Neha", "Riya"])
        self.assertNotIn("riders", v)  # no full board of everyone at the station

    def test_explains_why_others_are_not_grouped(self):
        s, _ = story()
        v = m.view_for(s, "u-Dev", T0)
        reasons = " | ".join(o["reason"] for o in v["others"])
        self.assertIn("km away", reasons)          # Riya/Neha: Noida is far from Gurugram
        self.assertIn("min apart", reasons)        # Arjun: arrives much later
        self.assertIn("no room", reasons)          # Karan/Sara: their cab is full of bags
        self.assertTrue(all("name" not in o for o in v["others"]))  # names are not shared outside a group
        s2 = m.new_state("NDLS")
        add(s2, "A", "T1", 30, "cp", trust="official")
        add(s2, "B", "T1", 30, "cp", badge="email")
        self.assertIn("official", m.view_for(s2, "u-B", T0)["others"][0]["reason"])

    def test_random_churn_stays_consistent(self):
        import random
        rnd = random.Random(7)
        s = m.new_state("NDLS")
        zones = m.CITIES["delhi"]["zones"]
        now = T0
        for i in range(400):
            op = rnd.random()
            if op < 0.5 or not s["riders"]:
                try:
                    add(s, f"P{i}", f"T{rnd.randint(1, 8)}", rnd.randint(10, 120), rnd.choice(zones),
                        bags=rnd.randint(0, 3), woman=rnd.random() < .4, women_only=rnd.random() < .2,
                        trust=rnd.choice(["any", "any", "ask", "official"]), badge=rnd.choice(["student", "work", "email"]), now=now)
                except m.RuleError:
                    pass
            elif op < 0.62:
                m.leave(s, now, rnd.choice(list(s["riders"])))
            elif op < 0.7 and len(s["riders"]) >= 2:
                a, b = rnd.sample(list(s["riders"]), 2)
                m.approve(s, now, a, b, rnd.random() < .8)
            elif op < 0.85 and s["trains"]:
                t = rnd.choice(list(s["trains"]))
                try:
                    m.report_delay(s, now, t, s["trains"][t]["eta"] + rnd.randint(-10, 60) * MIN, "x")
                except m.RuleError:
                    pass
            else:
                now += rnd.randint(1, 10) * MIN
                m.recompute(s, now)
            assert_consistent(self, s)


if __name__ == "__main__":
    unittest.main()
