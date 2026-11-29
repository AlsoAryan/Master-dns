#!/usr/bin/env python3
"""0.1.6: BackPack 2.0.0 is the version the installer puts on a machine, and so the panel's.

What has to hold: the pin is v2.0.0 with a sha256 for each architecture; an upgrade never goes
under a tunnel BackPack 2 refuses (the udp and quic carriers of the direct tunnel, the old
[direct] one) - that machine keeps what it has, and is told why; a clean machine goes on to the
download and its hash check; the panel and the sync offer BackPack 2's carriers on a machine
that has it, and the old ones only on a machine still on 1.x; and what the panel could not read
is said, not silently dropped.
"""
import importlib.machinery
import importlib.util
import os
import re
import shutil
import subprocess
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


def load(path, name):
    spec = importlib.util.spec_from_loader(name, importlib.machinery.SourceFileLoader(
        name, os.path.join(ROOT, path)))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LOGIC = read("tools/installer-logic.sh")

print("the pin")
ver = re.search(r'^BACKPACK_VERSION="([^"]+)"', LOGIC, re.M).group(1)
sha = dict(re.findall(r'^BACKPACK_SHA_(\w+)="([0-9a-f]*)"', LOGIC, re.M))
check("is v2.0.0", ver == "v2.0.0", ver)
check("with a sha256 for amd64 and for arm64, 64 hex digits each, and not the same",
      set(sha) == {"amd64", "arm64"} and all(len(v) == 64 for v in sha.values()) and len(set(sha.values())) == 2, sha)
check("and not v1.8.5's", "e80c4da9bdcece9e7a82305e572fdfde9a395a68a985fdd835c1af8ff248b395" not in LOGIC)
check("fetched from the publisher's own release, by that version and the same archive names",
      "AminMGMT/BackPack/releases/download/$BACKPACK_VERSION/backpack_linux_$arch.tar.gz" in LOGIC)
check("the installer says it is 0.1.6 or later",
      tuple(map(int, re.search(r'^VERSION="(\d+)\.(\d+)\.(\d+)"', LOGIC, re.M).groups())) >= (0, 1, 6))
check("and the built installer carries the pin", 'BACKPACK_VERSION="v2.0.0"' in read("master-dns.sh"))

BASH = shutil.which("bash")
if BASH is None:
    print("bash not available - skipping the shell checks")
else:
    tmp = tempfile.mkdtemp()

    def function(name):
        m = re.search(r"^%s\(\) \{\n.*?^\}\n" % re.escape(name), LOGIC, re.S | re.M)
        return m.group(0) if m else ""

    names = ("backpack_scan_configs", "backpack_spec_removed", "install_backpack",
             "tunnel_transport_ok", "tunnel_transport_known")
    bodies = [function(n) for n in names]
    check("the guard's functions are all in the installer", all(bodies), [n for n, b in zip(names, bodies) if not b])
    tun = os.path.join(tmp, "tunnel")
    relay = os.path.join(tmp, "relay-tunnels")
    binp = os.path.join(tmp, "backpack")
    harness = os.path.join(tmp, "h.sh")
    head = (
        'set -u\ninfo() { echo "INFO $*"; }\nwarn() { echo "WARN $*"; }\nnote_file() { :; }\n'
        'B=""; N=""\nBACKPACK_VERSION="v2.0.0"\nBACKPACK_SHA_amd64="%s"\nBACKPACK_SHA_arm64="%s"\n'
        'BACKPACK_BIN="%s"\nTUNNEL_DIR="%s"\n'
        'TUNNEL_REVERSE_TRANSPORTS="stealth wss wssmux tcp tcpmux kcp pck quic ws wsmux xdi udp"\n'
        'TUNNEL_L3_TRANSPORTS="xdi pck sni"\nTUNNEL_L3_REMOVED_TRANSPORTS="udp quic"\n'
        'TUNNEL_DIRECT_TRANSPORTS="stealth wss tcp ws"\n'
        'uname() { echo x86_64; }\ncurl() { echo curl-was-called; return 22; }\n'
        % (sha["amd64"], sha["arm64"], binp, tun))
    with open(harness, "w", newline="\n", encoding="utf-8") as fh:
        fh.write(head)
        # the scan looks at the relay's per-exit directory too: point it at ours
        fh.write("\n".join(bodies).replace("/etc/smart-dns/relay-tunnels", relay) + "\n")
        fh.write('eval "$1"\n')

    def sh(code):
        r = subprocess.run([BASH, harness, code], capture_output=True, timeout=60)
        return (r.stdout + r.stderr).decode("utf-8", "replace").replace("\r\n", "\n").strip()

    def put(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="\n", encoding="utf-8") as fh:
            fh.write(text)

    def clear():
        shutil.rmtree(tun, ignore_errors=True)
        shutil.rmtree(relay, ignore_errors=True)

    def old_binary():
        put(binp, "#!/bin/sh\n")
        os.chmod(binp, 0o755)
        put(binp + ".version", "v1.8.5 e80c4da9\n")

    print("what the scan finds")
    clear()
    put(os.path.join(relay, "a", "tunnel.toml"), '[l3]\nmode = "dial"\ncarrier = "udp"\n')
    put(os.path.join(relay, "b", "tunnel.toml"), '[l3]\nmode = "dial"\ncarrier = "quic"\n')
    put(os.path.join(relay, "c", "tunnel.toml"), '[l3]\nmode = "dial"\n')
    put(os.path.join(relay, "d", "tunnel.toml"), '[l3]\ncarrier = "pck"   # kept\n[client]\ncarrier = "udp"\n')
    put(os.path.join(relay, "e", "tunnel.toml"), '[server]\nbind_addr = "0.0.0.0:1"\ntransport = "udp"\n')
    put(os.path.join(relay, "f", "tunnel.toml"), '[l3]\ncarrier = "xdi"\n')
    put(os.path.join(tun, "tunnel.toml"), '[direct]\nrole = "iran"\n')
    out = sh("backpack_scan_configs").splitlines()
    bad = {os.path.basename(os.path.dirname(l.split(" ", 1)[1])) for l in out if l.startswith("bad ")}
    pck = {os.path.basename(os.path.dirname(l.split(" ", 1)[1])) for l in out if l.startswith("pck ")}
    check("the udp and quic carriers, a missing carrier (which meant udp) and the old [direct] are refused",
          bad == {"a", "b", "c", "tunnel"}, out)
    check("direct PCK is named, so the other end can be told to update", pck == {"d"}, out)
    check("a reverse udp transport, xdi and a [client] table that says udp are none of that",
          not (bad | pck) & {"e", "f"})

    print("the upgrade")
    clear()
    old_binary()
    put(os.path.join(relay, "a", "tunnel.toml"), '[l3]\nmode = "dial"\ncarrier = "udp"\n')
    got = sh("install_backpack; echo rc=$?")
    check("a machine with a tunnel BackPack 2 would refuse keeps what it has, and says why",
          "rc=1" in got and "no longer has the udp and quic carriers" in got and "curl-was-called" not in got, got)
    check("  nothing is downloaded and the version file is as it was",
          open(binp + ".version").read().startswith("v1.8.5"))
    clear()
    put(os.path.join(relay, "a", "tunnel.toml"), '[l3]\nmode = "dial"\ncarrier = "xdi"\n')
    got = sh("install_backpack; echo rc=$?")
    check("a machine whose tunnels BackPack 2 carries goes on to the download",
          "curl-was-called" in got and "no longer has" not in got, got)
    clear()
    os.remove(binp); os.remove(binp + ".version")
    got = sh("TUNNEL=backpack; TUNNEL_DIRECTION=l3; TUNNEL_TRANSPORT=udp; install_backpack; echo rc=$?")
    check("so does a new tunnel asked for on a udp carrier: refused before anything is fetched",
          "rc=1" in got and "this run's own: l3, udp" in got and "curl-was-called" not in got, got)
    got = sh("TUNNEL=backpack; TUNNEL_DIRECTION=l3; TUNNEL_TRANSPORT=xdi; install_backpack; echo rc=$?")
    check("  and one on xdi is not", "curl-was-called" in got, got)
    got = sh("TUNNEL=backpack; TUNNEL_DIRECTION=reverse; TUNNEL_TRANSPORT=udp; install_backpack; echo rc=$?")
    check("  nor is a reverse tunnel on udp, which BackPack 2 still has", "curl-was-called" in got, got)
    put(binp + ".tgz", "not a tarball")
    check("an archive that is not the pinned one is refused, as before",
          "does not match the hash pinned" in sh("BACKPACK_TARBALL=%s; install_backpack; echo rc=$?" % (binp + ".tgz")))
    shutil.rmtree(tmp, ignore_errors=True)

print("the panel and the sync follow the BackPack on the machine")
admin = load("templates/smartdns-admin", "admin")
sync = load("templates/smartdns-sync", "sync")
for mod in (admin, sync):
    d = tempfile.mkdtemp()
    mod.BACKPACK_BIN = os.path.join(d, "backpack")
    mod.BACKPACK_VERSION_FILE = mod.BACKPACK_BIN + ".version"
    name = mod.__name__
    check("%s: nothing installed yet is BackPack 2 - what the installer puts there now" % name,
          mod.backpack_major() == 2 and mod.transports_for("l3") == ("xdi", "pck", "sni"))
    open(mod.BACKPACK_BIN, "w").close()
    check("%s: a binary with no version file is an old one" % name, mod.backpack_major() == 1)
    with open(mod.BACKPACK_VERSION_FILE, "w") as fh:
        fh.write("v1.8.5 abcdef\n")
    check("%s: v1.8.5 keeps the udp and quic carriers, so what it runs is not called unreadable" % name,
          mod.transports_for("l3") == ("xdi", "pck", "sni", "udp", "quic"))
    with open(mod.BACKPACK_VERSION_FILE, "w") as fh:
        fh.write("v2.0.0 abcdef\n")
    check("%s: v2.0.0 has xdi, pck and sni, and nothing else, in the layer-3 direct tunnel" % name,
          mod.transports_for("l3") == ("xdi", "pck", "sni"))
    check("%s: the other directions are unchanged" % name,
          mod.transports_for("reverse") == mod.TUNNEL_TRANSPORTS["reverse"] and "udp" in mod.transports_for("reverse")
          and mod.transports_for("direct") == ("stealth", "wss", "tcp", "ws") and mod.transports_for("x") == ())
    with open(mod.BACKPACK_VERSION_FILE, "w") as fh:
        fh.write("garbage\n")
    check("%s: an unreadable version file is the old one, not a crash" % name, mod.backpack_major() == 1)
    shutil.rmtree(d, ignore_errors=True)

d = tempfile.mkdtemp()
sync.BACKPACK_BIN = os.path.join(d, "backpack")
sync.BACKPACK_VERSION_FILE = sync.BACKPACK_BIN + ".version"
logged = []
sync.log = lambda level, msg: logged.append((level, msg))
raw = {"on": True, "direction": "l3", "transport": "udp", "port": 8477}
got = sync.clean_tunnel(raw)
check("sync: on BackPack 2 an l3 udp tunnel is left alone - not dropped - and the log says what to do about it",
      got is None and any(l == sync.WARN and "xdi, pck or sni" in m for l, m in logged), (got, logged))
check("  while an xdi one is read", sync.clean_tunnel({"on": True, "direction": "l3", "transport": "xdi", "port": 8477})
      == {"direction": "l3", "transport": "xdi", "port": 8477})
open(sync.BACKPACK_BIN, "w").close()
check("  and on a machine still on 1.x the udp one is read as it always was",
      sync.clean_tunnel(raw) == {"direction": "l3", "transport": "udp", "port": 8477})
shutil.rmtree(d, ignore_errors=True)

admin.BACKPACK_BIN = "/nonexistent/backpack"
admin.BACKPACK_VERSION_FILE = admin.BACKPACK_BIN + ".version"
check("admin: what is said when a carrier is picked that the direct tunnel has not",
      "xdi، pck و sni" in admin.transport_limit("l3") and "udp" not in admin.transport_limit("l3"))
check("  and the form's own text does not list carriers a machine on BackPack 2 does not have",
      "xdi، pck، sni، udp و quic" not in read("templates/smartdns-admin").split("L3_LIMIT_V1")[0])

print("the panel's look")
css = read("templates/smartdns-admin")
check("the backdrop, the sidebar glow and the logo stop moving on a phone",
      "@media (max-width:999px),(hover:none){body::before,.side::before,.brand .mark,.brand .name{animation:none}}" in css)
check("reduced motion also stops the smooth scroll, which it did not before",
      "html{scroll-behavior:auto!important}" in css)
check("a disabled button looks disabled", "button:disabled{opacity:.55;cursor:not-allowed}" in css)

print()
print("FAILED: %s" % ", ".join(fails) if fails else "all passed")
sys.exit(1 if fails else 0)
