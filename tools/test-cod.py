#!/usr/bin/env python3
"""Call of Duty through the service.

What has to hold: Demonware - Call of Duty's network layer, whose lobby and
STUN are not on 443 - resolves directly, on the main resolver and in every
template, never routed: routed, MW III and Warzone stop at "Networking failed
to start" (HUENEME - NEGEV). And `smartdns bypass` on a name that is routed
itself says it cannot work, rather than claiming it did.
"""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
fails = []


def check(label, cond, detail=""):
    print(("  ok   " if cond else "  FAIL ") + label +
          ((" - " + str(detail)[:400]) if detail and not cond else ""))
    if not cond:
        fails.append(label)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


print("Demonware")
check("the main resolver asks for it directly",
      "server=/demonware.net/#" in read("common/bypass.conf").splitlines())
listed = [l.strip() for l in read("domains/domains.txt").splitlines()]
# Four HTTPS names under it answer an Iranian address with 403 and stop the game
# at "Checking for update"; those, and nothing else under demonware.net, are routed.
CHECK = ["objectstore-cloud-prod-rex.egcp.demonware.net", "objectstore-publishers-cod.prod.demonware.net", "objectstore-publishers-rex.prod.demonware.net", "rex-gvs.prod.demonware.net", "user-consent.prod.demonware.net"]
check("it is not on the shared routed list, nor any name under it - but four",
      sorted(l for l in listed if l == "demonware.net" or l.endswith(".demonware.net")) == CHECK)
services = json.loads(read("domains/services.json"))["services"]
routed = [d for s in services if s["key"] != "bypass" for g in s["groups"] for d in g["domains"]
          if d == "demonware.net" or d.endswith(".demonware.net")]
check("nor in any service a template can route - but the same four, in one group",
      sorted(routed) == CHECK, routed)
https = next(g for s in services if s["key"] == "blizzard" for g in s["groups"] if g["key"] == "cod-https")
check("that group is Call of Duty's, and not opt-in", sorted(https["domains"]) == CHECK and not https.get("opt_in"))
games = json.loads(read("domains/games.json"))
games = games["games"] if isinstance(games, dict) else games
check("and the game asks for it", "blizzard/cod-https" in next(g for g in games if g["key"] == "cod")["needs"])
asks = sorted(g["key"] for g in games if "blizzard/cod-https" in g["needs"])
check("only the Call of Duty entries ask for it - not WoW, Overwatch or the rest of Battle.net",
      asks == ["cod", "cod-console"], str(asks))
console = next(g for g in games if g["key"] == "cod-console")
check("the console entry needs Activision's names and these four, and no Battle.net download",
      sorted(console["needs"]) == ["blizzard/cod-https", "blizzard/main"])
group = next(g for s in services if s["key"] == "bypass" for g in s["groups"]
             if g["key"] == "demonware")
check("every template bypasses it, the group being locked",
      group["domains"] == ["demonware.net"] and group.get("locked"))
cod = next(g for s in services for g in s["groups"] if "callofduty.com" in g["domains"])
check("while Call of Duty's sites and accounts stay routed",
      "activision.com" in cod["domains"] and "callofduty.com" in cod["domains"])

print("the texture streaming (issue #35)")
import re
# The game fetches its on-demand skins and calling cards over plain HTTP from
# cod-assets.cdn.callofduty.com, and a console does not follow a 301 to https: the exit's port 80 has
# to carry that name, as it carries the consoles' download hosts - and only that zone of Activision's.
exit_conf = read("templates/exit-nginx.conf")
m80 = re.search(r"listen 80;\n\s*listen \[::\]:80;\n\s*server_name ~(\S+);", exit_conf)
check("the exit's server on port 80 has a server_name for the console hosts", m80 is not None)
nginx_re = re.compile(m80.group(1))
check("it carries Call of Duty's texture CDN", bool(nginx_re.match("cod-assets.cdn.callofduty.com"))
      and bool(nginx_re.match("any.other.cdn.callofduty.com")))
check("  and the console hosts it always carried",
      all(nginx_re.match(h) for h in ("gst.prod.dl.playstation.net", "assets1.xboxlive.com", "x.gamepass.com",
                                       "a.playstation.com")))
check("  and not the rest of callofduty.com, nor a name that only ends alike - the port is open to the internet",
      not any(nginx_re.match(h) for h in (
          "callofduty.com", "www.callofduty.com", "my.callofduty.com", "prod.cdni.callofduty.com",
          "cdn.callofduty.com", "evilcdn.callofduty.com", "cdn.callofduty.com.evil.example",
          "evil.example", "cod-assets.cdn.callofduty.com.evil.example", "a.callofduty.com")))
check("the exit still refuses everyone but the relays and the tunnel on that port",
      "include /etc/nginx/smartdns-relays.conf;" in exit_conf.split(m80.group(0))[1].split("location /")[0]
      and "allow 127.0.0.1;" in exit_conf.split(m80.group(0))[1].split("location /")[0]
      and "deny all;" in exit_conf.split(m80.group(0))[1].split("location /")[0])
check("  and still falls back to the https redirect where a name does not speak HTTP",
      "error_page 502 504 = @https_redirect;" in exit_conf.split(m80.group(0))[1].split("# Battle.net")[0])
src_sync, src_admin = read("templates/smartdns-sync"), read("templates/smartdns-admin")
pat = lambda src: re.search(r'^CONSOLE_HTTP = re\.compile\(r"([^"]+)"\)$', src, re.M).group(1)
check("the diagnose in the sync and in the admin panel asks port 80 of the same names as the exit carries",
      pat(src_sync) == pat(src_admin) == m80.group(1), (pat(src_sync), pat(src_admin), m80.group(1)))
check("the name is routed to the exit in the first place: callofduty.com is in the list",
      "callofduty.com" in listed)
check("Demonware's fifth HTTPS name, which Google's edge refuses an Iranian address, is routed with the four",
      "objectstore-publishers-rex.prod.demonware.net" in https["domains"]
      and "objectstore-publishers-rex.prod.demonware.net" in listed and len(https["domains"]) == 5)
check("  while the rest of demonware.net stays direct",
      "server=/demonware.net/#" in read("common/bypass.conf").splitlines()
      and "demonware.net" not in listed)

print("smartdns bypass")
cli = read("templates/smartdns")
check("a routed name is refused, with what to do instead",
      'elif grep -qxF "address=/$d/$IP" "$CONF"; then' in cli
      and "is routed itself" in cli)
body = cli[cli.index("  bypass)"):cli.index("  unbypass)")]
check("  and dnsmasq is restarted only when a bypass was added",
      '[ -n "$changed" ] || exit 0' in body and body.count("changed=1") == 1
      and body.index('[ -n "$changed" ] || exit 0') < body.index("systemctl restart dnsmasq"))

print()
print("%d FAILED: %s" % (len(fails), "; ".join(fails)) if fails else "all checks passed")
sys.exit(1 if fails else 0)
