# Pager BBS 📟🍍

A lightweight, scalable, multiplayer **BBS and door-game server** for the
**Hak5 WiFi Pineapple Pager** — and for any telnet/SSH terminal. It hosts
turn-based, asynchronous, persistent-world door games in the classic 1990s
style, reachable over an encrypted SSH connection or plain telnet.

Its flagship game is **L.O.R.P. — Legend of the Red Pineapple**, an original
homage to *Legend of the Red Dragon* rebuilt for a tiny screen, two buttons,
and a pineapple-flavored hacker world.

> Status: **v0.1 — working and verified.** The server (telnet + SSH), the
> flagship game, a second game, the Pager client, tests, Docker, and docs are
> all in place. 50 tests pass and both transports serve live. See a real
> session in [`docs/sample-playthrough.txt`](docs/sample-playthrough.txt) and
> the roadmap in [`docs/BUILD-STATUS.md`](docs/BUILD-STATUS.md). The one piece
> that needs a physical Pager to validate is the framebuffer client glue in
> [`client/pager/`](client/pager) (its ANSI emulator is unit-tested).

---

## Features

Classic BBS, rebuilt for a pocket screen and many users:

- **Door games** with a plugin framework: **L.O.R.P. (Legend of the Red
  Pineapple)** plus Hangman and CTF Coinflip.
- **Payload Library** — publish and grab Pager payloads (the classic file area,
  reimagined for the Hak5 community).
- **BBS Network directory** — travel to other Pager BBSes; built toward a
  federated network of self-hosted boards.
- **Message boards** (forums with reply threads) and a **live chat room**.
- **Private mail**, **comment to sysop**, a **daily news bulletin** (the Wall of
  Sheep), sysop **bulletins**, and a **one-liner wall**.
- **Who's online**, **user-to-user paging**, and a **user list / last callers**.
- Accounts with hashed passwords and **SSH public-key auto-login** (no typing on
  the Pager); per-user terminal settings (UTF-8/CP437/ASCII, color).
- Telnet + SSH, SQLite storage, per-IP limits, nightly maintenance.

## Why it exists

Door games were the killer app of dialup BBSes: a fixed number of turns per
day, a persistent shared world, and asynchronous player-vs-player drama that
made you log in every single day. That loop is a perfect fit for a device you
glance at — like the Pager. This project rebuilds that loop for modern,
always-on, encrypted, multi-user hosting, with original games so there are no
licensing problems.

The full rationale, hardware analysis, and research live in [`docs/`](docs):
- [`docs/2026-09-13-pager-bbs-door-games-design.md`](docs/2026-09-13-pager-bbs-door-games-design.md) — feasibility + architecture
- [`docs/2026-09-13-bbs-features-then-and-now.md`](docs/2026-09-13-bbs-features-then-and-now.md) — what made BBSes sticky
- [`docs/2026-09-13-pager-payload-capabilities-and-patterns.md`](docs/2026-09-13-pager-payload-capabilities-and-patterns.md) — how Pager payloads work

## Design principles

- **Zero required dependencies for telnet.** The core runs on the Python 3.11
  standard library alone (`asyncio`, `sqlite3`, `tomllib`). SSH is one optional
  package (`asyncssh`).
- **Async, single-process, scales to many idle terminals.** Turn-based play is
  I/O-bound; one small always-free VM holds a large, mostly-idle player base.
- **SQLite first, Postgres-ready.** A clean data-access layer means the cheap
  default scales up without a rewrite.
- **Secure by default.** Rate limiting, input-flood caps, idle timeouts,
  hashed passwords, SSH key login, non-root, parameterized SQL.
- **Small, documented, first-principles code** you can read end to end.

## Quickstart (telnet, no install)

```bash
cd projects/pager-bbs
cp config.example.toml config.toml          # edit if you like
python3 -m pagerbbs                          # starts telnet on :2323
# in another terminal:
telnet localhost 2323                         # or: nc localhost 2323
```

To enable encrypted SSH as well:

```bash
pip install asyncssh
python3 -m pagerbbs                            # telnet :2323 + ssh :2222
```

SSH login is **public-key only**, and only accepts keys already registered to an
account — so nobody can log in as you by merely knowing your public key. Because
there is no SSH password prompt, first-time users register **over telnet**, then
open **Account → SSH keys** and paste their public key
(`cat ~/.ssh/id_ed25519.pub`). After that, SSH logs you straight in with no
typing — ideal for the Pager:

```bash
ssh -p 2222 yourname@localhost                 # auto-login once your key is registered
```

## Project layout

```
pager-bbs/
├── pagerbbs/              # the server (Python package)
│   ├── __main__.py        # entrypoint: python3 -m pagerbbs
│   ├── config.py          # TOML + env config
│   ├── db.py  schema.sql  # SQLite (WAL), migrations, data-access layer
│   ├── terminal.py keys.py# ANSI rendering + keypress parsing
│   ├── session.py         # a connected user, transport-agnostic
│   ├── transport/         # telnet.py (stdlib) + ssh.py (asyncssh)
│   ├── auth.py accounts.py# registration, login, password + SSH-key auth
│   ├── screens/           # login, main menu, who's-online, mail, news
│   ├── news.py mail.py presence.py scheduler.py
│   └── doors/             # door-game framework
│       ├── base.py registry.py
│       └── lorp/          # Legend of the Red Pineapple
├── client/
│   ├── pager/             # the Pineapple Pager client (pagerctl app + payload)
│   └── reference_client.py# portable test client that drives the BBS
├── tests/                 # unit + integration tests
├── tools/                 # seeding / admin helpers
├── docs/                  # design, research, architecture, deploy, game design
├── Dockerfile docker-compose.yml
└── config.example.toml
```

## Deployment

Designed to run always-on for ~free. See
[`docs/deployment.md`](docs/deployment.md) — the recommended host is **Oracle
Cloud Always Free** (Arm), with Docker or a systemd unit, firewall setup, and
the scaling path to many users.

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — how the system fits together
- [`docs/game-design-lorp.md`](docs/game-design-lorp.md) — L.O.R.P. mechanics
- [`docs/deployment.md`](docs/deployment.md) — free-tier hosting + scaling
- [`docs/federation-design.md`](docs/federation-design.md) — the network of boards
- [`docs/hardware-mods-ideas.md`](docs/hardware-mods-ideas.md) — community & future ideas (deferred)
- [`SECURITY.md`](SECURITY.md) — security model & reporting
- [`docs/admin-guide.md`](docs/admin-guide.md) — running it as a sysop
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — host your own, join the network, add games
- [`docs/BUILD-STATUS.md`](docs/BUILD-STATUS.md) — roadmap & what's verified
- [`docs/sample-playthrough.txt`](docs/sample-playthrough.txt) — a real session

## License

MIT (this repo's original code, including L.O.R.P.). Bundled third-party doors
keep their own licenses. See [`LICENSE`](LICENSE).
