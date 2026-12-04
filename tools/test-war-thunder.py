#!/usr/bin/env python3
"""0.1.9: War Thunder and War Thunder Mobile.

The whole of gaijin.net, gaijinent.com, warthunder.com and wtmobile.com was routed, so the game's
own servers - the gates (mgate) on TCP 7800-7854, chat on 5222 - resolved to a relay that listens
on 80 and 443 only: the sign-in worked and the load stopped. Those names now resolve directly, from a
locked group, like EA's and Call of Duty's; the site, the sign-in and the API stay routed.

What has to hold: the names are in the bypass group, in dnsmasq's bypass file and in the audit's list
of names that must be direct, and nowhere in the routed list; they are exact names, never a zone, so
nothing else of Gaijin's goes direct; every template bypasses them and none can tick them off; and the
games say why and what to do about a gate that is not listed.
"""
import importlib.machinery
import importlib.util
import json
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
fails = []


def check(label, cond, detail=""):
    print(("  ok   " if cond else "  FAIL ") + label + ((" - " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(label)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


spec = importlib.util.spec_from_loader("panel", importlib.machinery.SourceFileLoader(
    "panel", os.path.join(ROOT, "templates", "smartdns-panel")))
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)
panel.log = lambda *a, **k: None
cat = json.loads(read("domains/services.json"))["services"]
games = {g["key"]: g for g in json.loads(read("domains/games.json"))["games"]}
master = {l.strip() for l in read("domains/domains.txt").splitlines() if l.strip()}
conf = read("common/bypass.conf")
direct_lines = set(re.findall(r"^server=/([^/]+)/#$", conf, re.M))
grp = next(g for s in cat if s["key"] == "bypass" for g in s["groups"] if g["key"] == "gaijin")
GATES = ["mgate-wtm-01.warthunder.com", "mgate-wtm-02.warthunder.com", "mgate-wtm-03.warthunder.com"]
PC = ["mgate-01.warthunder.com", "mgate-02.warthunder.com"]
CHAT = ["chat-lw-nl-02.warthunder.com", "chat-lw-nl-03.warthunder.com", "chat-lw-nl-04.warthunder.com"]

print("the names")
check("War Thunder Mobile's three gates, the PC's two and the chat servers are in the group",
      set(GATES + PC + CHAT) <= set(grp["domains"]), grp["domains"])
check("the group is locked and opt-in, like EA's, and says what stays routed",
      grp.get("locked") is True and grp.get("opt_in") is True and "wtmobile.com" in grp["note"] and "۵۲۲۲" in grp["note"])
check("every one is an exact name under warthunder.com, never the zone itself - nothing else of Gaijin's goes direct",
      all(d.endswith(".warthunder.com") and d != "warthunder.com" and d.count(".") >= 2 for d in grp["domains"])
      and not any(d in ("warthunder.com", "gaijin.net", "gaijinent.com", "wtmobile.com", "gaijin-network.com")
                  for d in grp["domains"]))
check("dnsmasq's bypass file names the same ones", set(grp["domains"]) <= direct_lines
      and not any(d in direct_lines for d in ("warthunder.com", "gaijin.net", "gaijinent.com", "wtmobile.com")))
check("none is on the routed list, nor in any group a template can route",
      not (set(grp["domains"]) & master)
      and not any(d in grp["domains"] for s in cat if s["key"] != "bypass" for g in s["groups"] for d in g["domains"]))
audit = read("tools/audit-catalogue.py")
check("and the audit would refuse one being routed", all('"%s"' % d in audit for d in grp["domains"]))

print("what dnsmasq does with a name")
routed = {d for s in cat if s["key"] != "bypass" for g in s["groups"] if not g.get("opt_in") for d in g["domains"]}


def verdict(name):
    parts = name.split(".")
    for i in range(len(parts) - 1):
        tail = ".".join(parts[i:])
        if tail in direct_lines:
            return "direct"
        if tail in routed:
            return "routed"
    return "direct"


check("the gates and chat resolve directly: the game's own ports are not the relay's",
      all(verdict(n) == "direct" for n in GATES + PC + CHAT))
check("the sign-in, the API, the site and the mobile game's own zone are still routed",
      all(verdict(n) == "routed" for n in (
          "login.gaijin.net", "yupmaster.gaijinent.com", "api.gaijinent.com", "www.warthunder.com", "forum.warthunder.com",
          "client-stats.warthunder.com", "char-lw-nl-005-3.warthunder.com", "wtmobile.com", "api.wtmobile.com",
          "01-wtm-akamai.cdn.gaijin.net", "enlisted.net")))
check("a gate that is not listed is routed as it was - found with smartdns-watch, added with smartdns bypass",
      verdict("mgate-wtm-04.warthunder.com") == "routed")

print("the templates")
store = panel.Store(os.path.join(tempfile.mkdtemp(), "panel.db"))
default = store.ensure_default_template(cat)["id"]
only = store.run("INSERT INTO templates (name, is_default, created_at) VALUES ('only gaijin', 0, ?)", (panel.now(),)).lastrowid
store.run("INSERT INTO template_services (template_id, service_key, group_key) VALUES (?, 'coop', 'gaijin')", (only,))
for label, tid in (("the default template", default), ("one that routes only Gaijin", only)):
    byp = set(store.bypass_for(tid, cat))
    rt = set(store.routed_for(tid, cat))
    check("%s resolves the game's names directly, and routes the rest of Gaijin's" % label,
          set(grp["domains"]) <= byp and not (set(grp["domains"]) & rt)
          and {"gaijin.net", "warthunder.com", "wtmobile.com", "gaijinent.com"} <= rt, (len(byp), len(rt)))

print("the games")
for key in ("warthunder", "warthundermobile"):
    n = games[key]["note"]
    check("%s says why, and what to do about a gate that is not listed" % key,
          "smartdns bypass" in n and "sudo smartdns-watch" in n and ("۷۸۰۰" in n or "mgate-wtm" in n) and "Gaijin" in n)
check("and the entries still need what they did",
      games["warthunder"]["needs"] == ["coop/gaijin", "steam/main"] and games["warthundermobile"]["needs"] == ["coop/gaijin"])
check("the old guess at ports (20433, 8090) is not in the notes",
      "۲۰۴۳۳" not in games["warthunder"]["note"] and "۸۰۹۰" not in games["warthundermobile"]["note"])

print()
print("FAILED: %s" % ", ".join(fails) if fails else "all passed")
sys.exit(1 if fails else 0)
