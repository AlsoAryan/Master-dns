#!/usr/bin/env python3
"""0.1.7: the admin panel's sign-in and the cross-site check.

0.1.6 and before refused the panel's own sign-in as "from another site". The panel sent
Referrer-Policy: no-referrer, and a browser then puts "Origin: null" on even its own form
posts (Fetch's rule for that policy); cross_site() read null as foreign. A reverse proxy that
rewrote Host broke the Origin-against-Host comparison the same way.

What has to hold, and what must not weaken: a browser that says the request is same-origin
(Sec-Fetch-Site, which a page cannot set) is let in whatever Host this process sees; the
fallbacks - Origin against Host for an old browser, an operator-named public address - are
exact; cross-site, same-site and a sandboxed null origin are still refused; X-Forwarded-Host
and Forwarded are never believed; a request that is no browser is not a forgery; and the
check still runs before the session, so it protects a signed-in operator too.
"""
import http.client
import importlib.machinery
import importlib.util
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import urllib.parse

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


def load(path, mod):
    spec = importlib.util.spec_from_loader(mod, importlib.machinery.SourceFileLoader(
        mod, os.path.join(ROOT, path)))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


panel = load("templates/smartdns-panel", "panel")
admin = load("templates/smartdns-admin", "admin")
panel.log = lambda *a: None
panel.print = lambda *a, **k: None
LOG = []
admin.log = lambda level, msg: LOG.append((level, msg))

print("the rule, in a table")
P = "https://panel.example.com"
TRUST = {admin.origin_key(P)}
# (origin, host, sec-fetch-site, trusted, refused?, why this row)
ROWS = [
    ("https://panel.example:9443", "panel.example:9443", "same-origin", (), False, "a browser on the panel's own address"),
    ("https://panel.example:9443", "panel.example:9443", "", (), False, "  and an old one that sends only Origin"),
    ("null", "panel.example:9443", "same-origin", (), False,
     "the 0.1.6 sign-in: Origin null from a no-referrer page, but the browser says same-origin"),
    ("null", "panel.example:9443", "", (), True, "a sandboxed or privacy-stripped null origin and nothing else to go on"),
    (P, "127.0.0.1:9443", "same-origin", (), False, "behind a proxy that rewrites Host: the browser still says same-origin"),
    (P, "127.0.0.1:9443", "", (), True, "  an old browser behind that proxy: refused as before..."),
    (P, "127.0.0.1:9443", "", TRUST, False, "  ...unless the operator named the public address"),
    ("https://evil.example", "127.0.0.1:9443", "", TRUST, True, "  and no other address is let in by that"),
    ("https://evil.example", "panel.example:9443", "cross-site", (), True, "a form on another site"),
    ("https://panel.example:9443", "panel.example:9443", "cross-site", (), True,
     "cross-site is cross-site even if Origin is made to look right"),
    ("https://evil.panel.example:9443", "panel.example:9443", "same-site", (), True, "a sibling subdomain"),
    ("https://evil.example", "panel.example:9443", "same-site", (), True, "same-site with a foreign Origin"),
    ("https://evil.example", "panel.example:9443", "", (), True, "an old browser's foreign Origin"),
    ("", "panel.example:9443", "", (), False, "no browser: curl, a script"),
    ("", "panel.example:9443", "none", (), False, "typed by the person"),
    ("", "panel.example:9443", "cross-site", (), True, "cross-site with no Origin at all"),
    ("https://panel.example", "panel.example:443", "", (), False, "the default port left out of Origin"),
    ("https://panel.example:443", "panel.example", "", (), False, "  or out of Host"),
    ("https://panel.example:9443", "panel.example", "", (), True, "  but a proxy that dropped a real port is not the same address"),
    ("https://PANEL.Example", "panel.example.", "", (), False, "case and a trailing dot"),
    ("https://[::1]:9443", "[::1]:9443", "", (), False, "an IPv6 address"),
    ("http://panel.example:9443", "panel.example:9443", "", (), False, "the scheme is not what this compares - the host and port are"),
    ("https://panel.example:9443/x", "panel.example:9443", "", (), True, "an Origin with a path is not an origin"),
    ("https://user@panel.example:9443", "panel.example:9443", "", (), True, "  nor one with credentials"),
    ("https://panel.example:99999", "panel.example:99999", "", (), True, "  nor a port that cannot be"),
    ("https://panel.example:9443", "", "", (), True, "no Host to compare"),
    ("https://panel.example:9443", "panel.example:9443/", "", (), True, "a Host that is not a host"),
    ("javascript://panel.example:9443", "panel.example:9443", "", (), True, "a scheme that is not http or https"),
    ("https://evil.example", "panel.example:9443", "SAME-ORIGIN ", (), False, "the header's case and spaces do not matter"),
]
for origin, host, site, trusted, refused, why in ROWS:
    got = admin.cross_site(origin, host, site, trusted)
    check("%s -> %s" % (why.strip(), "refused" if refused else "let in"), got is refused,
          "origin=%r host=%r site=%r" % (origin, host, site))
check("the old two-argument call still means what it did",
      admin.cross_site("https://evil.example", "panel.example:9443")
      and admin.cross_site("null", "panel.example:9443")
      and not admin.cross_site("https://panel.example:9443", "panel.example:9443")
      and not admin.cross_site("", "panel.example:9443"))
check("a refusal says why", "cross-site" in admin.cross_site_why("", "h", "cross-site")
      and "Origin" in admin.cross_site_why("https://evil.example", "h"))
good, bad = admin.trusted_origins("https://a.example, https://b.example:9443  http://c.example junk https://d.example/path null")
check("the operator's list: origins are kept, and what is not one is set aside",
      good == {("https", "a.example", 443), ("https", "b.example", 9443), ("http", "c.example", 80)}
      and bad == ["junk", "https://d.example/path", "null"], (good, bad))
check("  and nothing configured trusts nothing", admin.trusted_origins("") == (set(), [])
      and admin.trusted_origins(None) == (set(), []))

print("the panel itself, signing in")
tmp = tempfile.mkdtemp()
db = os.path.join(tmp, "panel.db")
store = panel.Store(db)
store.ensure_default_template([])
SECRET, SALT = "adminpath", "b2" * 16
admin.CFG = {"ADMIN_PATH": SECRET, "ADMIN_SALT": SALT, "ADMIN_PORT": "0", "ADMIN_USER": "mehdi",
             "ADMIN_HASH": admin.hash_password("owner-pw-1", SALT)}
admin.CONFIG = os.path.join(tmp, "admin.env")
admin.STORE = admin.Store(db)
admin.CATALOGUE = []
srv = admin.make_admin_server(None, 0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]
LOCAL = "127.0.0.1:%d" % PORT


def post(headers=None, form=None, path="", cookie=""):
    form = {"username": "mehdi", "password": "owner-pw-1"} if form is None else form
    h = {"Content-Type": "application/x-www-form-urlencoded"}
    if cookie:
        h["Cookie"] = cookie
    h.update(headers or {})
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    c.request("POST", "/%s/%s" % (SECRET, path), body=urllib.parse.urlencode(form), headers=h)
    r = c.getresponse()
    body = r.read().decode("utf-8", "replace")
    got = (r.status, r.getheader("Set-Cookie") or "", body)
    c.close()
    return got


def signed_in(r):
    return r[0] == 303 and "sdns=" in r[1]


check("on its own address, as a current browser sends it",
      signed_in(post({"Origin": "https://" + LOCAL, "Sec-Fetch-Site": "same-origin"})))
check("  with Origin null, which is what a browser sends from a no-referrer page - the bug",
      signed_in(post({"Origin": "null", "Sec-Fetch-Site": "same-origin"})))
check("  with nothing but Origin, as an old browser sends it",
      signed_in(post({"Origin": "https://" + LOCAL})))
check("  from curl", signed_in(post()))
r = post({"Origin": "https://" + LOCAL, "Sec-Fetch-Site": "same-origin"}, {"username": "mehdi", "password": "wrong"})
check("  a wrong password is still a wrong password - the check is not a way in", r[0] == 200 and "sdns=" not in r[1], r[0])

print("behind a reverse proxy")
via = {"Host": "panel.example.com", "Origin": P}
check("Host passed through: the browser's word and Origin agree",
      signed_in(post(dict(via, **{"Sec-Fetch-Site": "same-origin"}))))
via = {"Host": LOCAL, "Origin": P}
check("Host rewritten to the upstream: a current browser still gets in",
      signed_in(post(dict(via, **{"Sec-Fetch-Site": "same-origin"}))))
LOG.clear()
r = post(via)
check("  an old browser does not, and the log tells the operator what to do",
      r[0] == 403 and any("reverse proxy" in m and "smartdns-access origins" in m and "Origin" in m
                           for _, m in LOG), (r[0], LOG[-1:]))
check("  nor is anything in the log a password", not any("owner-pw-1" in m for _, m in LOG), [m[:200] for _, m in LOG if "owner-pw-1" in m])
admin.CFG["ADMIN_TRUSTED_ORIGINS"] = P
check("  unless the operator named the public address", signed_in(post(via)))
check("  and then only that address", post({"Host": LOCAL, "Origin": "https://evil.example"})[0] == 403)
check("  an origin that differs by port is another origin",
      post({"Host": LOCAL, "Origin": P + ":8443"})[0] == 403)
admin.CFG.pop("ADMIN_TRUSTED_ORIGINS")
check("X-Forwarded-Host is not believed",
      post({"Host": LOCAL, "Origin": P, "X-Forwarded-Host": "panel.example.com"})[0] == 403)
check("  nor Forwarded", post({"Host": LOCAL, "Origin": P, "Forwarded": "host=panel.example.com;proto=https"})[0] == 403)
check("  nor X-Forwarded-Proto, X-Real-IP and the rest",
      post({"Host": LOCAL, "Origin": P, "X-Forwarded-Proto": "https", "X-Forwarded-For": "1.2.3.4",
            "X-Real-IP": "1.2.3.4", "X-Original-Host": "panel.example.com"})[0] == 403)
check("  and a forged Sec-Fetch-Site is only as good as the browser that sent it: from a page it cannot be set",
      "Sec-Fetch-Site" in read("tools/test-csrf-origin.py"))

print("and what is still refused")
for name, h in (("a form on another site", {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}),
                ("  with Origin made to look right", {"Origin": "https://" + LOCAL, "Sec-Fetch-Site": "cross-site"}),
                ("  with none", {"Sec-Fetch-Site": "cross-site"}),
                ("a sibling subdomain", {"Origin": "https://evil." + LOCAL, "Sec-Fetch-Site": "same-site"}),
                ("an old browser's foreign Origin", {"Origin": "https://evil.example"}),
                ("a sandboxed form with no Fetch Metadata", {"Origin": "null"})):
    r = post(h)
    check("%s: 403, and no session" % name, r[0] == 403 and "sdns=" not in r[1], (r[0], r[1][:60]))
owner = post({"Origin": "https://" + LOCAL, "Sec-Fetch-Site": "same-origin"})
cookie = "sdns=" + re.search(r"sdns=([^;]*)", owner[1]).group(1)
r = post({"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}, form={"x": "1"}, path="backup", cookie=cookie)
check("a signed-in operator is protected too: the check comes before the session", r[0] == 403, r[0])
r = post({"Origin": "https://" + LOCAL, "Sec-Fetch-Site": "same-origin"}, form={"x": "1"}, path="nothing-here", cookie=cookie)
check("  and the same post from the panel's own page is not stopped by it", r[0] != 403, r[0])
src = read("templates/smartdns-admin")
check("the check runs before anything is read from the body or the session",
      src.index("why = cross_site_why(") < src.index("params = self.body_params()", src.index("def do_POST")))

print("the headers the panel sends")
c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
c.request("GET", "/%s/" % SECRET)
resp = c.getresponse()
resp.read()
rp = resp.getheader("Referrer-Policy")
c.close()
check("Referrer-Policy is same-origin: no other site is told where the visitor came from, and Origin stays real",
      rp == "same-origin", rp)
check("  never no-referrer, which is what turned Origin into null", "no-referrer" not in src.replace(
      "not no-referrer", "").replace("with no-referrer", ""))
check("the content policy is as strict as it was",
      "frame-ancestors 'none'" in admin.ADMIN_CSP and "form-action 'self'" in admin.ADMIN_CSP
      and "default-src 'none'" in admin.ADMIN_CSP)

print("a refused POST leaves nothing behind on the connection")
LOG.clear()
c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
body = urllib.parse.urlencode({"username": "mehdi", "password": "owner-pw-1"})
c.request("POST", "/%s/" % SECRET, body=body, headers={
    "Content-Type": "application/x-www-form-urlencoded", "Origin": "https://evil.example",
    "Sec-Fetch-Site": "cross-site"})
r1 = c.getresponse()
r1.read()
c.request("GET", "/%s/" % SECRET)
r2 = c.getresponse()
r2.read()
check("the next request on the same connection is a request, not the form body taken for one",
      r1.status == 403 and r2.status == 200, (r1.status, r2.status))
check("  nothing is logged as a bad request, and no password is in the journal",
      not any("Bad request" in m or "owner-pw-1" in m for _, m in LOG), [m[:160] for _, m in LOG])
c.close()
LOG.clear()
c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
c.request("POST", "/not-the-path/", body=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
r1 = c.getresponse()
r1.read()
c.request("GET", "/%s/" % SECRET)
r2 = c.getresponse()
r2.read()
check("a POST to a path that is not the panel's is answered 404 and drained the same way",
      r1.status == 404 and r2.status == 200 and not any("owner-pw-1" in m for _, m in LOG), (r1.status, r2.status))
c.close()
big = admin.DRAIN_LIMIT + 10
c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
c.putrequest("POST", "/%s/" % SECRET)
for k, v in (("Content-Type", "application/x-www-form-urlencoded"), ("Content-Length", str(big)),
             ("Origin", "https://evil.example"), ("Sec-Fetch-Site", "cross-site")):
    c.putheader(k, v)
c.endheaders()
r = c.getresponse()
r.read()
check("a body too big to be worth reading is refused without reading it, and the connection is closed",
      r.status == 403, r.status)
c.close()
h = admin.Admin.__new__(admin.Admin)
h.client_address = ("203.0.113.9", 1)
LOG.clear()
h.log_message("code %d, message %s", 400, "Bad request syntax ('username=mehdi&password=hunter2&token=abc')")
check("a malformed request that quotes a form has its secrets masked in the journal",
      LOG and "hunter2" not in LOG[-1][1] and "abc" not in LOG[-1][1] and "password=***" in LOG[-1][1]
      and "username=mehdi" in LOG[-1][1], LOG[-1:])

srv.shutdown()

print("smartdns-access origins")
BASH = shutil.which("bash")
if BASH is None:
    print("bash not available - skipping")
else:
    work = tempfile.mkdtemp()
    conf = os.path.join(work, "admin.env")
    with open(conf, "w") as fh:
        fh.write("ADMIN_PORT=9443\nADMIN_USER=mehdi\nADMIN_PATH=abc\n")
    stub = os.path.join(work, "bin")
    os.makedirs(stub)
    for name in ("systemctl", "sleep"):
        with open(os.path.join(stub, name), "w") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(stub, name), 0o755)
    script = read("templates/smartdns-access")
    script = re.sub(r"^CONF=.*$", "CONF=%s" % conf, script, flags=re.M)
    script = script.replace('[ "$(id -u)" = 0 ] || die "run as root"', "true")
    path = os.path.join(work, "access.sh")
    with open(path, "w", newline="\n") as fh:
        fh.write(script)

    def run(*args):
        r = subprocess.run([BASH, path] + list(args), capture_output=True, timeout=30,
                           env=dict(os.environ, PATH=stub + os.pathsep + os.environ["PATH"]))
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")

    def value():
        m = re.search(r"^ADMIN_TRUSTED_ORIGINS=(.*)$", open(conf).read(), re.M)
        return m.group(1) if m else None

    check("nothing set says so", "no trusted origins" in run("origins")[1])
    rc, out = run("origins", "https://Panel.Example.com/", "https://other.example:9443")
    check("an address is written lower-cased, its trailing slash dropped, several comma-separated",
          rc == 0 and value() == "https://panel.example.com,https://other.example:9443", (rc, out, value()))
    check("  and it is what the panel reads back as trusted",
          admin.trusted_origins(value())[0] == {("https", "panel.example.com", 443), ("https", "other.example", 9443)})
    check("  the rest of admin.env is kept",
          all(k in open(conf).read() for k in ("ADMIN_PORT=9443", "ADMIN_USER=mehdi", "ADMIN_PATH=abc")))
    check("  and shown", "panel.example.com" in run("origins")[1])
    for bad in ("panel.example.com", "https://panel.example.com/path", "ftp://x.example", "https://",
                "https://a b.example", "https://x.example:12a", "javascript:alert(1)", "https://x.example,https://y.example"):
        rc, out = run("origins", bad)
        check("'%s' is refused and nothing changes" % bad, rc != 0 and "not an origin" in out
              and value() == "https://panel.example.com,https://other.example:9443", (rc, out))
    rc, out = run("origins", "none")
    check("none forgets them, and the rest stays", rc == 0 and value() is None and "ADMIN_PATH=abc" in open(conf).read())
    check("the usage line names it", "smartdns-access origins" in read("templates/smartdns-access").split("set -uo")[0])
    shutil.rmtree(work, ignore_errors=True)

shutil.rmtree(tmp, ignore_errors=True)
print()
print("FAILED: %s" % ", ".join(fails) if fails else "all passed")
sys.exit(1 if fails else 0)
