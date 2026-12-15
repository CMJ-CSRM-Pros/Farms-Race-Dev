# Online hosting preview

An independent multi-game online service and Azure deployment templates are
available for evaluation. See [AZURE_HOSTING.md](AZURE_HOSTING.md) for private
recovery codes, checkpoints, shutdown, cost warnings, and deployment limits.
The App Service deployment and recovery of two concurrent games have been
tested on Azure; usage and quota limits still need monitoring.

# V9.1 update — island maps and mutation options

The host must enable **Advanced game setup** to customize the victory target (10–20 VP), map shape and resources, turn order, battle response timing, mutations, AI difficulty, or player trading. The default victory target is 10 VP. Player trading is off by default; supply trading remains available. Disabling Advanced restores defaults and generates a new default-shape map. Easy AI chooses random moves and attacks; Normal uses the existing scoring; Hard commits larger forces and avoids unfavorable attacks. Difficulty also applies to factions transferred to AI.

All players and spectators focus on the active faction's territory at the start of each turn. Battle Round Results shows the target and attack origins in their board positions, separately from the individual herds and humans. White hearts mark healthy herds. Each human player selects and applies incoming damage, including lethal damage; the indicator shows allocated and remaining damage. Zero damage resolves automatically.

Nuclear strikes show participants a dismissible before-and-after view of the affected property. A defender who can retaliate may choose a response or accept the strike without retaliation. If a counterstrike waits for a defense, its results appear once that defense resolves.

The host can cycle to a symmetric Island map: all Plutonium, Brick, and Weapons tiles are on the central island, while four matching Wheat/Wood peninsulas end at equally distant starting sites. Resource randomization preserves the four identical peninsula layouts and the island resource totals.

During setup, each faction receives one more random mutation card than it can keep: two cards to choose one by default, or three to choose two when the host enables two mutations, and so on. Factions choose in starting-position order; AI factions choose automatically. When repeats are disabled, unselected cards return to the deck and kept mutations cannot repeat between factions. Before setup, the host may enable multiple mutations per faction, choose whether mutation names can repeat between factions, and enable a doubles switch. With doubles switching enabled, players roll two six-sided dice for starting-position order (lowest total first; tied totals reroll). After the initial selection, a human player who rolls doubles may keep their mutations, exchange one for a random unassigned mutation from the bank, or propose a mutation swap to another human player, who must accept. Every enabled mutation ability continues to apply when a faction has more than one.

Stage Battle also supports occupying an adjacent enemy Barn or Armory with no defenders. The staging dialog shows the target and adjacent friendly properties with herd health and available forces; the building is razed and Turmoil is placed on occupation.

# V9.0 update — staged battles

The current release adds staged, multi-source battles and a synchronized response flow. Choose **Stage battle**, select an eligible target, and allocate unused herds from any adjacent friendly properties. The selection is only committed when the attack begins; buildings stay behind and undisclosed humans stay hidden until combat reveals them. Each herd remains limited to one move or battle per turn, and the same target may be attacked again if unused herds remain.

Each combat exchange is reported to both participants. After applying damage, both sides choose to continue or retreat when they have an adjacent owned property. Retreating players distribute all surviving herds among adjacent owned properties; if both retreat, only the attacker retreats. Humans cannot retreat: allied humans left by an Adorable defender continue fighting. A defender retreat otherwise allows normal conquest. Eligible Field Hospital cards can be used before continuing. Either participant can close the final report. The host chooses Active (default, 180-second response windows) or Passive (wait indefinitely) before starting a match.

Map hover cards now remain visible beside faction cards and hexes, including eligible Nuke targets and their visible defenses. The map focuses on the current player's territory at turn start; resource rolls list the player's controlled resource properties. Factions show established turn order, and their hover cards reopen across game updates. Wild choices warn when the selected resource will produce nothing for the chooser. After each resource roll, every player receives a dismissible card showing the dice and their gains; dismissing it does not pause other players. Battle reports remain available after closing and can be reopened by either participant. The turn command only says **Discard & end turn** when the hand exceeds the limit.

When player trading is enabled, off-turn human and AI factions can propose direct or public trades using resource bundles with any positive quantities on each side. Pending offers do not pause the active turn. Each player can disable player trades, excluding their faction from offers without affecting supply trades. Offers expire when a required participant becomes ineligible, including when their turn begins. Each public recipient can decline independently or make a private counteroffer without closing the original; multiple counters can coexist. Accepting any offer completes the trade and closes the negotiation. AI factions initiate and evaluate offers using their difficulty level, resources, and (at higher levels) strategic needs. The server validates eligibility and resources when offers are accepted.

Drag the map with the primary mouse button or a finger; a click or tap still selects a property. During game setup, **Back to startup** lets players leave. If the host confirms, the lobby closes for everyone; a guest leaving during starting-position selection can reconnect to their reserved faction.

Barns and Armories each recruit one herd during Preparation, subject to the herd cap; the preparation status reports how many were added. Armories are worth 2 VP and add combat damage. A property with no defending herds or humans can be occupied with **Move herds** without combat; its building is removed and Turmoil is placed. At the start of a faction's turn, each Turmoil marker on a property it controls becomes one permanent conquest VP and is removed. If another faction takes the property first, the faction controlling it at the start of its own turn receives the point; uncontrolled properties retain their markers. Victory is checked immediately after scoring. The Nukiest Award is 1 VP and counts all Nuke tokens, spent or unspent; it transfers only when a player surpasses its current holder. The interface shows ready and spent Nuke-token counts. Hover over a faction's VP total for a breakdown of public sources; Spy-card VP remains hidden.

The current release also uses a permanent-address API reverse proxy. See [STABLE_PAGES.md](STABLE_PAGES.md) for launch instructions, error 1033 troubleshooting, automatic session reconnection, and limits. The older release notes and redirect instructions below are historical; do not create a `_redirects` file.

# Farms Race — Web Edition (V8.5)

A browser-based LAN and optional remote-hosting port of the V7 Python desktop prototype. HTML, CSS, JavaScript and the included artwork are served directly by a lightweight Python HTTP server. LAN mode requires no npm, pip packages, CDN or internet connection. Remote HTTPS tunnel mode requires internet and cloudflared on the host only. No player-side installation is required.

## New: choose a hosting mode

Run **HOST_GAME.bat** to choose LAN or remote HTTPS hosting, or start either directly:

- **START_HOST.bat** — unchanged local network mode.
- **START_REMOTE.bat** — remote play over a temporary public HTTPS address. Install cloudflared on the host first. Set a room password or generate one. Enter your private host recovery code in the join form; guests only need the room password.
- Advanced: `server.py --mode proxy` for a configured HTTPS reverse proxy or named tunnel, or `--mode direct` for a TLS-enabled public IP or domain. These require additional configuration; see **REMOTE_HOSTING.md**.

Stop the old host before switching modes. Switching modes starts a fresh in-memory room. Never forward the plain LAN server to the internet.

## Start a game on Windows

1. Extract the entire ZIP into one folder. Keep `server.py`, `engine.py`, and `web/` together.
2. Install Python 3.10 or newer on the host computer if necessary.
3. Double-click **START_HOST.bat**. The host console displays the local browser URL, LAN address(es), and a private host recovery code. Your default browser opens automatically.
4. Enter your name at `http://127.0.0.1:8080/`, then claim an animal faction. The first local player gets host controls. If another host session already exists, a new private browser window can enter the console's recovery code in the join form.
5. Give friends the LAN address displayed in the lobby or console, e.g. `http://192.168.1.42:8080/` (replace with the actual address). They open it in Edge, Firefox, Chrome, etc., enter a name, and claim a faction.
6. Click **Start match**. Empty factions become AI. One human plus three AI opponents is supported, as is a four-human match. More browsers can spectate.
7. Keep the host console open. Ctrl+C stops the server and the current match.

The clients do not need Python and do not need a copy of the game folder. All terrain and animal artwork loads from the same server as the webpage. Do not open index.html directly.

## Manual launch / alternative ports

In PowerShell, from the extracted folder:

```powershell
py -3 server.py --port 8080
```

If 8080 is already occupied, use `--port 8090` (and include `:8090` in everyone's address). On Linux/macOS run `python3 server.py --port 8080` or `./START_HOST.sh`. Use `--no-browser` to prevent automatic browser opening. To limit hosting to your own computer, use `--bind 127.0.0.1`.

## Connecting from another device

Use the host computer's actual local IPv4 address, not localhost. On Windows, `ipconfig` displays addresses for Wi-Fi or Ethernet. Select the adapter on the same network as your friends. If the console shows multiple addresses, try the one matching that adapter. If it only shows localhost, use ipconfig to locate the LAN address. If Windows asks about firewall access, allow Python on **private networks** only. Network isolation on some guest Wi-Fi networks can prevent devices from reaching one another. VPNs may require the VPN adapter address instead. This game does not require port forwarding on a normal LAN.

## Browser UI

- Four-faction lobby with animal portrait cards and a shareable host URL.
- Interactive SVG hex board with original terrain art, animal image tokens, healthy/injured herd counts, region control colors, buildings, and hidden human defenders.
- Board zoom/fit, click-to-inspect region panel, legal target highlighting.
- Turn controls, resource cards, spy card targeting, mutation descriptions, live standings, battle resolution and log.
- In-game field manual with current card effects and corrected recipes.
- Automatic HTTP state synchronization approximately every 750 ms. Refreshing the same browser session reconnects to its faction while the server is running. Use separate browsers/profiles for multiple players on one PC; tabs in the same profile share a session cookie.
- Host can return to the lobby or transfer a disconnected player's faction to AI. The transfer is permanent for that match. Late arrivals spectate until the next match.

## Rules and limitations

The host owns the game state, dice, AI, turn order and move validation. Clients only send requested actions; they do not run separate copies of the game engine. Opponents' resource compositions and spy hands and unrevealed human counts are not sent in snapshots. Public combat and production logs remain visible.

V8.3 supersedes the old card behavior. All eleven base-game mutation names and eleven distinct Spy types are implemented. See CARD_AUDIT.md for a per-card explanation and remaining differences from the physical game. Combat uses simultaneous dice exchanges; subsequent exchanges wait for both participants to respond. Nuclear and card reaction windows are synchronized with all browsers. The host may transfer a disconnected responding faction to AI to resume play.

Default LAN mode uses plain HTTP and must stay on a trusted private network. V8.4 adds mandatory-password remote modes with secure cookies, explicit host-code authorization, and an HTTPS tunnel or separately configured TLS listener/proxy. This is still a small private-match prototype, not a production public service; see REMOTE_HOSTING.md for limitations. The server hosts one match at a time and keeps it in memory; the desktop save/load feature has not yet been ported. Closing the server ends the match. A browser refresh alone does not end the match.

## Project layout

```
server.py        HTTP server, lobby, sessions, host controls
engine.py        Server-side game engine
web/index.html   Browser entry point
web/style.css    Responsive UI
web/app.js       Board, controls, client synchronization
web/assets/      Original terrain and animal images
tests/           Engine and HTTP integration tests
```

Run `python -m unittest discover -s tests -v` to test the engine and HTTP integration. JavaScript syntax can optionally be checked with `node --check web/app.js` if Node is installed. Node is not required to host or play.

Validation for V8.0: seven automated tests passed, including AI simulations, Zombie combat and supply cap, Pocket Nuke, turn enforcement, separate HTTP cookie sessions, shared board, asset serving, private hands, and host-only controls. JavaScript syntax validation passed. Full interactive browser testing could not be completed in the development environment because its browser policy blocked local navigation. Physical LAN/firewall behavior still needs a real-device test.


## V8.1 UI update (retained)

- Replaced the placeholder/fallback animal icons with a new generated mascot icon set for cows, sheep, pigs, and chickens.
- Tightened the center-column layout and resource-card sizing so the **Your Resources** panel fits better on shorter desktop viewports.


## V8.2 — networking and interface update

- `START_HOST.bat` listens on all IPv4 interfaces by default. It recommends an active adapter, shows adapter names and network profiles on Windows where available, and labels virtual and link-local alternatives. Adapter ranking is a heuristic, not a guarantee of remote reachability. Restart the server after changing networks to refresh discovery.
- The **Network** button is available before joining and in the lobby and match. It shows server reachability, the address used by this browser, and, for the host, shareable adapter URLs and recently active player sessions. Copy works with an HTTP fallback or manual selection. Host recovery can be initiated from an already joined guest session.
- Open the recommended URL with `health` appended on another device to test reachability without JavaScript or game assets. The listener is explicitly reported and port conflicts have actionable errors.
- `ALLOW_PRIVATE_LAN.bat` is OPTIONAL: run as administrator on your own trusted Windows network and explicitly confirm YES to add a Private-profile, LocalSubnet inbound TCP port rule. It does not disable the firewall, modify the network profile or open a public port. It is scoped to the selected port, not a particular application. See `NETWORK_HELP.txt` for the manual command, removal, and troubleshooting. The helper uses process-local PowerShell execution policy for this bundled script. Windows firewall setup has not been executed in the Linux development environment.
- Use the complete `http://IP:8080/` address. `START_HOST.bat 80` is an optional alternative if port 80 is available and permitted; it is not the default. For a custom port, use the same port in the firewall helper and the shared URL.
- Desktop game layout keeps the complete hand on screen at widths >= 1000 px and heights >= 620 px; side panels scroll independently. Smaller windows use normal page scrolling. Resource cards show complete artwork and counts, and the board has distinct faction portrait frames, green healthy / salmon injured counts, spaced hex borders, cost tooltips, and mouse or touch panning.
- Existing PNG terrain artwork has been resized to 640 px for faster transfer, preserving the generated faction art. Total image assets are about 3 MB rather than 10 MB. No new runtime dependencies.

### V8.2 validation

Ten automated engine and networking tests passed, including host loopback plus a guest accessing the same running server through its non-loopback IPv4 interface, asset delivery, diagnostics, guest/host permissions and adapter ranking. JavaScript syntax passed. Offline Chromium rendering using a representative game-state fixture verified all five resource cards and desktop viewport bounds at 1650x795, 1366x650, 1024x620; tablet and phone layouts were checked at 900x700 and 390x740. A live browser navigation attempt was blocked by the development environment's browser policy. Real Windows adapter discovery, firewall configuration and two physical devices have not been verified. Existing matches remain in memory only.


## V8.3 — Card mechanics update

- Corrected Zombie, Adorable, Deranged, Flying, Hyper-Intelligent, Lucky, Radioactive and Regenerative; added Insecure. Blue-Blooded and Parasitic retained and tested.
- Replaced Hacking's placeholder with real nuclear defense. Added Pocket Nuke target validation and defender allocation, nuclear retaliation, private Blackmail choice, same-turn purchase restrictions, Thievery's single-resource reward, and Field Hospital's nuclear exclusion and combat response.
- Standard construction recipes now follow the base-game rulebook. Deranged and Hyper-Intelligent offer explicit payment controls. The supply has 16 regular Nuke tokens. Each herd normally moves or heals once per turn. The optional doubles-stealing variant is disabled; Insecure responds to raw doubles instead.
- The 24-card deck now contains one copy of each of the four VP cards. The multiplicities of the seven non-VP types are a documented digital distribution, not a verified physical deck collation.
- Reaction prompts appear under Turn Command for the appropriate faction, even on another player's turn. A responding player must act before the current turn continues. AI processes required responses and declines optional retaliation. Blackmail locks the selected rival until the card is resolved; zero stolen cards is allowed if you want to finish without taking any.
- The V8.2 artwork, resource layout, network diagnostics, Windows private LAN helper and host controls remain intact. No new dependencies.

Validation: 30 Python tests passed, including deterministic tests of all card types, illegal requests, AI runs and separate HTTP sessions, plus JavaScript syntax validation. Two Chromium sessions exercised join, claim, prepare, Pocket Nuke target selection, Hacking and Blackmail via an injected HTTP bridge to the running server; direct browser navigation was blocked by the test environment. Physical Windows firewall and remote-device LAN behavior remain unverified.

## V8.4 — Remote hosting

Adds password-gated remote access, separate host credentials, secure session cookies, protected state, cross-origin request checks, failed-login throttling, an explicit static file allowlist, bounded HTTP worker threads and read timeouts. Existing gameplay and assets are unchanged. The test suite includes real local HTTPS multiplayer and simulated tunnel startup; actual Cloudflare tunnel connectivity and Windows/router settings were not tested here.

Validation: 37 automated tests passed (30 existing and 7 new remote-host tests), plus JavaScript syntax checks. Browser navigation for the new login flow was blocked by the development environment; a live remote browser playthrough remains to be verified.

## V8.5 — Resilient remote hosting and map selection

- The game server is no longer shut down when cloudflared exits. A supervisor creates a replacement Quick Tunnel with retry backoff, checks public health, and republishes the permanent Pages redirect using the existing Wrangler login. Four consecutive failed health checks also trigger recovery. A failed deployment retries while the tunnel is running. The original game and sessions stay in memory; AI pauses while the tunnel is marked as reconnecting.
- Windows idle sleep prevention is enabled while hosting (override with `--allow-sleep`). It cannot prevent explicit sleep, closing the lid, shutdowns, or loss of power.
- Every remote player has a private reconnect code available from the top navigation. Save it before playing. If the public origin changes, open the permanent invite again and enter your name, room password, and code under Returning player. The same faction and host permissions are recovered. Do not share the code. Cookies cannot cross different tunnel hostnames.
- The lobby displays the actual 25-hex map with all five resources and colored faction starting locations. Hosts have separate **Randomize resources** and **Change map shape** controls: resource randomization keeps the current shape and five-of-each balance, while shape changes cycle through symmetric rhombus, circle, and rectangle layouts and preserve resources on shared regions. Guests see the same map. Both controls lock when setup starts.
- `tunnel-events.log` records supervisor status and retries; the console retains vendor output. No automatic disk save of matches is provided.

### Upgrade from your customized V8.4

Extract this package to a new folder, copy your existing `cloudflared.exe` alongside `server.py`, and use your existing Wrangler installation/account (`wrangler.cmd whoami`). The defaults in `server.py` retain `PAGES_PROJECT = brendan-sandbox` and `PAGES_INVITE_URL = https://brendan-sandbox-a.pages.dev/`. You may override these with environment variables `FARMS_PAGES_PROJECT` and `FARMS_PAGES_URL`. The publisher replaces the Pages project's production deployment with the redirect; use a dedicated project. Use `--no-pages` if you do not want to publish. Start `START_REMOTE.bat` as usual. Do not run both versions on the same port.

If a tunnel fails, keep the console open and wait for the new address and successful Pages deployment. Reopen the permanent invite rather than refreshing the dead tunnel URL. If publication fails, use the current URL printed in the console. Quick Tunnels have no uptime guarantee; a named tunnel under a domain you control is preferable for long-running hosting.

Validation: 40 automated tests passed, including simulated tunnel restart/republication, HTTP reconnect with changed origin, preview synchronization and map locking. JavaScript syntax checked. The live external Cloudflare service, Wrangler deployment, Windows power APIs, and full browser visual flow were not verified in this environment.
