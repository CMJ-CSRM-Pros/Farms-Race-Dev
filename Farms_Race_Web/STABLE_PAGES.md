# Farms Race 8.6 — permanent Pages address

This release replaces the old V8.5 redirect with a Cloudflare Pages static client and a Pages Function (advanced `_worker.js` mode). Only `/api/*` and `/health` are routed to the Function. It proxies the known game API to the current Quick Tunnel; it never redirects a player to that hostname. The static client, images, CSS and JavaScript stay available even if the host is offline. It converts tunnel failures (including HTTP 530 / error 1033) to a retryable JSON 503. Existing player cookies belong to the permanent Pages hostname and are retained when a new tunnel is published. Passwords and recovery codes are not part of the Pages deployment.

## Upgrade (Windows)

1. Close the old host console. Extract V8.6 in a new folder, and copy `cloudflared.exe` beside `server.py`. Update cloudflared if it is old. Keep the same Cloudflare Pages account/project, `brendan-sandbox` (public hostname `https://brendan-sandbox-a.pages.dev/`). If your project differs, set `FARMS_PAGES_PROJECT` and `FARMS_PAGES_URL` before running the launcher.
2. Verify `wrangler.cmd whoami`. If necessary run `wrangler.cmd login`. The production branch is `main`. Use the same account as before. Do not use this project for unrelated Pages deployments: the publisher replaces its production site.
3. Optional one-time migration: if the old permanent link still redirects to a dead tunnel, run `PUBLISH_OFFLINE_PAGE.bat`, confirm YES. This publishes the offline-ready game interface with no backend. Do not run it during an active game or while another host is publishing. It is not necessary once V8.6 is deployed. It does not start the game.
4. Run `START_REMOTE.bat`, set a room password. Wait for `Tunnel reachable` and `Permanent invite verified`. The launcher only automatically opens the permanent URL after the API probe confirms the correct server instance. It can take time for a new tunnel and Pages deployment to propagate. If the deployment fails the console prints a direct temporary fallback and retries, but the old permanent site may not work until deployment succeeds.
5. Visit `https://brendan-sandbox-a.pages.dev/`. Use Ctrl+F5 once if an old redirect is cached. Sign in with the room password and private host code. Guests use the same permanent URL and room password only. Existing sessions from V8.5's temporary URL cannot transfer automatically into the new Pages origin.
6. For Pages Functions, use the free Workers plan and, if available, set the project's Functions failure mode to fail closed. The game requires the API Function to run. You should not disable origin validation or password protection.

## Recovery and Error 1033

A Quick Tunnel's address is announced before it is necessarily connected. V8.6 waits up to roughly 150 seconds after receiving the tunnel URL for public health before replacing it. After startup, it checks periodically and restarts after four consecutive failed public checks or cloudflared process exit. It keeps the game engine in memory. Every successful replacement tunnel causes a new Pages deployment. Clients retry automatically (up to 15 seconds between failed polls, plus request time); no action POST is automatically retried. On the permanent site there is no need to reopen the browser or enter a reconnect code merely because the tunnel changes.

- Check `http://127.0.0.1:8080/api/health` on the host (replace port if changed). If it fails, check the Python console and server port. This is a local diagnostic only; the remote browser uses HTTPS.
- Check the current tunnel URL followed by `/api/health`. Error 1033 means Cloudflare cannot find an active tunnel connector, whereas 502 generally means the connector cannot reach its local origin. If local health works but public health fails, inspect `tunnel-events.log`, which now records cloudflared output and probe errors. Do not close the hosting console while it is attempting recovery.
- If errors mention QUIC or UDP timeouts, try `START_REMOTE_HTTP2.bat` instead of the normal launcher. This forces TCP/HTTP2 transport; the usual launcher uses auto. Outbound TCP/UDP port 7844 must be permitted for the chosen protocol. No inbound port forwarding is necessary. Update cloudflared and check DNS, network stability, VPN and firewall restrictions. If cloudflared complains about an existing `.cloudflared/config.yaml`, consult the official Quick Tunnel instructions before temporarily renaming it; do not overwrite credentials or unrelated tunnel settings.
- If direct tunnel health works but the Pages link fails, inspect Wrangler output, project name, production branch, and Functions limits. Verify `https://brendan-sandbox-a.pages.dev/api/health` returns JSON with `ok: true`, `version: "8.6"`, and an instance identifier. The host publisher verifies the actual public API, not only the upload status.
- If both are healthy but a browser is stale, refresh once and verify the displayed version is 8.6. Keep recovery codes private as a backup. A browser on the permanent URL normally keeps its session through connector replacement.

## Free limits and remaining limitations

Pages Functions requests count towards the Workers Free 100,000 requests/day quota (shared across the account, resets midnight UTC). The static files bypass the Function. The permanent-site client polls every 2 seconds during matches, 4 seconds in the lobby, 10 seconds in background tabs and backs off during outages. Four active players use roughly 7,200 polls per hour, plus actions and diagnostics. Pages also has deployment limits; each replacement requires a deployment. Quick Tunnels remain a development/test service, not a guaranteed uptime service. A named tunnel with a domain you control remains the more reliable long-term option.

The Python server must stay running. A tunnel crash does not destroy game state; a Python process crash, computer shutdown or restart still does. A new server instance requires players to sign in again and begin a new match. There is no disk persistence in this release. The Pages Function has no ability to remotely start a stopped host computer or Python process. If Pages is down or quota is exhausted, automatic backend recovery cannot make the Pages site available. Keep the optional direct tunnel fallback for troubleshooting, but switching to it creates separate origin cookies.

## Verification

`python -m unittest discover -s tests -v` (Node.js needed for one Worker integration test). Tests run the actual Worker module in Node with its upstream fetch mapped to a live local Python game server, simulate HTTP 530, and swap the upstream without changing the client origin or cookies. This verifies the application protocol but is not a live Cloudflare deployment or Windows network test.

Official references:
- https://developers.cloudflare.com/pages/functions/advanced-mode/
- https://developers.cloudflare.com/pages/functions/routing/
- https://developers.cloudflare.com/pages/get-started/direct-upload/
- https://developers.cloudflare.com/tunnel/troubleshooting/
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://developers.cloudflare.com/workers/platform/limits/
