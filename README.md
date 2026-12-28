# P4G3RNET

A free, self-hosted multiplayer BBS and door-game server for the Hak5 WiFi Pineapple Pager and ordinary terminals. No subscription, cloud account, API key or paid hosting required.

## Features

- **Flagship: Legend of the Red Pineapple (L.O.R.P.)**, plus Hangman and CTF Coinflip (virtual game credits). Six-button game menus and an on-device help guide; text entry uses a built-in keyboard.
- Message boards, chat, mail, pages, bulletins, one-liners, news and accounts.
- Community payload library (shared code is text only; review before running) and BBS directory. Automatic federation is planned, not implemented.
- SQLite persistence, optional key-authenticated SSH and a landscape Pager SSH payload.

**Status:** experimental hobby software. The server can run without a Pager. The client now targets firmware 2.x using community pagerctl.py and the UI takeover interface. Initial physical Pager testing has verified framebuffer rendering, key-only SSH login, D-pad navigation into L.O.R.P., credit entry and hold-Red help over USB Ethernet. Wi-Fi operation and full firmware-version compatibility still need a dedicated test.

## Quick start: host on your own PC, Pi or NAS

Install Git and Python 3.11 or newer. No separate database or compulsory cloud services.

Linux/macOS/WSL:

```bash
git clone https://github.com/mikeatx79/P4G3RNET.git
cd P4G3RNET
cp config.example.toml config.toml
python3 -m pagerbbs
```

Windows PowerShell:

```powershell
git clone https://github.com/mikeatx79/P4G3RNET.git
cd P4G3RNET
Copy-Item config.example.toml config.toml
py -3 -m pagerbbs
```

The server listens on localhost TCP 2323 by default. On Linux/macOS/WSL, open a second terminal:

```bash
python3 client/reference_client.py 127.0.0.1 2323
```

On native Windows, use an ANSI-capable Telnet terminal such as PuTTY, host 127.0.0.1, port 2323, connection type Telnet. The reference Telnet client uses POSIX terminal APIs; the server itself runs on Windows. Stop it with Ctrl-C.

For accurate local daily resets on systems without IANA timezone data, install tzdata (otherwise UTC is used). For the Pager payload, install asyncssh. Use a Python virtual environment if needed:

```bash
python -m pip install tzdata asyncssh
```

SSH listens on TCP 2222 when enabled and asyncssh is installed. To permit key-only signup, set `[ssh] allow_key_registration = true` and `[security] open_registration = true`. Existing keys sign in automatically; new keys can create only new non-admin accounts, never claim an existing handle. Verify the server host key and never upload your private key.

```bash
ssh -p 2222 yourhandle@127.0.0.1
```

## Connect your Pager on your LAN

1. While the server is still loopback-only, set the sysop_handle in config.toml and register that exact account. Confirm sysop access BEFORE letting anyone else connect; a reserved handle doesn't prove ownership.
2. Find your server's private LAN IPv4 address (ipconfig on Windows, ip addr on Linux, network settings on macOS).
3. Stop the server. Enable SSH key enrollment if desired and disable Telnet in config.toml. Edit config.toml: under [ssh] set host to your actual LAN address, e.g. "192.168.1.50". Restart the server.
4. Allow incoming TCP 2222 from your trusted private LAN subnet only in the host firewall. Connect the Pager to the same network.
5. Follow the [Pager 2.x standard payload installation guide](client/pager/README.md). Build with `python tools/build_pager_payload.py` to get a complete `dist/P4G3RNET/` folder and ZIP. Install it under the Pager's Games payload directory, then enter the server's LAN IP and port 2222, plus its verified public host key. No separate graphics library download or custom launcher is needed.

**Security:** Telnet is plaintext, including passwords and messages. Use a unique BBS-only password. Do not forward TCP 2323 from your router or expose the BBS to the public internet. The Pager uses encrypted, pinned-host-key SSH and never needs a BBS password; Telnet is retained only for legacy terminals. Disable Telnet for a Pager-only instance. For remote access, use a trusted private network/VPN if available. See [SECURITY.md](SECURITY.md).

## Optional: Docker on an existing home server

Copy config.example.toml to config.toml (required). From your checkout:

```bash
docker compose up -d --build
docker compose logs -f bbs
```

The container runs unprivileged and persists the database and SSH host key in the named bbs_data volume. Ports are published on loopback by default. Register the sysop privately, then set BBS_BIND_IP to the host's actual private LAN IPv4 in your environment or untracked .env file and restart Compose to allow your Pager to connect. Configuration is mounted read-only; environment overrides the internal listener addresses for container networking.

```bash
docker compose down
git pull
docker compose up -d --build
```

Never use docker compose down -v unless you intend to destroy the BBS data. Back up config, database and host key before upgrading. Use one server process per database.

GitHub hosts code, the standard payload source and documentation, not live stateful TCP sessions. No paid hosting is required or recommended. See [deployment and backups](docs/deployment.md).

## Community network and distribution

The payload is fully source-distributed (Bash and Python, plus documentation and licenses); it contains no packaged binaries or bytecode and performs no runtime code download. The planned distribution channel is Hak5's official Pager payload library (`library/user/games/P4G3RNET/`), submitted once physical hardware testing is complete. The payload is only a client; the BBS remains a separately self-hostable server. An optional community-hosted hub could provide an accessible starting board without being required for independent boards.

Currently each board has its own database and local directory of other boards; traveling requires reconnecting to a different host/port. Cross-board echomail, shared payload synchronization, common player identity and inter-BBS door games are design goals, not yet implemented or wire-compatible with established BBS networks. We should implement and test encrypted public client access and explicit federation/legacy-network adapters before promoting a public hub. See [federation design](docs/federation-design.md).

## Tests and development

```bash
python -m venv .venv
# Activate the environment for your shell, then:
python -m pip install -e ".[dev]"
python -m pytest
```

Host tests cover the server and client protocol; the physical Pager has also been exercised over USB Ethernet. Full door-game playthroughs, Wi-Fi and endurance are still under test. For a no-dependency smoke test, follow the local quick start and log in twice.

## Documentation

- [Pager installation](client/pager/README.md)
- [Deployment](docs/deployment.md), [admin guide](docs/admin-guide.md), [security](SECURITY.md)
- [Architecture](docs/architecture.md), [L.O.R.P. game design](docs/game-design-lorp.md), [federation design](docs/federation-design.md) (planned)
- [Historical build status](docs/BUILD-STATUS.md), [sample session](docs/sample-playthrough.txt), [changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)

MIT — see [LICENSE](LICENSE) and [third-party notices](client/pager/THIRD_PARTY.md).
