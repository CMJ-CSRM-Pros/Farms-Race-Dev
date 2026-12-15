# Farms Race — Web Edition

**Version 8.9** · Browser-based strategy board game · Local and remote multiplayer

Farms Race Web Edition is a digital adaptation of the Farms Race tabletop game. Lead an animal faction in a battle for control of the countryside: gather resources, expand your territory, build barns and armories, deploy herds, use spies and mutations, and race to 10 victory points.

The project began as a Python desktop prototype and evolved into a browser-based multiplayer game with an authoritative Python backend, an HTML/CSS/JavaScript interface, and optional public hosting through Cloudflare. Players need only a modern web browser; the host runs the game server.

> **Project status:** Playable private-match prototype. V8.9 adds configurable turn order, building on the earlier map generator, corner-selection draft, combat reports, mobile controls, and automatic tunnel recovery. This is not an official release or an exact implementation of every tabletop rule.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation and upgrading](#installation-and-upgrading)
- [Quick start: LAN hosting](#quick-start-lan-hosting)
- [Public hosting with Cloudflare](#public-hosting-with-cloudflare)
- [How to play](#how-to-play)
- [Game mechanics](#game-mechanics)
- [Networking architecture](#networking-architecture)
- [Configuration and launch options](#configuration-and-launch-options)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [Development and testing](#development-and-testing)
- [Release history](#release-history)
- [Limitations and roadmap](#limitations-and-roadmap)
- [Security, attribution and licensing](#security-attribution-and-licensing)

## Features

| Category | Capabilities |
| --- | --- |
| Multiplayer | Four playable factions, 1–4 human players, AI-controlled vacant factions, spectators, host controls, shared match state |
| Pre-game setup | Synchronized randomized map preview, repeated map generation, dice-based starting corner selection, three configurable turn-order modes |
| Strategy | 25-region hex board, five resource types, construction, recruitment, movement, healing, trade with the supply, victory points |
| Combat | Repeated dice exchanges, visual damage allocation, both sides' continue/retreat choices, casualties, armory bonuses, nuclear attacks and reactions |
| Cards | 11 base mutation types, 11 distinct spy card types, private hands, card-specific targeting and reaction windows |
| Interface | Animal portraits and terrain artwork, board zoom and panning, region inspection, resource displays, turn tracker, field manual, mobile-friendly quantity dropdowns |
| Networking | LAN play, password-protected HTTPS remote play, permanent Cloudflare Pages address, backend health checks, automatic tunnel replacement, session recovery |
| Dependencies | Python standard library for the game server, no required pip packages or JavaScript framework; optional cloudflared and Wrangler for public hosting |

## Requirements

| Component | Requirement |
| --- | --- |
| Hosting computer | Python 3.10 or newer; Windows is the primary launcher target, with shell launchers for Linux/macOS |
| Player devices | Modern browser with JavaScript and cookies enabled (Chrome, Edge, Firefox or another compatible browser) |
| LAN hosting | Devices on a reachable private network; TCP port 8080 by default; no internet required |
| Remote hosting | Internet connection and official `cloudflared` executable on the host |
| Permanent Pages hosting | Cloudflare account, Pages project, Node.js LTS and authenticated Wrangler CLI |
| Development tests | Python; Node.js for the Worker integration test and optional JavaScript syntax checks |

No Python, Node.js, cloudflared, game download, or account registration is required on guest devices. All game artwork is bundled locally; LAN play does not depend on a CDN.

## Installation and upgrading

### Fresh installation

1. Extract a complete Farms Race Web Edition release into its own directory.
2. Install Python from <https://www.python.org/downloads/> if needed. On Windows, enable the Python launcher or add Python to PATH.
3. Keep `server.py`, `engine.py`, the remaining Python modules, launch scripts and `web/` directory together.
4. For V8.9, apply the V8.7, V8.8 and V8.9 overwrite patches in that order to a complete V8.6 installation, unless you already have a consolidated V8.9 build.
5. Choose LAN or public hosting using the instructions below.

### Upgrade from V8.8 to V8.9

Stop the existing host, back up the game folder, and extract `Farms_Race_V8_9_Overwrite_Patch.zip` into it. Overwrite these five files while keeping their paths intact:

```text
engine.py
server.py
web/app.js
web/style.css
web/index.html
```

The patch is not a standalone game. Keep the existing art, launcher scripts, Cloudflare helper modules and other files. Check the [V8.9 proxy compatibility note](#v89-turn-order-setting-fails-on-the-permanent-site) before using the new turn-order modes remotely. Restart the server and, for Pages hosting, wait for a new deployment to be verified. Refresh the browser once to load the updated client.

> Match progress is held in memory. Stopping the server to upgrade ends the current match. Copy any desired logs and custom configuration before replacing files. Environment-variable configuration is preferable to editing hardcoded defaults.

## Quick start: LAN hosting

1. Double-click `START_HOST.bat` on Windows, or run `sh START_HOST.sh` on Linux/macOS.
2. Keep the console open. It lists the recommended local network address and a private host recovery code.
3. On the host computer, open <http://127.0.0.1:8080/> if the browser does not open automatically.
4. Enter a display name and claim a faction. In LAN mode, the first local session can become the host; the recovery code can also be used to claim host controls.
5. Share the recommended LAN URL (for example, `http://192.168.1.42:8080/`) with other players on the same network. Substitute the actual address shown by the host.
6. Configure the map and turn order, then select **Start match**. Unclaimed factions become AI opponents.

Use `HOST_GAME.bat` for a menu offering LAN or remote HTTPS hosting. Do not open `web/index.html` directly: it requires the game API. Do not share `127.0.0.1` with another device, since that address refers to the device itself.

To require a password on a trusted LAN, launch manually:

```powershell
py -3 server.py --mode lan --password --port 8080
```

Plain HTTP LAN hosting is intended only for trusted private networks. Do not forward that port directly to the public internet.

## Public hosting with Cloudflare

The recommended remote mode hosts the frontend on Cloudflare Pages and forwards gameplay requests through an HTTPS Quick Tunnel to the local Python server. No inbound router port forwarding or static public IP is necessary, including on networks using CGNAT.

### 1. Install the hosting tools

Download the correct official cloudflared executable for the host operating system from <https://developers.cloudflare.com/tunnel/downloads/>. On Windows, rename it `cloudflared.exe` and place it beside `server.py`, or install it on PATH.

Install Node.js LTS from <https://nodejs.org/en/download> and open PowerShell:

```powershell
node --version
npm.cmd install -g wrangler
wrangler.cmd --version
wrangler.cmd login
wrangler.cmd whoami
```

Wrangler is needed to publish the permanent Pages website, not to run the Python game engine itself. On Linux/macOS, use `npm` and `wrangler` in place of the Windows `.cmd` commands.

### 2. Create or select a Pages project

Sign in at <https://dash.cloudflare.com/>. If a suitable Direct Upload Pages project already exists, reuse it; do not create another unnecessarily. Otherwise, create one with Wrangler:

```powershell
wrangler.cmd pages project create brendan-sandbox-a --production-branch main
wrangler.cmd pages project list
```

The V8.9 default configuration is:

| Setting | Default |
| --- | --- |
| Pages project | `brendan-sandbox-a` |
| Public site | `https://brendan-sandbox-a.pages.dev/` |
| Production branch | `main` |
| Local tunnel origin | `http://127.0.0.1:8080/` |

The Pages project name and assigned `pages.dev` hostname are separate values. Cloudflare may assign a different hostname. Check the dashboard and use your actual project and URL. If distributing this project to other hosts, they should configure their own Pages project rather than deploy to the example above.

To change the configuration without editing the source, use PowerShell:

```powershell
$env:FARMS_PAGES_PROJECT = "brendan-sandbox-a"
$env:FARMS_PAGES_URL = "https://brendan-sandbox-a.pages.dev/"
```

These values apply to the current shell and child processes. To persist them for future Windows sessions:

```powershell
setx FARMS_PAGES_PROJECT "brendan-sandbox-a"
setx FARMS_PAGES_URL "https://brendan-sandbox-a.pages.dev/"
```

Open a new terminal after using `setx`. The two source locations for defaults are `server.py` and `pages_proxy.py`. The production branch is specified in `pages_proxy.py`.

### 3. Publish the offline-ready frontend (optional)

If migrating from an old redirect-based deployment or setting up a placeholder interface before hosting, run `PUBLISH_OFFLINE_PAGE.bat` and confirm `YES`. This publishes the game interface with no active backend. It does not launch the Python server.

Do not run it during an active match: it replaces the production Pages deployment. Do not add an `_redirects` file for V8.6 or later. The permanent URL now uses a reverse proxy rather than a browser redirect.

### 4. Start public hosting

1. Run `START_REMOTE.bat` (Linux/macOS: `sh START_REMOTE.sh`).
2. Enter and confirm a unique room password of 10–128 characters, or press Enter to generate one.
3. Wait for `Tunnel reachable` and `Permanent invite verified` in the host console. The launcher opens the permanent website after a successful verification unless automatic browser opening is disabled.
4. Join with your name, room password and the **private host recovery code** printed in the console. Claim a faction.
5. Give guests the permanent HTTPS URL and room password privately. Guests leave the host-only code field blank.
6. Keep your computer awake, connected to the internet, and the hosting console open.

The game generates a random `trycloudflare.com` address behind the scenes. Players using the permanent Pages URL do not need to see or bookmark it. If Pages deployment fails, the console may provide the temporary tunnel URL as a fallback; this uses a separate browser-cookie origin.

Use `START_REMOTE_HTTP2.bat` if the normal tunnel encounters persistent QUIC/UDP connection problems. For details on reconnecting, see [Troubleshooting](#troubleshooting).

### Hosting costs

The default approach is designed for private matches within Cloudflare's free-tier limits. A purchased domain is not required for the `pages.dev` + Quick Tunnel configuration. Pages Function calls consume Workers request quota; replacing the tunnel consumes a new Pages deployment. Static client files bypass the API Worker.

At the current two-second active-match polling interval, four active browsers generate approximately 7,200 state polls per hour, before actions and diagnostics. Additional players, spectators or tabs increase usage. Refer to the current provider documentation for quotas, deployment limits and billing terms rather than assuming unlimited hosting:

- [Cloudflare Workers limits](https://developers.cloudflare.com/workers/platform/limits/)
- [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/)
- [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

## How to play

### Objective and factions

Be the first faction to reach **10 victory points (VP)**. The four factions are Cows (red), Sheep (white), Pigs (pink), and Chickens (yellow). Mutations are randomly assigned at match setup, independently of faction selection. The engine supports one to four human-controlled factions; AI fills remaining slots. Unclaimed or late-joining users can spectate.

### Lobby and map generation

Join the room, claim an available animal faction, and wait for the host. Default rules use the default map shape, fixed faction turn order, one mutation per faction, active battle timeouts, Normal AI, and no player-to-player trading. The host can enable **Advanced game setup** to change the map, turn order, battle response timing, mutations, AI difficulty, and player trading. Disabling it resets these options and generates a new default-shape map. Every board has 25 hex regions, five of each resource type. All connected players see the selected preview, and the exact selected terrain arrangement is used in the match. Hidden defenders and mutations are assigned separately.

AI difficulty applies to all AI factions, including takeovers. Normal preserves the existing tactical scoring; Easy chooses randomly among available moves and attacks; Hard commits larger forces and avoids attacks against stronger estimated defenses. These levels change tactical decisions, not dice or resources.

When enabled, off-turn factions may offer arbitrary positive resource bundles to another off-turn faction or publicly. Public recipients can decline individually or make private counteroffers without closing the original offer; accepting any offer closes the negotiation. Pending offers pause turn progression, but the active player can still trade with the supply. AI factions initiate and respond to trades, evaluating resources and strategic needs according to difficulty.

### Starting corner draft

After the host selects **Start match**, each faction rolls a six-sided die. Lowest roll chooses an available corner first. Higher rolls choose afterward; tied factions reroll only against the other factions with the same roll history. AI-controlled factions roll and choose automatically. The first gameplay round begins when all four corners have been assigned.

Each faction starts with a barn and two healthy herds by default. Blue-Blooded starts with an armory and three herds instead. Adorable and Insecure have additional starting effects. Later first-round positions receive starting resource compensation (one resource for the third position, two for the fourth).

### Turn-order settings (V8.9)

With Advanced game setup enabled, the host selects the mode before setup begins. All modes use the same initial dice-based corner draft.

| Mode | First round | Following rounds |
| --- | --- | --- |
| Default (`default`) | Cows → Sheep → Pigs → Chickens | Same fixed order |
| Beginning dice roll (`initial`) | Lowest initial roll first, ties resolved by rerolls | Same dice-determined order for the entire match |
| Reroll every round (`each_round`) | Initial corner-draft order | New initiative rolls after all four factions have acted |

The turn-order tracker displays the current and upcoming factions. In reroll mode, everyone completes exactly one turn before the next initiative phase. Normal actions pause during initiative; AI rolls automatically, and only tied factions reroll.

### Turn sequence

| Phase | What to do |
| --- | --- |
| Preparation | Recruit one healthy herd at each owned building, subject to the supply cap. Flying may redistribute after preparation. |
| Actions | Move or attack with eligible herds, heal injured herds, build, trade with the supply, use spies or launch nukes when allowed. |
| Production | Roll two resource dice. Every faction receives resources from controlled matching regions. Resolve any Wild results or mutation reactions. |
| Discard | Finish eligible construction, trade or spy actions; discard down to seven resource cards and end the turn. |

Pending combat, nuclear and spy reactions must be resolved before normal play proceeds. Follow the in-game status prompts and field manual for available actions.

### Moving and attacking

Select a movement action, choose a source region, choose a highlighted adjacent target, and select the number of eligible herds from the dropdown. A group of four unused herds can split into a group of three and a group of one going to different destinations during the same turn. Already-used herds cannot move again. The server checks the remaining unused herd count and other attack restrictions.

Battle Round Results shows the target and attack origins in their board positions, separately from each herd and human involved. White hearts mark healthy herds. Each human player selects and applies incoming damage, with an indicator showing allocated and remaining damage; zero damage resolves automatically. If both sides survive, each chooses **Continue battle** or **Retreat** when an adjacent owned property is available. Retreating players distribute their surviving herds among adjacent owned properties, without restoring unused actions. If both retreat, the attacker retreats and the defender remains. Humans cannot retreat; allied Adorable humans left behind continue fighting. Otherwise a defender retreat allows normal conquest. AI opponents make their own decisions.

A region remains controlled while the faction has a herd or building there. A starting barn or armory therefore retains ownership even after all herds leave. Allied Adorable humans are visually distinguished from neutral hidden human defenders. Starting corners show their ownership indicators rather than being treated as permanently protected territory.

### Host controls and recovery

The host can return to the lobby, randomize the map before a new match, configure the turn order, and transfer a disconnected player's faction to AI. Transferring to AI is permanent for the current match. A browser refresh on the same origin normally restores the player's existing session. Use **Reconnect code** to save a private player recovery code before playing; it can restore access when cookies are unavailable, while the same server process remains alive. The separate host recovery code grants host privileges and must not be shared with guests.

## Game mechanics

### Resources and construction

| Terrain | Resource |
| --- | --- |
| Fields | Wheat |
| Forest | Wood |
| Hills | Brick |
| Weapons Factory | Weapons |
| Power Plant | Plutonium |

| Purchase | Standard cost |
| --- | --- |
| Barn | 1 Wheat + 1 Wood + 1 Brick + 1 Plutonium |
| Armory (upgrades a barn) | 3 Weapons + 2 Plutonium |
| Spy card | 1 Wheat + 1 Wood |
| Nuke | 1 Weapons + 1 Plutonium + 1 Brick |
| Supply trade | 3 identical resources for 1 different resource |

Mutations can modify payment or trade rules. Each faction has a maximum of 12 herds, three barns and two armories. The ordinary resource hand limit is seven at the end of the turn. The shared nuke supply is 16. Armories provide two VP, barns one VP; spy VP cards, VP tokens and the Nukiest bonus contribute to the total as implemented by the engine.

### Mutation cards

| Mutation | Implemented effect (summary) |
| --- | --- |
| Adorable | Humans join peacefully and defend controlled regions. |
| Blue-Blooded | Start with an armory and three herds. |
| Deranged | Pay any resource combination totaling one more than the standard recipe. |
| Flying | Redistribute between controlled regions after preparation without consuming normal movement. |
| Hyper-Intelligent | Use standard recipes or four matching resources; trade at 2:1. |
| Insecure | Start with Plutonium; matching production dice can trigger a free adjacent nuke. |
| Lucky | Choose production results; benefit from opponents' Wild rolls. |
| Radioactive | Immune to nukes; may exchange Hacking for another spy. |
| Regenerative | Heal involved herds during combat exchanges according to the reaction rules; may exchange Field Hospital. |
| Parasitic | Collect production from adjacent rival regions as well as owned regions. |
| Zombie | Own combat casualties retreat at one HP where a legal retreat is available; does not apply to nukes. |

### Spy cards

| Spy | Implemented effect (summary) |
| --- | --- |
| Blackmail | Privately inspect an eligible higher-scoring rival's resources and take up to three selected cards. |
| Double Agent | Take up to two randomly selected resources from each eligible higher-scoring rival. |
| Field Hospital | Heal friendly injured herds, except those in regions nuked that turn; available in certain combat reactions. |
| Hacking | React to block an incoming ordinary or Pocket Nuke. |
| Pocket Nuke | Target an adjacent region for two total damage allocated by the defender; no Nuke token awarded. |
| Propaganda | Take one resource of a selected type from each opponent who has it. |
| Thievery | Gain three of a chosen resource. |
| Capitalism VP | Reveal for one VP. |
| Carnivorous VP | Reveal for one VP. |
| Domestication VP | Reveal for one VP. |
| Plumbing VP | Reveal for one VP. |

There are 24 cards in the digital Spy deck, including the four unique VP cards. Non-VP spies cannot normally be played on the turn they are purchased; VP cards may be revealed immediately. See the in-game field manual and `engine.py` for exact implementation details. `CARD_AUDIT.md` is a historical V8.3 reference; its single-exchange combat limitation was superseded by V8.8.

## Networking architecture

### Current hybrid model

```mermaid
flowchart TD
    P[Players' browsers] <-->|HTTPS| C[Cloudflare Pages: permanent website]
    C --> A[Static HTML, CSS, JavaScript and artwork]
    C <-->|Game API only| W[Pages Worker reverse proxy]
    W <-->|HTTPS| T[Current Quick Tunnel endpoint]
    T <-->|Outbound encrypted tunnel| F[cloudflared on hosting PC]
    F <-->|Loopback HTTP: port 8080| S[Python server]
    S <--> E[Authoritative game engine]
    E <--> M[In-memory match and player sessions]
```

For LAN hosting, browsers connect directly to the Python server over the private network; no Cloudflare components are required.

The public frontend is hosted online, but the Python backend is not. The Pages Worker forwards allowlisted game API requests to the current Quick Tunnel. `cloudflared` relays them to the local loopback server. The Python engine is responsible for rules, dice, AI, resources, battles, authentication and all authoritative match state. Browser JavaScript renders server snapshots and submits requested actions; it cannot directly change the authoritative game state. Opponents' hidden hands and unrevealed human counts are not exposed in ordinary snapshots.

### API synchronization

- The permanent site polls `/api/state` every two seconds during active matches, four seconds in the lobby, and ten seconds in background tabs. Direct/LAN clients normally poll every 750 ms. Failed polls back off to a maximum scheduled delay of 15 seconds, plus request time.
- State revisions prevent stale actions from being accepted. Server-side locks serialize shared game updates. Pending action POSTs are not automatically replayed following a network interruption.
- The remote server uses HTTPS-origin checks and secure session cookies. The permanent site keeps cookies on its own hostname, so changing the underlying tunnel does not normally require a new login.
- The generated Pages deployment includes only static client files, PNG assets, a fixed-upstream `_worker.js`, `_routes.json` and security headers. The host's Python files, password, host code and credentials are not uploaded.

### Tunnel recovery

The tunnel supervisor starts cloudflared, waits for the public health endpoint to respond, and then publishes the new API destination. The public endpoint is given approximately 150 seconds to become healthy after URL discovery. After startup, health checks run periodically; four consecutive failed checks or connector exit trigger replacement. Retry delays increase up to 60 seconds, and failed Pages publication is retried. The supervisor retains the running Python game and sessions during tunnel failures. Windows hosting requests idle-sleep prevention unless disabled.

The permanent interface can remain available during an outage, show a reconnecting notice, and retry requests until the backend is reachable. This is not a persistent cloud game server: a Python crash, power loss, intentional shutdown or host restart still loses the in-memory match. Quick Tunnels are development/test services with no guaranteed uptime.

### Future fully cloud-hosted model

A possible future version would retain Pages for the frontend and migrate the authoritative engine to Cloudflare Workers and SQLite-backed Durable Objects, with one stateful object per room. WebSockets could replace periodic polling, and durable storage could support saved matches and session restoration. This would remove the need for a personal host PC and temporary tunnels. It is a proposed architecture, not a feature of V8.9; porting the existing Python engine, authentication and AI would require substantial implementation and testing. Free-tier feasibility would depend on actual traffic and provider limits.

## Configuration and launch options

| Script | Purpose |
| --- | --- |
| `HOST_GAME.bat` | Choose LAN or remote hosting |
| `START_HOST.bat` / `START_HOST.sh` | Local network host |
| `START_REMOTE.bat` / `START_REMOTE.sh` | Public HTTPS Quick Tunnel with Pages publishing |
| `START_REMOTE_HTTP2.bat` | Force HTTP/2 tunnel transport |
| `PUBLISH_OFFLINE_PAGE.bat` | Publish a frontend with no active upstream |
| `ALLOW_PRIVATE_LAN.bat` | Optional administrator-approved Windows private-subnet firewall rule |

### Command-line examples

Run from the game directory. Substitute `python3` for `py -3` on Linux/macOS.

```powershell
# LAN on the default port
py -3 server.py --mode lan --port 8080

# LAN on an alternative port
py -3 server.py --mode lan --port 8090

# Local-only testing, no automatic browser launch
py -3 server.py --bind 127.0.0.1 --no-browser

# Public Quick Tunnel with permanent Pages address
py -3 server.py --mode tunnel --port 8080

# Temporary HTTPS tunnel only, without Pages publishing
py -3 server.py --mode tunnel --no-pages

# Advanced: externally configured HTTPS reverse proxy or named tunnel
py -3 server.py --mode proxy --public-url https://game.example.com/

# Advanced: direct HTTPS listener with trusted TLS certificate
py -3 server.py --mode direct --port 8443 --public-url https://game.example.com:8443/ --cert fullchain.pem --key privkey.pem
```

The `proxy` mode requires an independently configured reverse proxy/tunnel forwarding to loopback. It does not automatically provision a named tunnel. `direct` mode is experimental; it requires a valid certificate and manually configured firewall/routing. Prefer the standard tunnel mode for private remote matches.

| Option | Meaning |
| --- | --- |
| `--mode lan/tunnel/proxy/direct` | Hosting mode (default `lan`) |
| `--port` | TCP listener port (default 8080) |
| `--bind` | IPv4 bind address; defaults to all interfaces for LAN/direct, loopback for tunnel/proxy |
| `--password` | Require a password in LAN mode; remote modes always require one |
| `--public-url` | HTTPS origin for proxy/direct mode |
| `--cert`, `--key` | TLS certificate chain and private key for direct mode |
| `--no-browser` | Do not open the browser automatically |
| `--no-pages` | Disable automatic Pages publishing in tunnel mode |
| `--allow-sleep` | Disable Windows idle-sleep prevention |

| Environment variable | Meaning |
| --- | --- |
| `FARMS_PAGES_PROJECT` | Cloudflare Pages project name |
| `FARMS_PAGES_URL` | Permanent public HTTPS origin |
| `FARMS_TUNNEL_PROTOCOL` | `auto` (default), `http2`, or `quic` |

## Troubleshooting

### Connection checks

| Test | What it verifies |
| --- | --- |
| `http://127.0.0.1:8080/api/health` on host | Local Python server is running |
| `http://HOST_LAN_IP:8080/health` on guest device | Private network reachability |
| `https://CURRENT-TUNNEL.trycloudflare.com/api/health` | Cloudflare can reach the local server |
| `https://brendan-sandbox-a.pages.dev/api/health` | Permanent API proxy reaches the server |

Replace example hostnames/ports with your actual configuration. A healthy API returns JSON containing `ok: true` and the game version; V8.9 also includes a server instance identifier in the remote health response. Health endpoints do not prove successful player authentication.

### Cloudflare error 1033 / backend reconnecting

Error 1033 indicates Cloudflare cannot find a healthy tunnel connector. It may occur during connector startup or after a tunnel/network failure. HTTP 502 generally indicates that the tunnel cannot reach the origin. V8.6+ attempts to convert upstream failures to retryable API errors on the permanent site.

1. Confirm local Python health first.
2. Leave the console open while the supervisor retries. Check `tunnel-events.log` for connector output and failed probes.
3. Update cloudflared if needed. If QUIC or UDP errors persist, stop the host and use `START_REMOTE_HTTP2.bat` instead (this starts a new match).
4. Check outbound port 7844, DNS, VPN restrictions and firewall policy. HTTP/2 uses TCP; QUIC uses UDP. Do not disable your firewall to solve a tunnel issue.
5. If the temporary tunnel works but Pages does not, check `wrangler.cmd whoami`, the configured project and URL, production deployment status and Functions quota.
6. If the site still redirects to an expired tunnel from an older release, use the offline publisher when no match is running, then start the current host and refresh after verification.

### Advanced settings fail on the permanent site

Older Pages deployments may not allow the newer setup endpoints. Restart public hosting outside an active match to publish the current Worker and client, then retry. The Worker retains an explicit route allowlist and the server enforces host permissions.

### LAN guests cannot connect

Use the complete `http://IP:8080/` URL rather than an IP alone. On Windows, run `ipconfig` and select the active Wi-Fi or Ethernet adapter. Ignore `169.254.x.x` link-local and unrelated virtual adapters unless intentionally using those networks. Confirm the devices are on the same reachable LAN, not isolated guest Wi-Fi.

On the host:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen
```

On another Windows device (replace the address):

```powershell
Test-NetConnection 192.168.1.42 -Port 8080
```

If necessary, run `ALLOW_PRIVATE_LAN.bat` as administrator and explicitly approve the rule. It is limited to the chosen TCP port, Private network profile and local subnet. Never disable the firewall or mark an untrusted network Private. See `NETWORK_HELP.txt` for details.

### Other common issues

| Symptom | Resolution |
| --- | --- |
| Port already in use | Stop the previous server or choose another port, such as 8090; use that port in shared LAN URLs. |
| Wrangler not found | Install Node.js and Wrangler, then reopen the terminal and check PATH. |
| Pages deployment uses the wrong project | Run `wrangler.cmd pages project list`; set the correct project and separate public URL. |
| Browser still shows an old version | Wait for the production deployment to finish, then refresh or use Ctrl+F5. The footer/header should show 8.9. |
| A second player shares the first player's session | Use separate browser profiles, separate browsers or private windows with independent cookie stores. Tabs in the same profile normally share a session. |
| Game waits on a disconnected player | Allow them to reconnect or use host takeover to transfer the faction to AI for the remainder of the match. |
| Game reports stale state | Let the next poll update the board, then check whether your previous action succeeded before trying again. |
| Host computer shuts down | Restart hosting and begin a new match; persistent save/load is not implemented. |

## Project structure

```text
Farms_Race_Web/
├── README.md                   # This guide
├── engine.py                   # Authoritative game rules, cards, combat, AI and initiative
├── server.py                   # HTTP server, lobby, sessions and host permissions
├── networking.py               # LAN adapter discovery and address ranking
├── remote_host.py              # Password gate, cloudflared startup and HTTPS helpers
├── tunnel_supervisor.py        # Health monitoring, tunnel recovery and logging
├── pages_proxy.py              # Build and publish the permanent Pages interface
├── pages_worker.mjs            # API reverse-proxy template
├── HOST_GAME.bat               # Windows hosting menu
├── START_HOST.bat / .sh        # LAN launchers
├── START_REMOTE.bat / .sh      # Remote launchers
├── START_REMOTE_HTTP2.bat       # Alternate tunnel transport
├── PUBLISH_OFFLINE_PAGE.bat     # Optional offline frontend publisher
├── ALLOW_PRIVATE_LAN.bat       # Optional private LAN firewall helper
├── private_lan.ps1             # Firewall helper implementation
├── CARD_AUDIT.md               # Historical card behavior audit
├── REMOTE_HOSTING.md           # Historical remote hosting and advanced mode guide
├── STABLE_PAGES.md             # V8.6 permanent-address architecture guide
├── NETWORK_HELP.txt            # LAN diagnostics
├── web/
│   ├── index.html              # Browser entry point
│   ├── app.js                  # Client state, SVG board, controls and polling
│   ├── style.css               # Responsive styling and dialogs
│   └── assets/                 # Four animal portraits and five terrain PNGs
└── tests/                      # Engine, networking, HTTP and Worker integration tests
```

`cloudflared.exe` is downloaded separately. `tunnel-events.log` and rotated copies are generated during hosting. Existing V8.6-era documents may mention old version numbers or redirect instructions; this README takes precedence for the V8.9 setup. The test folder above describes the development tree; an overwrite-only release may not include newly added tests.

## Development and testing

### Run locally

```powershell
py -3 server.py --bind 127.0.0.1 --port 8080 --no-browser
```

Open `http://127.0.0.1:8080/` in a browser. For multiplayer testing, use independent browser profiles. For remote changes, first validate game behavior locally, then test the permanent proxy and a second device on a separate internet connection.

### Automated checks

```powershell
py -3 -m unittest discover -s tests -v
node --check web/app.js
node --check pages_worker.mjs
```

The V8.9 development release reported 59 passing automated tests, including engine rules, cards, combat, map draft, turn-order modes, AI takeover, HTTP sessions and simulated tunnel/proxy recovery. Node.js is required for the Worker integration test; it is skipped if Node is unavailable. The test harness simulates a changed upstream and HTTP 530 against a local Python server, not a live Cloudflare account. The newly identified proxy allowlist issue illustrates why new endpoints also need integration coverage through the actual Worker template.

### API overview

All JSON POST actions require the appropriate session and server-side validation. Remote proxy requests are limited to explicitly supported methods and paths. The ordinary gameplay action endpoint also requires the latest state revision.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Server health, version and instance |
| GET | `/health` | Human-readable connection check |
| GET | `/api/state` | Viewer-specific lobby or game snapshot |
| GET | `/api/rules` | Card definitions, resource types and recipes |
| GET | `/api/network` | Connection details and host diagnostics |
| POST | `/api/join` | Join or recover session |
| POST | `/api/claim` | Choose or release a faction |
| POST | `/api/randomize_map` | Host-only map generation before setup |
| POST | `/api/advanced_settings`, `/api/ai_difficulty`, `/api/player_trading` | Host-only advanced setup, AI difficulty, and player trading |
| POST | `/api/redesign_map`, `/api/turn_order`, `/api/battle_wait`, `/api/mutation_settings` | Host-only advanced match settings |
| POST | `/api/start` | Host-only match setup |
| POST | `/api/reset` | Host-only return to lobby |
| POST | `/api/takeover` | Host-only transfer of faction to AI |
| POST | `/api/action` | Submit validated game actions, setup/initiative rolls and reactions |

### Contribution guidelines

Keep game rules on the server, not solely in the client. Add regression tests when changing movement, combat, card effects, ownership, setup or turn order. When adding an API route, update both the Python handler and the Pages Worker allowlist, and extend the proxy integration test. Preserve private game data in snapshots. Keep mobile controls usable without keyboard input. Never commit passwords, recovery codes, credentials or local logs. Test LAN and permanent-site behavior before distributing a release.

## Release history

| Version | Highlights |
| --- | --- |
| V6 | Python desktop prototype improvements, AI, save/load and multiplayer fixes |
| V7 | Card targeting and gameplay fixes, image-based animal icons |
| V8 | Browser-based port with Python HTTP server, LAN multiplayer and synchronized state |
| V8.1 | Generated mascot portraits and resource-panel layout improvements |
| V8.2 | LAN discovery, connection diagnostics, improved artwork delivery and board controls |
| V8.3 | Base mutation and spy card audit, targeting and reaction improvements |
| V8.4 | Password-protected remote HTTPS hosting and Cloudflare Quick Tunnel support |
| V8.5 | Automatic tunnel recovery, Pages invitation publishing, reconnect codes and map generator |
| V8.6 | Permanent-origin Pages reverse proxy, backend health verification and automatic reconnect |
| V8.7 | Pre-game dice draft, starting corner selection, mobile dropdowns and split-herd movement improvements |
| V8.8 | Multi-exchange combat, battle reports, continue/retreat decisions and building-only ownership indicators |
| V8.9 | Configurable initiative modes, round-by-round rerolls, turn-order tracker and AI takeover during initiative |

The desktop save/load feature has not been ported to the web edition. V8.6 replaced the earlier Pages redirect mechanism; V8.8 replaced the earlier single-exchange combat model.

## Limitations and roadmap

### Current limitations

- One match per running Python host, with in-memory state only; restarting the process destroys the match.
- Public hosting depends on the host's computer, connectivity, Cloudflare and account quotas. Automatic tunnel recovery cannot restore a crashed Python process or a powered-off computer.
- Quick Tunnels are not guaranteed production hosting; no independently verified uptime guarantee or production security audit exists for this project.
- AI combat damage allocation and some mutation/reaction behavior are automated digital adaptations. Initial mutations are random, non-VP card multiplicities are project-specific, and Deluxe expansion cards are not implemented.
- Player-to-player trading, persistent accounts, public matchmaking and persistent match storage are not implemented. Supply trading is supported.
- Full cross-platform/mobile visual testing and live external Cloudflare deployment testing remain incomplete.
- Older Pages deployments must be republished to use the current advanced settings.

### Possible next steps

- [ ] Persistent match autosaves and restore after server restart.
- [ ] Fully cloud-hosted game rooms using Workers and Durable Objects.
- [ ] WebSocket synchronization to replace polling and reduce idle requests.
- [ ] Multiple rooms, invitation codes, and room lifecycle management.
- [ ] Expanded browser/mobile testing and end-to-end public hosting integration tests.
- [ ] Further tabletop rule parity, configurable match rules and accessibility improvements.

These are proposed enhancements, not implemented or promised features.

## Security, attribution and licensing

Farms Race Web Edition is intended for small, trusted, private matches. Remote hosting requires a room password and a separate private host code. Passwords are salted and hashed in memory, and authentication attempts are rate-limited. Remote session cookies are Secure, HttpOnly and SameSite=Strict; the backend validates origins and permissions. The Pages Worker uses a fixed destination and explicit route allowlist, not a general-purpose URL proxy. These protections do not constitute a security audit. Use unique room passwords, keep recovery codes private, and do not forward the plain HTTP LAN listener to the internet. Do not publish cloud credentials, account tokens, private keys or logs containing sensitive information. Cloudflare is a third-party service and terminates public HTTPS at its edge.

### References

- [Farms Race — official how-to-play page](https://farmsracegame.com/pages/how-to-play)
- [Farms Race rulebook reference](https://www.rulespal.com/farms-race/rulebook)
- [Cloudflare Tunnel documentation](https://developers.cloudflare.com/tunnel/)
- [Cloudflare Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/)
- [Pages Functions advanced mode](https://developers.cloudflare.com/pages/functions/advanced-mode/)
- [Cloudflare Durable Objects](https://developers.cloudflare.com/durable-objects/)
- [Python HTTP server documentation](https://docs.python.org/3/library/http.server.html)

---

**Farms Race — Web Edition V8.9** · Built for browser-based private multiplayer matches.
