#!/usr/bin/env python3
"""0.1.8: what a customer's traffic is called - the game it is for, made from games.json.

The usage table counted bytes per catalogue *service*, and most services are a publisher's or
a console's: blizzard/main is Call of Duty's and Diablo's and Overwatch's alike, so the
per-customer and per-service reports could not say a game. Issue #34.

What has to hold: a connection is kept as the catalogue group its name belongs to ("service/group",
the list's own name - no host name of anyone's is stored); the name is made when it is read,
from the lists as they are - a group that exactly one entry of games.json needs is that game's
or that platform's, any other is the group - so adding a game renames its traffic with nothing
edited by hand; an operator's own groups are called what they called them; what was recorded
before, a bare service, still reads; and the rules of who sees it are the rules they were.
"""
import importlib.machinery
import importlib.util
import inspect
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
GB = 1024 ** 3
fails = []


def check(label, cond, detail=""):
    print(("  ok   " if cond else "  FAIL ") + label + ((" - " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(label)


def load(path, mod):
    spec = importlib.util.spec_from_loader(mod, importlib.machinery.SourceFileLoader(mod, os.path.join(ROOT, path)))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


panel = load("templates/smartdns-panel", "panel")
admin = load("templates/smartdns-admin", "admin")
panel.log = lambda *a: None
panel.print = lambda *a, **k: None
admin.log = lambda *a, **k: None

CAT = [
    {"key": "blizzard", "label": "Blizzard / Activision", "groups": [
        {"key": "main", "label": "همه", "domains": ["activision.com", "battle.net"]},
        {"key": "cod-https", "label": "Call of Duty (HTTPS)", "domains": ["rex-gvs.prod.demonware.net"]},
        {"key": "codm", "label": "Call of Duty: Mobile", "domains": ["codm.activision.com"]}]},
    {"key": "steam", "label": "Steam", "groups": [{"key": "main", "label": "همه", "domains": ["steampowered.com"]}]},
    {"key": "psn", "label": "PlayStation", "groups": [{"key": "main", "label": "همه", "domains": ["playstation.net"]},
                                                       {"key": "extra", "label": "ویژه", "domains": ["sonyentertainmentnetwork.com"]}]},
    {"key": "freefire", "label": "Free Fire", "groups": [{"key": "main", "label": "همه", "domains": ["freefiremobile.com"]}]},
    {"key": "custom", "label": "دامنه‌های دلخواه شما", "groups": [{"key": "main", "label": "همه", "domains": []}]},
]
GAMES = [
    {"key": "cod", "name": "کال آو دیوتی", "kind": "game", "needs": ["blizzard/main", "blizzard/cod-https"]},
    {"key": "diablo", "name": "دیابلو", "kind": "game", "needs": ["blizzard/main"]},
    {"key": "codcon", "name": "کال آو دیوتی کنسول", "kind": "game", "needs": ["blizzard/main", "blizzard/cod-https"]},
    {"key": "codm", "name": "کال آو دیوتی موبایل", "kind": "game", "needs": ["blizzard/codm"]},
    {"key": "freefire", "name": "فری فایر", "kind": "game", "needs": ["freefire/main"]},
    {"key": "steam", "name": "استیم", "kind": "platform", "needs": ["steam/main"]},
    {"key": "cs2", "name": "Counter-Strike 2", "kind": "game", "needs": ["steam/main"]},
    {"key": "psn", "name": "پلی‌استیشن نتورک", "kind": "platform", "needs": ["psn/main", "psn/extra"]},
]

print("what a key is called")
name = panel.usage_namer(CAT, GAMES, [{"id": 3, "name": "سایت‌های من"}])
n = name("blizzard/codm")
check("a group that exactly one game needs is that game's", (n["kind"], n["label"], n["key"]) == (
    "game", "کال آو دیوتی موبایل", "game:codm"), n)
check("  Free Fire's too", name("freefire/main")["label"] == "فری فایر" and name("freefire/main")["kind"] == "game")
n = name("psn/main")
check("one a single platform needs is that platform's", (n["kind"], n["label"]) == ("platform", "پلی‌استیشن نتورک"), n)
n = name("blizzard/main")
check("one several games need is the group, not any one of them: the publisher's",
      (n["kind"], n["label"], n["key"]) == ("group", "Blizzard / Activision", "blizzard/main"), n)
n = name("steam/main")
check("  nor a game and a platform together", n["kind"] == "group" and n["label"] == "Steam", n)
check("one that two games need is the group, with its own name when the service has several",
      name("blizzard/cod-https")["label"] == "Blizzard / Activision — Call of Duty (HTTPS)")
check("a group nothing in games.json needs is the group too",
      name("psn/extra")["kind"] == "platform" and name("steam/other")["kind"] == "group")
check("  and a key the catalogue no longer has is not a crash, and is shown as it is", name("gone/main")["label"] == "gone/main")
check("the operator's own group is called what they called it",
      name("cg3/main") == {"key": "cg3/main", "label": "سایت‌های من", "kind": "group"})
check("  and their domains in no group are the service's own name",
      name("custom/main")["label"] == "دامنه‌های دلخواه شما")
check("what was recorded before - a bare service - still reads, as the service",
      name("blizzard") == {"key": "blizzard", "label": "Blizzard / Activision", "kind": "service"}
      and name("unknown")["label"] == "unknown")
check("the traffic that is no service keeps its names",
      name("_other")["label"] == "سایر" and name("_http")["kind"] == "other" and name("_dns")["label"])

print("made when read: nothing is edited by hand")
more = GAMES + [{"key": "diablo4", "name": "Diablo IV", "kind": "game", "needs": ["blizzard/main"]}]
check("a game added to games.json does not rename a group it shares", panel.usage_namer(CAT, more)("blizzard/main")["kind"] == "group")
only = [g for g in GAMES if g["key"] != "diablo"]
n = panel.usage_namer(CAT, only)("blizzard/main")
only = [g for g in GAMES if g["key"] not in ("diablo", "codcon")]
n = panel.usage_namer(CAT, only)("blizzard/main")
check("  and ones removed leave one game that needs it, so it is that game's",
      n["kind"] == "game" and n["label"] == "کال آو دیوتی", n)
check("  with no games at all every group is itself", panel.usage_namer(CAT, [])("blizzard/codm")["kind"] == "group")
check("a game with no needs, or one with none named, is not a crash",
      panel.usage_namer(CAT, [{"key": "x", "kind": "game"}, {"key": "y", "kind": "game", "needs": None}])("steam/main")["kind"] == "group")

print("adding up")
rows = [("blizzard/codm", 5), ("freefire/main", 7), ("blizzard", 3), ("blizzard/main", 11), ("steam/main", 2), ("_other", 1)]
got = panel.fold_usage(rows, name)
check("biggest first, each with its kind - a bare service an older key meant joins its group's line",
      [e["bytes"] for e in got] == [14, 7, 5, 2, 1]
      and [e["kind"] for e in got] == ["group", "game", "game", "group", "other"], got)
check("  and by itself it stays the service, as it was",
      panel.fold_usage([("blizzard", 3)], name) == [{"key": "blizzard", "label": "Blizzard / Activision",
                                                     "kind": "service", "bytes": 3}])
two = {"key": "pair", "name": "جفت", "kind": "game", "needs": ["psn/main", "psn/extra"]}
solo = panel.usage_namer(CAT, [two])
got = panel.fold_usage([("psn/main", 4), ("psn/extra", 6)], solo)
check("two groups of one game are one entry", got == [{"key": "game:pair", "label": "جفت", "kind": "game", "bytes": 10}], got)
check("and an empty list is an empty list", panel.fold_usage([], name) == [] and panel.fold_usage([("a/b", None)], name)[0]["bytes"] == 0)

print("recorded as the list's own name")
tmp = tempfile.mkdtemp()
db = os.path.join(tmp, "panel.db")
store = panel.Store(db)
store.run("INSERT INTO templates (name, is_default, created_at) VALUES ('کامل', 1, ?)", (panel.now(),))
u = store.create_user(111, "ali", "علی")
store.run("UPDATE users SET status = 'active', quota_bytes = ?, used_bytes = 0, expires_at = ? WHERE id = ?",
          (100 * GB, (datetime.now(timezone.utc) + timedelta(days=20)).isoformat(), u["id"]))
panel.register_ip(store, u["id"], "203.0.113.5")
gid = store.run("INSERT INTO custom_groups (name, created_at) VALUES ('سایت‌های من', ?)", (panel.now(),)).lastrowid
store.run("INSERT INTO custom_domains (domain, added_at, group_id) VALUES ('mine.example', ?, ?)", (panel.now(), gid))
store.run("INSERT INTO custom_domains (domain, added_at) VALUES ('loose.example', ?)", (panel.now(),))
admin.CFG = {"ADMIN_PATH": "p"}
panel.record_services(store, {"203.0.113.5": {
    "codm.activision.com": 100, "x.codm.activision.com": 50, "login.activision.com": 30, "rex-gvs.prod.demonware.net": 20,
    "cdn.freefiremobile.com": 40, "a.mine.example": 9, "loose.example": 8, "nobody.example": 1, ":1119": 6}}, CAT)
kept = {r["service"]: r["bytes"] for r in store.q("SELECT * FROM usage_service")}
check("a host is kept as the group its name is in, by the longest name of the list's",
      kept.get("blizzard/codm") == 150 and kept.get("blizzard/main") == 30 and kept.get("blizzard/cod-https") == 20
      and kept.get("freefire/main") == 40, kept)
check("the operator's own domains as their group, or the loose ones", kept.get("cg%d/main" % gid) == 9
      and kept.get("custom/main") == 8, kept)
check("a name that is none of ours, and a bare port, as before", kept.get("_other") == 1 and kept.get("blizzard") == 6, kept)
dump = json.dumps([dict(r) for r in store.q("SELECT * FROM usage_service")])
check("no host name is kept anywhere", not any(h in dump for h in ("activision.com", "demonware", "freefiremobile", "example")))

print("what is read")
panel.GAMES[:] = GAMES
panel.CATALOGUE[:] = CAT
view = panel.usage_view(store, store.one("SELECT * FROM users WHERE id = ?", (u["id"],)), CAT)
by = {s["label"]: s for s in view["services"]}
check("the customer's own page names the games", by["کال آو دیوتی موبایل"]["bytes"] == 150
      and by["کال آو دیوتی موبایل"]["kind"] == "game" and by["فری فایر"]["kind"] == "game", by)
check("  the publisher's group as the publisher - with the bare service an older key meant, one line - "
      "and their own group by its name",
      by["Blizzard / Activision"]["bytes"] == 30 + 6 and by["Blizzard / Activision"]["kind"] == "group"
      and by["Blizzard / Activision"]["key"] == "blizzard/main" and by["سایت‌های من"]["bytes"] == 9
      and by["Blizzard / Activision — Call of Duty (HTTPS)"]["bytes"] == 20, by)
check("  biggest first", [s["bytes"] for s in view["services"]] == sorted((s["bytes"] for s in view["services"]), reverse=True))
for i in range(2, 7):
    other = store.create_user(1000 + i, "u%d" % i, "u%d" % i)
    panel.register_ip(store, other["id"], "198.51.100.%d" % i)
    panel.record_services(store, {"198.51.100.%d" % i: {"codm.activision.com": 10}}, CAT)
r = panel.traffic_report(store, None, 7)
check("the admin's report names the games too, with the same fields and a kind",
      r["services"] and r["services"][0]["label"] == "کال آو دیوتی موبایل" and r["services"][0]["kind"] == "game"
      and {"key", "label", "kind", "bytes", "share_percent"} <= set(r["services"][0]), r["services"][:2])
check("  and the shares still add to the whole", abs(sum(s["share_percent"] for s in r["services"]) - 100) < 0.5, r["services"])
check("  a few customers' are still not given, however asked",
      panel.traffic_report(store, 12345, 7)["services"] == [])
admin.STORE = admin.Store(db)
admin.catalogue_now = lambda: CAT
admin.GAMES[:] = GAMES
names, whole = admin.top_services()
check("the admin panel's home page lists the same names", names and names[0][0] == "کال آو دیوتی موبایل"
      and dict(names).get("فری فایر") == 40, names)

print("one copy of the rule in both programs")
same = all(inspect.getsource(getattr(panel, f)) == inspect.getsource(getattr(admin, f))
           for f in ("group_key", "usage_namer", "fold_usage"))
check("the panel writes the table and the admin reads it: the same three functions, to the letter", same)

print("the real lists")
services = json.loads(open(os.path.join(ROOT, "domains/services.json"), encoding="utf-8").read())["services"]
games = json.loads(open(os.path.join(ROOT, "domains/games.json"), encoding="utf-8").read())["games"]
real = panel.usage_namer(services, games, [])
keys = [panel.group_key(s, g) for s in services for g in s["groups"]]
labels = [real(k) for k in keys]
check("every group of the shipped catalogue has a name and a kind", all(x["label"] and x["kind"] in
      ("game", "platform", "group") for x in labels) and len(set(keys)) == len(keys))
check("Call of Duty: Mobile and Free Fire come out as games - the new ones",
      real("blizzard/codm")["label"] == "کال آو دیوتی موبایل" and real("freefire/main")["label"] == "فری فایر")
check("a publisher's shared group is not named for one of its games",
      real("blizzard/main")["kind"] != "game" and real("steam/main")["kind"] != "game")
check("Counter-Strike 2 and Dota 2 are in games.json, needing Steam's names",
      {g["key"] for g in games} >= {"cs2", "dota2"}
      and all("steam/main" in g["needs"] for g in games if g["key"] in ("cs2", "dota2")))

shutil.rmtree(tmp, ignore_errors=True)
print()
print("FAILED: %s" % ", ".join(fails) if fails else "all passed")
sys.exit(1 if fails else 0)
