# V8.6 update — read first

The current release replaces the old Pages redirect with a permanent-address API reverse proxy. See [STABLE_PAGES.md](STABLE_PAGES.md) for the current launch instructions, error 1033 troubleshooting, automatic session reconnection, and limits. The older release notes and redirect instructions below are historical; do not create a `_redirects` file for V8.6.

# Farms Race V8.5 — remote hosting

## Recommended: temporary public HTTPS invite

This option works over different internet connections without opening an inbound router or Windows firewall port. The game remains on your PC. Cloudflare's Quick Tunnel relays browser requests to the local server. Players only need a browser. Cloudflare is a third-party service and terminates HTTPS at its edge; do not share sensitive information in the game.

1. Stop the previous Farms Race host. Extract the entire new ZIP.
2. Install the official `cloudflared` executable on the **host only** from https://developers.cloudflare.com/tunnel/downloads/ . On Windows you can download the appropriate executable, rename it `cloudflared.exe`, and put it next to `server.py`. Alternatively install it to PATH. Do not download it from unofficial sources. The game does not install software automatically.
3. Run **START_REMOTE.bat** (or choose option 2 in HOST_GAME.bat). On Linux/macOS use `./START_REMOTE.sh`. Enter a room password (10–128 characters) twice, or press Enter to generate a random password. Use a unique password, not a password from another account.
4. Wait for the server console to print `PUBLIC INVITE: https://...trycloudflare.com/`, the room password, and a separate **private host recovery code**. It opens the public HTTPS URL in your browser. If the public address is initially unavailable, retry after the tunnel has connected.
5. In the join form, enter your name and the room password. Expand **Host only · private recovery code** and paste the host code printed in your console. Claim a faction. Do not share the host code.
6. Share the full HTTPS URL and room password privately with friends. They leave the host-only field blank. Start the match as usual. The Network button shows the invite, connection-test link and connected sessions to the host.
7. Test from a phone with Wi-Fi turned off: visit the invite followed by `/health`, then sign in. A successful health page confirms connectivity, not authentication.
8. Keep the host PC awake, internet connected, and console open. Ctrl+C stops both the game and its managed tunnel. Restarting normally generates a new public URL, password (if generated), host code and match.

Quick Tunnels are intended for development/testing and have no uptime guarantee. A pre-existing cloudflared config file can interfere with Quick Tunnels; use a configured named tunnel instead, or follow Cloudflare's official troubleshooting steps without deleting your existing settings. Check the console if the URL is not printed. Corporate or restrictive networks may block the tunnel's outbound connections. The host does not need to configure inbound public firewall rules in this mode.

## LAN mode stays unchanged

Run START_HOST.bat for local play, without a password by default. Optional password: `py -3 server.py --mode lan --password`. LAN traffic is HTTP, so only use this mode on trusted private networks. Do not expose it to the public internet. `ALLOW_PRIVATE_LAN.bat` remains for local-subnet access only and is not needed for Quick Tunnel hosting.

## Advanced: use your own public IP or domain

### Preferred for a permanent address: HTTPS reverse proxy or named tunnel

Configure a maintained HTTPS reverse proxy on the host (or a named Cloudflare Tunnel) to forward requests to `http://127.0.0.1:8080`. Start Farms Race as follows, substituting your actual HTTPS origin:

```powershell
py -3 server.py --mode proxy --port 8080 --public-url https://game.example.com/
```

The game listens on loopback only, requires the room password, sets Secure cookies and requires the private host code. The proxy or named tunnel must actually be configured and running; this command does not create it. If using a reverse proxy reachable via your router, forward only its TLS port, not the game's origin port. Enable proxy-level request limits, keep the proxy updated and use a valid trusted certificate. A named tunnel can avoid port forwarding. The public origin must match what users enter in the browser (including any nonstandard port).

### Direct public-IP HTTPS (experimental, advanced)

Use only for a small trusted group when you can configure your own router and have a trusted TLS certificate covering your public IP address or DNS hostname. Example using the documentation-only IP `203.0.113.10` (replace it with your own real address):

```powershell
py -3 server.py --mode direct --port 8443 --public-url https://203.0.113.10:8443/ --cert fullchain.pem --key privkey.pem
```

The game loads the TLS certificate and key, binds on all IPv4 interfaces by default, and requires a room password. You must supply your own certificate and private key; no self-signed browser-warning bypass is recommended. Keep the key outside the `web` directory. Use a supported Python version and keep it updated.

- Give the host PC a reserved LAN IP on your router.
- Check your router's WAN IPv4 address. If it is private or CGNAT (including 100.64.0.0/10), direct inbound IPv4 may not be possible without ISP assistance or upstream-router configuration. A VPN or tunnel is usually easier.
- Configure your own router to forward external TCP 8443 to the host LAN IP and TCP 8443. You can map a different external port if the configured `--public-url` uses that external port.
- If necessary allow only that port on the host firewall, preferably scoped to known remote player addresses. The private-LAN firewall helper will NOT permit arbitrary internet sources. Do not disable your firewall or expose unrelated services. These changes are manual and require permission to administer the network.
- Test the full HTTPS URL from cellular data or another external network. Some routers do not support NAT loopback, so your own PC may not be able to reach its public address from inside the LAN. Use a suitable split DNS configuration or prefer a tunnel.
- Remove any public forwarding/firewall rule when done. The server will not discover or open your public IP automatically, change router settings, or obtain certificates.

Direct mode is not a production-grade deployment. Python's built-in HTTP server provides basic security checks only. Prefer the HTTPS tunnel for short games or a maintained reverse proxy with additional protection. Do not expose the ordinary LAN listener to the internet.

## Security and limitations

- Remote modes always require the shared room password and HTTPS from browsers. Passwords are salted and hashed in memory; sessions use random tokens with HttpOnly, SameSite=Strict and Secure cookies. The console prints the password for sharing; it is not stored on disk by the application. Avoid recording or streaming the console.
- The separate randomly generated host code is required for remote host privileges, even if a tunnel makes connections appear to come from localhost. Anyone with that code and the room password can recover host privileges; keep it private.
- Protected rooms do not disclose lobby names, game state or host details to unauthenticated visitors. The join page, artwork, rule reference and generic health check are public. Players can access only their own hidden game information through normal game APIs.
- Failed login attempts are limited globally (12 failures per rolling minute). This is a basic anti-guessing measure; abusive traffic can temporarily lock out other logins. HTTP concurrency is bounded and socket reads have timeouts. These measures do not provide denial-of-service protection, security auditing, or individual account authentication.
- Players who know the shared password can join as spectators and claim open factions before a match starts. Session recovery works through the same browser's cookie or a private player reconnect code plus room password after a tunnel origin change; restarting the game server clears all sessions. There is no persistent save/load, password rotation, or user account system yet. Restart the server to revoke all sessions and set a new password.
- For remote modes, proxy peer addresses may show as localhost rather than the player's real IP; the server deliberately does not trust arbitrary forwarding headers for authorization.
- A tunnel requires internet access and a third party. Direct HTTPS and reverse-proxy modes require your own network and TLS setup. No live external tunnel, public IP forwarding or Windows firewall configuration was tested during development. Local HTTPS, proxy-style requests, password enforcement and original LAN/game tests passed.

Official documentation: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ and https://developers.cloudflare.com/tunnel/downloads/ . Python HTTP server security note: https://docs.python.org/3/library/http.server.html .

## V8.5 tunnel recovery

See the V8.5 section in README.md. Quick Tunnel loss no longer terminates the Python server. Keep the hosting console running. Use the Reconnect code button to save a private code before playing, and reopen the permanent Pages invite after the supervisor reports a replacement tunnel and a successful deployment. A new hostname cannot read cookies from the old hostname. The server retains the current match only as long as the Python process remains alive.
