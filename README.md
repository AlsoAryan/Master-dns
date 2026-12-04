<div align="center">

<img src="docs/banner.svg" alt="Master DNS" width="100%">

**Smart DNS for Iran that you can run, and sell, in an afternoon.**
One script, two servers, one control panel.

*[فارسی](README.fa.md)*

</div>

---

## What it is

People in Iran set **your Iran server** as the DNS of their phone, PC or console. For blocked
sites it answers with its own address, and the connection goes on, untouched, to **your server
abroad**, which reaches the service. Everything else loads the normal way. Nothing is decrypted
on the way: the Iran server reads only which site is asked for.

<p align="center"><img src="docs/architecture.svg" alt="Customer, Iran server, secure tunnel, abroad server, service" width="100%"></p>

It is a whole service, not just a proxy: customers with quotas and speed limits, plans and
receipts, a customer page, a Telegram bot and an API, all run from one panel.

<p align="center"><img src="docs/screenshots/home.png" alt="The dashboard" width="49%"> <img src="docs/screenshots/nodes.png" alt="The server map" width="49%"></p>

<details>
<summary><b>More of the panel</b> (the real thing, with invented customers)</summary>

| | |
|---|---|
| <img src="docs/screenshots/plans.png" alt="Plans"><br><sub>Plans, edited in a dialog</sub> | <img src="docs/screenshots/templates.png" alt="Templates"><br><sub>Templates: what each routes</sub> |
| <img src="docs/screenshots/settings.png" alt="Settings"><br><sub>Tunnel, and names carried from Iran</sub> | <img src="docs/screenshots/user-usage.png" alt="Usage"><br><sub>A customer's usage and forecast</sub> |
| <img src="docs/screenshots/api.png" alt="API"><br><sub>API keys and webhooks</sub> | <img src="docs/screenshots/home-dark.png" alt="Dark theme"><br><sub>The dark theme</sub> |

`python3 tools/make-screenshots.py` takes them again after the interface changes.

</details>

## Quick start

```sh
curl -fsSLO https://raw.githubusercontent.com/AlsoAryan/Master-dns/main/master-dns.sh
sudo bash master-dns.sh
```

1. **On the server abroad**, choose *Abroad server*. It ends by printing the control-panel link, your
   username and password, and a **connection code**.
2. **On the server in Iran**, choose *Iran server* and paste the connection code.
3. Give your customers the Iran server's IP address as their DNS. Manage everything from the panel.

It downloads first, not piped, on purpose: it asks questions, and it refuses to run if the file is cut short.

**Ports.** The control panel is on **9443** by default; if a firewall is in the way, open it. If you choose another
port, it must not be one already in use: 22 (ssh), 53 (DNS), 80 and 443 (the proxy), 8443 (the sync API the
Iran servers connect to), 8445 (the bot API), 8446 (the abroad server's own route to Google over IPv6), and on an
Iran server 3478 (STUN). The installer refuses those and says why.

| You choose | Where | What it does |
|---|---|---|
| **Abroad server** | a server abroad | The panel, the database, the way out. Install it first. |
| **Iran server** | a server in Iran | Answers DNS and serves the customer page. |
| **One server only** | one server abroad | All of it on one machine; for trying it out. |
| **Extra abroad server** | another server abroad | One more way out, added from the *Nodes* page. |

## What it does

- **Run it.** About 800 blocked domains and 150 games and platforms, kept in templates you tick.
  Several Iran servers and exits on one panel, each named, with health and a live map. Change the
  tunnel between them from the panel. Encrypted backups, alerts, one-button upgrades.
- **Sell it.** Plans, receipts, discount codes, a free trial, a wallet, invitation links, extra
  devices, and resellers with their own plans and bot. Customers get a panel in Persian or English.
- **Watch it.** Per-customer traffic by the hour and day, quota forecasts, busy hours of the day,
  and two API reports for your own bot: traffic, and whether every server is up.
- **Keep games working.** Names a network chokes are carried from Iran itself; names a game needs
  direct are kept direct. See [when a game will not start](docs/troubleshooting.md).

## Latest: 0.2.0

- **Warzone stuck on "Applying Update".** An update reaches a PC or an Xbox from Microsoft's game delivery (`dl.delivery.mp.microsoft.com`) or Blizzard's patch CDN (`level3`, `edge`, `dist`, `llnw` and `cdn.blizzard.com`), over plain HTTP with range requests, and the exit answered port 80 for those names with a redirect to https, which these downloaders do not follow. The exit now forwards those names on port 80, as it does for the consoles' hosts and Call of Duty's texture CDN, and only those names: the sync's and the admin panel's diagnose ask the same set. Nothing else of `microsoft.com` or `blizzard.com` is carried on 80.
- **Limits.** This follows how those downloaders work and was not reproduced from Iran. If a game still stops on "Applying Update", run `sudo smartdns-watch` on the relay while it applies and send the last name it asked.
- **War Thunder.** Looked at, no change: its game names and ports are the 0.1.9 ones. If loading is slow, `sudo smartdns-watch` lists the names that sent the game to a port the relay does not carry, each with its `smartdns bypass` command.

## Before: 0.1.9

- **War Thunder and War Thunder Mobile.** All of `gaijin.net`, `gaijinent.com`, `warthunder.com` and `wtmobile.com` was routed, so the game's own servers - the gates (`mgate-*`) and chat - resolved to a relay that carries only ports 80 and 443, and the sign-in worked while the load stopped. Gaijin's list has TCP 5222 (chat), 7800-7802 and 7850-7854 (the gates) and UDP 20000-30000 for the game. Those names now resolve directly from a new locked group, `bypass/gaijin`, like EA's and Call of Duty's: Mobile's `mgate-wtm-01` to `03`, the PC's `mgate-01` and `mgate-02` (TCP 7853 seen), four more gates and the `chat-lw-nl-02` to `04` chat servers. They are exact names, never the zone: the site, the sign-in and the API stay routed. Every template bypasses them and none can tick them off. The notes of both games no longer guess at ports.
- **Limits.** The names come from public lists (Netify, community firewall notes), and Mobile's exact port was not tested from Iran. Gaijin adds gates: while the game loads, run `sudo smartdns-watch` on the relay and add a new name with `smartdns bypass`. The sign-in is seen from the exit's address and the game from Iran's; if a sign-in is still refused and no such name is left, that is the place to look.
- **Checking.** `tools/test-war-thunder.py`, and the audit refuses any of these names being routed.

## Before that: 0.1.8

- **Call of Duty texture streaming (issue #35).** The game fetches its on-demand skins and calling cards over plain HTTP from `cod-assets.cdn.callofduty.com`, and the exit's port 80 answered that with a redirect to https, which a console does not follow: skins and calling cards stayed blank on PS5. The exit now carries `cdn.callofduty.com` on port 80 like the consoles' download hosts (the same names in the exit's nginx and in the sync's and the admin panel's diagnose), and only that zone, not the rest of `callofduty.com`. Demonware's `objectstore-publishers-rex.prod.demonware.net`, which Google's edge refuses an Iranian address, is now routed with the other four HTTPS names of the Call of Duty group.
- **Game names in the usage reports (issue #34).** Usage was counted per catalogue service, and most services are a publisher's or a console's (`blizzard/main` is Call of Duty's, Diablo's and Overwatch's alike). It is now kept per catalogue group (`service/group`, the list's own name; still no host name stored), and what it is called is made when it is read from `games.json`: a group that exactly one entry needs is that game's or that platform's, any other is the group, an operator's own group is called what they called it. Adding a game renames its traffic with nothing edited by hand. The customer's page, the admin report and the admin home page use the names; each entry of the report also has a `kind` (`game`, `platform`, `group`, `service`, `other`). What was recorded before still reads, as the service. Who sees it is unchanged: a few customers' totals are still not given. Counter-Strike 2 and Dota 2, which the issue suggested, were already in `games.json`.
- **Checking.** `tools/test-usage-games.py` and a new section of `tools/test-cod.py`; the checks were put back to failing to be sure they catch it.

## Earlier: 0.1.7

- **Admin sign-in refused as "from another site".** The panel sent `Referrer-Policy: no-referrer`, and a browser then puts `Origin: null` on even the panel's own forms; the check read that as foreign. It is now `same-origin` (no other site still learns where a visitor came from), and the check follows the standard order: `Sec-Fetch-Site` first (a page cannot set it; `same-origin` and `none` are ours, `same-site` and `cross-site` are not), then `Origin` against `Host` for a browser too old to send it, and a request with neither is no browser and no forgery. Cross-site, sibling subdomains and a sandboxed `null` origin are still refused, and the check still runs before the session.
- **Reverse proxy.** A current browser signs in behind any proxy, whatever Host it rewrites to. For an old browser behind a proxy that rewrites Host, either pass it through (`proxy_set_header Host $http_host;`) or name the public address: `smartdns-access origins https://panel.example.com` (`none` forgets it). `X-Forwarded-Host`, `Forwarded` and the rest are never believed.
- **A refused POST no longer leaks its form.** The body of a POST answered before it was read stayed on the kept-alive connection and was taken for the next request: a `400 Bad request syntax ('username=...&password=...')` in the journal and on the Logs page. The body is now drained (or the connection closed if it is huge), and a malformed request quoted in the journal has secret fields masked.
- **Checking.** `tools/test-csrf-origin.py`; each of these was checked to fail when the bug is put back.

## Earlier: 0.1.6

- **BackPack 2.0.0.** It is the version the installer puts on a machine now, and so the version the admin panel uses (pinned by sha256, as before). Reverse tunnels, the suggested `stealth` one included, are unchanged on the wire and work with BackPack 1.x at the other end.
- **What 2.0.0 took out.** The `udp` and `quic` carriers of the direct tunnel and the old `[direct]` tunnel. A machine that has one keeps the BackPack it has and is told why; the panel and the sync no longer offer them on a machine with BackPack 2, and leave an existing one alone rather than drop it. Direct PCK is a new engine with a new wire: both servers must be on BackPack 2.
- **Panel.** The backdrop, sidebar glow and logo stop animating on phones, reduced motion now stops smooth scrolling too, disabled buttons look disabled, and opened sections fade in.
- **Checking.** `tools/test-backpack-2.py`. The pinned hashes come from the release's published checksums as reported by another project; compare them with `sha256sum` on the archives before you publish.

## Earlier still: 0.1.5

- **Games.** Free Fire and Call of Duty: Mobile. Free Fire is off until chosen, like PUBG Mobile (its names are on 443 only; the game and its voice are not); Call of Duty: Mobile has a group of its own under Activision that joins the templates already routing Activision.
- **AI.** Kimi, Qwen, Manus and Kling, each with its own sites, CDN and API names.
- **Microsoft.** A *Microsoft 365* service with groups for the shared sign-in, Teams and Skype, OneDrive and SharePoint, and Outlook and Hotmail; Xbox gains its Microsoft-account sign-in and PlayFab. Microsoft's mail protocols (IMAP, POP, SMTP) are not on 443, so they stay direct in a locked group, like EA's game servers.
- **Checking.** `tools/test-catalogue-0-1-5.py` covers all of it. The names come from public lists and were not tested from Iran: run `sudo smartdns-watch` on a relay while a game or an app signs in.

## Older: 0.1.4

- **DNS speed.** The resolver asks every public resolver at once and takes the first answer, allows 1000 queries in flight instead of 150, keeps any answer at least a minute, and, where dnsmasq is 2.89 or newer, serves an expired answer at once while it fetches a fresh one.
- **Packet loss.** A registered customer's address may send 800 DNS queries a second instead of 40, so a mobile operator's shared address no longer loses names; nginx asks for TCP keepalives on both sides of every stream port, so a connection a mobile NAT would forget is kept or noticed; the kernel retries thin streams (games, chat) at an even pace and probes idle connections after a minute.
- **Checking the catalogue.** `python3 tools/audit-catalogue.py` reads the services, games and bypass rules offline and reports bad names, games that need a missing group, and names that must never be routed (EA, Demonware, PlayStation STUN, Rockstar sign-in).

## Oldest: 0.1.3

- **Mobile data.** Answers carry a one-minute TTL instead of zero and never exceed 1232 bytes, so a phone neither asks again for every connection nor loses fragmented replies. On Irancell, MCI (Hamrah-e Avval) and Rightel, where the address changes by itself, a customer may register three times as many new addresses a day (or a number you set).
- **Phones.** The customer page and the admin panel no longer spill sideways on a narrow screen; the screenshot script now fails if any page is wider than a phone.
- **Catalogue.** Claude's own domain (`claude.com`), more AI, two groups for image/video/voice AI and for AI app builders, a few hosting names, and Counter-Strike 2 and Dota 2 as games.

Earlier: 0.1.2 fixed the PS5 NAT test and GTA Online login and added stranded-port detection to `smartdns-watch`; 0.1.1 added the traffic and status API reports; 0.1.0 added names carried from the Iran server.

## More

- [docs/troubleshooting.md](docs/troubleshooting.md): a game loads and stops, or its login fails. What each reported case was, and what is already done.
- [docs/commands.md](docs/commands.md): every command on the servers, and the kernel settings the install makes.
- [docs/bot-api.md](docs/bot-api.md): the API for a sales or monitoring bot (Persian).

```sh
curl -s -H "Authorization: Bearer $KEY" "https://PANEL/api/v1/admin/traffic?days=7"   # how much, when, who, for what
curl -s -H "Authorization: Bearer $KEY" https://PANEL/api/v1/admin/status                # is every server up?
```

## Build and test

`master-dns.sh` is generated: the logic is in `tools/installer-logic.sh`, the configs in `templates/`, `common/` and `domains/`.

```sh
python3 tools/build-installer.py   # rewrites master-dns.sh
bash -n master-dns.sh              # it stays valid bash
for t in tools/test-*.py; do python3 "$t"; done
```

## Known limits

- Only download is shaped, not upload.
- A relay without a certificate has no customer panel; it will not serve a password page over plain HTTP. Give it a domain.
- Sign-up alone gives no traffic; the account needs a plan.
- Traffic costs double: a customer's gigabyte is about two on the relay and two on the exit.

## Credits

- **[BackPack](https://github.com/AminMGMT/BackPack)**, by **Amin Mohammadi**
  ([@AminMGMT](https://github.com/AminMGMT)), carries the optional tunnel
  between the relay and the exit. It is his work, released under the AGPL-3.0:
  this project only downloads his own unmodified releases, checks them against
  a pinned hash, and runs them. Thank you, Amin.
- **[Vazirmatn](https://github.com/rastikerdar/vazirmatn)**, by **Saber Rastikerdar**,
  is the font of both panels. It is released under the SIL Open Font License 1.1
  and travels inside the installer with its licence. With thanks to him and the
  Vazirmatn project.
- **[Poppins](https://github.com/itfoundry/Poppins)**, by the Poppins Project Authors,
  sets the Latin letters and numerals in both panels; a small subset is embedded in
  the pages. It is released under the SIL Open Font License 1.1, and its licence is
  in `common/fonts/Poppins-OFL.txt`.
- The operator shown for each customer in the admin panel comes from
  [RIPEstat](https://stat.ripe.net/), RIPE NCC's public routing data.
- The services' logos on a template's page are from **[Simple Icons](https://simpleicons.org/)**
  (CC0), and the plain icons for rows that are no brand from **[Lucide](https://lucide.dev/)**
  (ISC). Each logo is its owner's trademark.
- **[HyperDNS](https://github.com/IzumiRain/HyperDNS)**, by **Rain**
  ([@IzumiRain](https://github.com/IzumiRain)), a standalone smart DNS written in Go
  and released under the AGPL-3.0. Reading it showed us what was
  missing here, and several features began as its ideas: DNS over HTTPS and over
  TLS, with the customer usage dashboard and the choice of public resolvers planned
  beside them (0.7.0); the sealed, encrypted receipts (0.7.2); the DNS report that
  says which rule each name met (0.7.3); an answer that says the resolver failed,
  rather than silence (0.7.4); blocked domains and the single-server install (0.8.0);
  the services' logos, and groups of your own domains with an icon (0.9.10).
  None of its code was used - each was written here, in Python, for this
  design - but the ideas were theirs first. Thank you, Rain.
- The installer's check of whose name an exit's address is registered in asks the
  regional internet registries' public RDAP service, through [rdap.org](https://rdap.org/).
- The exit's nginx configuration started from
  [rohammosalli/smart-dns](https://github.com/rohammosalli/smart-dns).

## Licence

MIT, see [LICENSE](LICENSE). The copyright notices of the work this project grew
from stay in the licence file.
