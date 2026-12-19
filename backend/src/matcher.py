"""
Station Split matching engine.

Pure Python with no AWS code, so it can be unit-tested locally.

A "station state" is one JSON document per station:
    riders: id -> rider            (only people who are still waiting or grouped)
    trains: trainNo -> {"eta", "updatedAt", "updates"}
    pools:  id -> {"members": [...], "status": "open" | "locked", ...}
    events: recent human-readable log lines

`recompute(state, now)` runs after every change AND whenever a station is read, so
time-based steps (fixing a group 15 min before arrival, expiring old entries) happen
even if nobody clicks anything. Order:
    1. repair groups (drop people who left or no longer fit)
    2. expire riders whose train arrived long ago, close finished groups, drop unused trains
    3. match waiting riders
    4. fix groups that are 15 min from their first arrival
Existing groups are kept whenever they are still valid, so people's groups don't reshuffle.

Group members see each other's first names as soon as the group forms. `explain()` tells a
waiting person, in plain words, why each other person at the station isn't in their group.

Trust setting per rider ("who can join my group"):
    any       anyone with a verified email
    ask       people with a college/work email join automatically; people with only a personal
              email (e.g. Gmail) need my approval first. Rejecting them blocks them.
    official  only people with a college or work email
"""

import math
import uuid
from datetime import datetime, timedelta, timezone

import places

MIN = 60 * 1000
IST = timezone(timedelta(hours=5, minutes=30))

# Matching rules
ETA_WINDOW_MS = 30 * MIN      # everyone in a group arrives within 30 min of each other
MAX_ZONE_KM = 8.0             # every pair of drop zones within 8 km (straight line)
MAX_RIDERS = 4                # one regular cab
MAX_BAGS = 6                  # luggage that fits in one cab
LOCK_BEFORE_MS = 15 * MIN     # group is fixed 15 min before the first arrival

# Housekeeping rules
WAITING_EXPIRES_AFTER_MS = 45 * MIN    # still alone 45 min after arrival -> removed
GROUP_DONE_AFTER_MS = 45 * MIN         # last member arrived 45 min ago -> group has left
ETA_PAST_LIMIT_MS = 30 * MIN           # can't enter an arrival more than 30 min ago
ETA_FUTURE_LIMIT_MS = 12 * 60 * MIN    # ...or more than 12 hours ahead
TRAIN_UPDATE_THRESHOLD_MS = 5 * MIN    # a different time on join counts as an update if > 5 min
MAX_ACTIVE_RIDERS = 200                # per station, keeps the DynamoDB item far below 400 KB
MAX_EVENTS = 40

OFFICIAL_BADGES = ("student", "work")  # college or work email (not Gmail, Yahoo, ...)
TRUST_LEVELS = ("any", "ask", "official")

CITIES, STATIONS, ZONES = places.build()


class RuleError(ValueError):
    """A request that breaks a rule; the message is shown to the user."""


SCHEMA = 3  # bump when the stored format changes; older station data is discarded on load


def new_state(station):
    return {"schema": SCHEMA, "station": station, "riders": {}, "trains": {}, "pools": {}, "events": [], "seq": 0}


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def zone_km(z1, z2):
    a, b = ZONES[z1], ZONES[z2]
    return haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])


def clock(ms):
    return datetime.fromtimestamp(ms / 1000, IST).strftime("%-I:%M %p")


def log(state, now, text, kind="info"):
    state["events"].append({"t": now, "kind": kind, "text": text})
    state["events"] = state["events"][-MAX_EVENTS:]


def rider_eta(state, rider):
    return state["trains"][rider["trainNo"]]["eta"]


def active_riders(state):
    return list(state["riders"].values())


def check_eta(eta, now):
    if not isinstance(eta, int):
        raise RuleError("Enter a valid arrival time.")
    if eta < now - ETA_PAST_LIMIT_MS:
        raise RuleError("That arrival time has already passed.")
    if eta > now + ETA_FUTURE_LIMIT_MS:
        raise RuleError("Arrival time must be within the next 12 hours.")


def clean_train(train_no):
    t = "".join(ch for ch in str(train_no).upper() if ch.isalnum() or ch == "-")[:12]
    if not t:
        raise RuleError("Enter your train number.")
    return t


# ---------------------------------------------------------------- rules

def compatible(state, a, b):
    """Can rider a and rider b share one cab? Returns (ok, reason). Reasons are worded for rider a."""
    if a["userId"] == b["userId"]:
        return False, "same person"
    gap = abs(rider_eta(state, a) - rider_eta(state, b))
    if gap > ETA_WINDOW_MS:
        return False, f"arrives {round(gap / MIN)} min apart from you (max {ETA_WINDOW_MS // MIN})"
    km = zone_km(a["zone"], b["zone"])
    if km > MAX_ZONE_KM:
        return False, f"going {km:.1f} km away from your area (max {MAX_ZONE_KM:g})"
    if a["womenOnly"] and not b["isWoman"]:
        return False, "you asked for a women-only group"
    if b["womenOnly"] and not a["isWoman"]:
        return False, "they asked for a women-only group"
    if b["userId"] in a.get("blocked", []) or a["userId"] in b.get("blocked", []):
        return False, "one of you blocked or declined the other"
    if a["trust"] == "official" and b["badge"] not in OFFICIAL_BADGES:
        return False, "you chose official email only, and they use a personal email"
    if b["trust"] == "official" and a["badge"] not in OFFICIAL_BADGES:
        return False, "they accept only official emails, and you use a personal email"
    # approval checks last, so a request is only shown when everything else fits
    if a["trust"] == "ask" and b["badge"] not in OFFICIAL_BADGES and b["id"] not in a["approved"]:
        return False, NEEDS_MY_APPROVAL
    if b["trust"] == "ask" and a["badge"] not in OFFICIAL_BADGES and a["id"] not in b["approved"]:
        return False, "waiting for their approval (you use a personal email)"
    return True, ""


NEEDS_MY_APPROVAL = "uses a personal email and needs your approval"


def fits(state, riders):
    """Is this set of riders a valid group?"""
    if len(riders) > MAX_RIDERS:
        return False
    if sum(r["bags"] for r in riders) > MAX_BAGS:
        return False
    for i in range(len(riders)):
        for j in range(i + 1, len(riders)):
            if not compatible(state, riders[i], riders[j])[0]:
                return False
    return True


def closeness(state, a, b):
    """Lower is better: km apart + 1 point per 10 minutes of arrival gap."""
    return zone_km(a["zone"], b["zone"]) + abs(rider_eta(state, a) - rider_eta(state, b)) / (10 * MIN)


# ---------------------------------------------------------------- groups

def _group_name(state):
    state["seq"] += 1
    n, label = state["seq"], ""
    while True:
        n, rem = divmod(n - 1, 26)
        label = chr(65 + rem) + label
        if n == 0:
            break
    return "Group " + label


def _names(state, ids):
    return ", ".join(state["riders"][i]["name"] for i in ids if i in state["riders"])


def _make_pool(state, member_ids, now):
    pid = uuid.uuid4().hex[:10]
    state["pools"][pid] = {"id": pid, "name": _group_name(state), "members": list(member_ids),
                           "status": "open", "createdAt": now, "lockedAt": None}
    for mid in member_ids:
        state["riders"][mid]["status"] = "pooled"
        state["riders"][mid]["poolId"] = pid
    return state["pools"][pid]


def _unpool(state, rid):
    r = state["riders"].get(rid)
    if r:
        r["status"], r["poolId"] = "waiting", None


def _dissolve(state, pid, now, why):
    pool = state["pools"].pop(pid)
    for mid in pool["members"]:
        _unpool(state, mid)
    if pool["members"]:
        log(state, now, f"{pool['name']} broke up ({why}). Finding a new group for "
                        f"{_names(state, pool['members'])}.", "heal")


def _repair_pools(state, now):
    """Drop riders who no longer fit their group (left, train slipped, blocked)."""
    for pid in list(state["pools"].keys()):
        pool = state["pools"][pid]
        pool["members"] = [mid for mid in pool["members"]
                           if mid in state["riders"] and state["riders"][mid]["poolId"] == pid]
        while len(pool["members"]) >= 2 and not fits(state, [state["riders"][x] for x in pool["members"]]):
            members = [state["riders"][x] for x in pool["members"]]

            def conflicts(r):
                return sum(1 for o in members if o is not r and not compatible(state, r, o)[0])

            # most conflicts first, then latest arrival (usually the one whose train slipped)
            worst = max(members, key=lambda r: (conflicts(r), rider_eta(state, r)))
            pool["members"].remove(worst["id"])
            _unpool(state, worst["id"])
            log(state, now, f"{worst['name']} moved out of {pool['name']} (no longer fits the group).", "slip")
        if len(pool["members"]) < 2:
            _dissolve(state, pid, now, "not enough people left")


def _housekeeping(state, now):
    """Close groups that have left, expire people who never found a group, drop unused trains."""
    for pid in list(state["pools"].keys()):
        pool = state["pools"][pid]
        last = max(rider_eta(state, state["riders"][x]) for x in pool["members"])
        if now >= last + GROUP_DONE_AFTER_MS:
            log(state, now, f"{pool['name']} has left the station.", "done")
            for x in pool["members"]:
                state["riders"].pop(x, None)
            del state["pools"][pid]
    for rid in list(state["riders"].keys()):
        r = state["riders"][rid]
        if r["status"] == "waiting" and now >= rider_eta(state, r) + WAITING_EXPIRES_AFTER_MS:
            log(state, now, f"{r['name']}'s request expired (arrived over 45 min ago).", "expire")
            del state["riders"][rid]
    used = {r["trainNo"] for r in state["riders"].values()}
    for t in list(state["trains"].keys()):
        if t not in used:
            del state["trains"][t]


def _lock_due_pools(state, now):
    for pool in state["pools"].values():
        if pool["status"] != "open":
            continue
        first = min(rider_eta(state, state["riders"][x]) for x in pool["members"])
        if now >= first - LOCK_BEFORE_MS:
            pool["status"], pool["lockedAt"] = "locked", now
            log(state, now, f"{pool['name']} is fixed: {_names(state, pool['members'])}. "
                            f"Meet at the pickup point.", "lock")


def _match_waiting(state, now):
    waiting = sorted((r for r in state["riders"].values() if r["status"] == "waiting"),
                     key=lambda r: (rider_eta(state, r), r["joinedAt"]))
    for r in waiting:
        if r["status"] != "waiting":
            continue
        # 1) join an existing open group if one fits
        best, best_score = None, None
        for pool in state["pools"].values():
            if pool["status"] != "open":
                continue
            members = [state["riders"][x] for x in pool["members"]]
            if fits(state, members + [r]):
                score = max(closeness(state, r, x) for x in members)
                if best is None or score < best_score:
                    best, best_score = pool, score
        if best:
            best["members"].append(r["id"])
            r["status"], r["poolId"] = "pooled", best["id"]
            log(state, now, f"{r['name']} joined {best['name']}.", "join")
            continue
        # 2) start a new group with other waiting riders, closest first
        group = [r]
        others = sorted((o for o in state["riders"].values()
                         if o["status"] == "waiting" and o["id"] != r["id"]),
                        key=lambda o: closeness(state, r, o))
        for o in others:
            if len(group) >= MAX_RIDERS:
                break
            if fits(state, group + [o]):
                group.append(o)
        if len(group) >= 2:
            pool = _make_pool(state, [g["id"] for g in group], now)
            log(state, now, f"{pool['name']} formed: {_names(state, pool['members'])}.", "form")


def recompute(state, now):
    _repair_pools(state, now)
    _housekeeping(state, now)
    _match_waiting(state, now)
    _lock_due_pools(state, now)
    return state


# ---------------------------------------------------------------- actions

def _set_train_eta(state, now, train_no, eta, source):
    train = state["trains"].get(train_no)
    if train is None:
        state["trains"][train_no] = {"eta": eta, "updatedAt": now, "updates": 0}
        return
    old = train["eta"]
    if abs(eta - old) <= TRAIN_UPDATE_THRESHOLD_MS:
        return
    train.update(eta=eta, updatedAt=now, updates=train.get("updates", 0) + 1)
    diff = round((eta - old) / MIN)
    log(state, now, f"Train {train_no} now arrives {clock(eta)} "
                    f"({'+' if diff >= 0 else ''}{diff} min, reported by {source}).", "delay")


def add_rider(state, now, *, user_id, name, badge, train_no, eta, zone, bags,
              is_woman, women_only, trust="any"):
    if trust not in TRUST_LEVELS:
        raise RuleError("Choose who can join your group.")
    city = STATIONS[state["station"]]["city"]
    if zone not in ZONES or ZONES[zone]["city"] != city:
        raise RuleError(f"Choose an area in {CITIES[city]['name']}.")
    try:
        bags = int(bags)
    except (TypeError, ValueError):
        raise RuleError("Enter how many bags you have.")
    if not 0 <= bags <= 4:
        raise RuleError("Bags must be between 0 and 4.")
    train_no = clean_train(train_no)
    check_eta(eta, now)
    if any(r["userId"] == user_id for r in state["riders"].values()):
        raise RuleError("You're already looking for a group at this station.")
    if len(state["riders"]) >= MAX_ACTIVE_RIDERS:
        raise RuleError("This station is very busy right now. Please try again in a few minutes.")
    if train_no not in state["trains"]:
        state["trains"][train_no] = {"eta": int(eta), "updatedAt": now, "updates": 0}
    # A train that's already known keeps its time: joining never moves other people's
    # arrival. A newer time is reported explicitly with report_delay ("Update arrival time").
    rid = uuid.uuid4().hex[:10]
    state["riders"][rid] = {
        "id": rid, "userId": user_id, "name": str(name)[:24], "badge": badge,
        "trainNo": train_no, "zone": zone, "bags": bags,
        "isWoman": bool(is_woman), "womenOnly": bool(women_only) and bool(is_woman),
        "trust": trust, "approved": [], "status": "waiting", "poolId": None,
        "joinedAt": now, "blocked": [],
    }
    log(state, now, f"{name} is arriving on train {train_no} at {clock(rider_eta(state, state['riders'][rid]))}, "
                    f"going to {ZONES[zone]['name']}.", "arrive")
    return recompute(state, now), rid


def leave(state, now, rider_id, why="found another ride and left"):
    r = state["riders"].pop(rider_id, None)
    if r is None:
        return state
    log(state, now, f"{r['name']} {why}.", "leave")
    return recompute(state, now)


def report_delay(state, now, train_no, new_eta, source):
    if train_no not in state["trains"]:
        raise RuleError("Nobody is waiting on that train.")
    check_eta(new_eta, now)
    _set_train_eta(state, now, train_no, int(new_eta), source)
    return recompute(state, now)


def block(state, now, rider_id, other_rider_id):
    me, other = state["riders"][rider_id], state["riders"][other_rider_id]
    if other["userId"] not in me["blocked"]:
        me["blocked"].append(other["userId"])
    log(state, now, f"{me['name']} blocked a co-rider. They won't be grouped again.", "block")
    return recompute(state, now)


def approve(state, now, rider_id, other_rider_id, accept):
    """Accept or decline someone with a personal email who wants to ride with me."""
    me, other = state["riders"][rider_id], state["riders"].get(other_rider_id)
    if other is None or other is me:
        raise RuleError("That person is no longer at this station.")
    if accept:
        if other_rider_id not in me["approved"]:
            me["approved"].append(other_rider_id)
        log(state, now, f"{me['name']} approved {other['name']} to share a cab.", "approve")
    else:
        if other["userId"] not in me["blocked"]:
            me["blocked"].append(other["userId"])
        log(state, now, f"{me['name']} declined a request to share a cab.", "block")
    return recompute(state, now)


# ---------------------------------------------------------------- views

def fare_estimate(station, zone_ids, riders):
    """Rough night cab fare, labelled as an estimate in the UI."""
    st = STATIONS[station]
    far = max(haversine_km(st["lat"], st["lon"], ZONES[z]["lat"], ZONES[z]["lon"]) for z in zone_ids)
    road_km = far * 1.4 + 1.5 * (len(set(zone_ids)) - 1)  # detour for extra stops
    total = round(80 + 22 * road_km)
    return {"total": total, "perPerson": math.ceil(total / max(riders, 1)), "km": round(road_km, 1)}


def solo_fare(station, zone):
    return fare_estimate(station, [zone], 1)["total"]


def pool_view(state, pool, reveal_names):
    members = sorted((state["riders"][x] for x in pool["members"]),
                     key=lambda r: (rider_eta(state, r), r["joinedAt"]))
    booker = members[0]  # first to arrive books the cab
    bags = sum(x["bags"] for x in members)
    return {
        "id": pool["id"], "name": pool["name"], "status": pool["status"],
        "meetup": STATIONS[state["station"]]["meetup"],
        "bookerId": booker["id"], "bags": bags,
        "cab": "SUV / XL" if bags > 4 or len(members) == 4 else "Sedan / hatchback",
        "fare": fare_estimate(state["station"], [x["zone"] for x in members], len(members)),
        "lockAt": min(rider_eta(state, x) for x in members) - LOCK_BEFORE_MS,
        "members": [{
            "id": x["id"], "name": x["name"] if reveal_names else None,
            "badge": x["badge"], "isWoman": x["isWoman"], "trainNo": x["trainNo"],
            "eta": rider_eta(state, x), "zone": x["zone"], "bags": x["bags"],
        } for x in members],
    }


def public_rider(state, r):
    return {"id": r["id"], "name": r["name"], "badge": r["badge"], "isWoman": r["isWoman"],
            "womenOnly": r["womenOnly"], "trust": r["trust"],
            "trainNo": r["trainNo"], "eta": rider_eta(state, r), "zone": r["zone"],
            "bags": r["bags"], "status": r["status"], "poolId": r["poolId"]}


def explain(state, me):
    """For each other person at the station: why they aren't in my group (no names shared)."""
    out = []
    my_pool = state["pools"].get(me["poolId"]) if me["poolId"] else None
    for o in sorted(state["riders"].values(), key=lambda r: rider_eta(state, r)):
        if o["id"] == me["id"] or (my_pool and o["id"] in my_pool["members"]):
            continue
        ok, reason = compatible(state, me, o)
        if reason == NEEDS_MY_APPROVAL:  # share just enough to decide: first name, badge, trip
            out.insert(0, {"eta": rider_eta(state, o), "zone": o["zone"], "inGroup": bool(o["poolId"]),
                           "reason": reason, "request": True, "riderId": o["id"], "name": o["name"],
                           "badge": o["badge"], "bags": o["bags"], "isWoman": o["isWoman"]})
            continue
        if ok:
            if my_pool:
                reason = "you're already in a group"
            elif o["poolId"]:
                pool = state["pools"][o["poolId"]]
                reason = ("their group is already fixed" if pool["status"] == "locked"
                          else "their group has no room for you (people or bags)")
            elif me["bags"] + o["bags"] > MAX_BAGS:
                reason = "too much luggage for one cab"
            else:
                reason = "matching now"
        out.append({"eta": rider_eta(state, o), "zone": o["zone"], "inGroup": bool(o["poolId"]),
                    "reason": reason})
    return out[:30]


def view_for(state, user_id, now):
    """What one user may see: their own entry and group, plus anonymous station activity."""
    me = next((r for r in state["riders"].values() if r["userId"] == user_id), None)
    out = {
        "station": state["station"], "now": now,
        "trains": {k: {"eta": v["eta"], "updatedAt": v.get("updatedAt"), "updates": v.get("updates", 0)}
                   for k, v in state["trains"].items()},
        "waitingCount": sum(1 for r in state["riders"].values() if r["status"] == "waiting"),
        "poolCount": len(state["pools"]),
        "me": public_rider(state, me) if me else None,
        "myPool": None, "soloFare": None, "others": [],
    }
    if me:
        out["soloFare"] = solo_fare(state["station"], me["zone"])
        out["others"] = explain(state, me)
        if me["poolId"]:
            out["myPool"] = pool_view(state, state["pools"][me["poolId"]], reveal_names=True)
    return out
