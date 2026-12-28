# Changelog

## Unreleased — Pager SSH and readability

- Launch directly into the main BBS menu (no startup help or keyboard). Use Green/Red and named arrows on screen, highlight menu choices, show seven main destinations, open help only on hold Red, and open text entry only for actual text prompts.

- Pager uses stock OpenSSH and persistent key-only identity; pinned host verification, no BBS password.
- Opt-in, atomic SSH enrollment for new non-admin accounts; no claiming existing handles.
- Double-size 40x13 terminal; full-screen optional keyboard and native first-run handle picker.
- Large three-row D-pad menus, compact L.O.R.P. camp, paginated field guide.

— Pager BBS

## Unreleased — 2026-12-27

- Add local on-device help pages visible at startup and accessible by holding Red; open keyboard without the power button. Keep an always-visible controls footer.
- Report P4G3RNET terminal type to the server, add explicit six-button selectors to the BBS main menu and flagship L.O.R.P. game, including confirmations, target and amount selection. Keep conventional desktop hotkeys.
- Add BBS Help menu and regression coverage; hardware validation remains pending.

- Bundle the pinned MIT pagerctl.py dependency and licenses; add a reproducible source-only standard Games payload ZIP/folder builder. The client launches as P4G3RNET with no hard-coded live BBS endpoint. Document intended Hak5 submission and optional hub without claiming federation interoperability.

- P4G3RNET branding, free local and Docker hosting, private-network defaults.
- Pager 2.x UI takeover/release and pinned community Python graphics dependency; hardware validation pending.
- Corrected USB address, negotiation-only TCP EOF handling, fixed cell rendering, UTF-8 buffering, keyboard controls, and root-safe config parsing.
- Windows timezone fallback, SQL package data, Docker config/persistence and single-process listener fixes.

All notable changes are recorded here.

## 0.1.4 — 2026-09-14 (second security deep-dive + correctness pass)

A second, deeper review (security + correctness) after 0.1.3, closing a
critical SSH impersonation gap and a batch of gameplay/economy bugs before
public testing.

### Security
- **Critical: SSH is now public-key ONLY and accepts only keys already
  registered to an account.** Previously the SSH layer would accept a merely
  *offered* public key, so anyone who knew a user's public key (a public value)
  could log in as them. Now returning `True` only for a registered key makes
  `asyncssh` require and verify the client's signature (proof of possession)
  before the session starts. No SSH password / keyboard-interactive path
  (`transport/ssh.py`; `server.key_registered`).
- **Pre-auth per-IP SSH handshake counter** — bounds SSH connection floods
  before a session (and the session Gate) exists.
- **Per-user content-write throttle** on every write path — mail, board posts,
  payloads, one-liners, directory entries, and paging (`server.RateLimiter`,
  `Session.throttled`; `[security] writes_per_window` / `write_window_seconds`).
- **One live session per account** — blocks a concurrent-login race that could
  duplicate game turns / credits (`presence.find_uid`).
- **`sysop_handle` config** — a public board can no longer have sysop seized by
  the first caller; only the configured handle is granted sysop (falls back to
  first-registrant when unset). Minimum password length raised 4 → 8. The line
  editor now also rejects C1 control bytes (U+0080–U+009F).
- **Bounded telnet subnegotiation buffer** (`_MAX_SB`) — a client can't grow it
  without terminating the negotiation (DoS). Sanitized the telnet terminal type.
- **Color-code stripping extended** to the last user-authored surfaces that
  missed it in 0.1.3: taglines, and directory `host` / `added_by`.

### Correctness / gameplay
- **Darknet Market** buff was a no-op (`weapon_tier + 0`) — now actually
  upgrades the payload tier (or pays out if maxed).
- **Cold Wallet interest** is capped (`min(bank//10, 100_000)`) so it can't
  compound to absurd totals.
- **Class skill mastery now scales combat** — Red Team payload and RF-Wizard
  harden grow with the class skill instead of a flat bonus.
- **Nightly scheduler is idempotent per day** (startup catch-up + the timed run
  can't double-tick NPC simulation / news).
- **Phreak PvP bank-skim** activated (was dead code); **DJ dB** now has real
  downside (was strictly positive-EV).
- Fixed a regression that left `App._servers` / `_scheduler_task` unset, which
  would have crashed `serve()` with `AttributeError`.

### Docs / config
- SECURITY.md, README, admin-guide, and `config.example.toml` updated for the
  SSH key-only + register-over-telnet flow, `sysop_handle`, and the write
  throttle. Removed the now-inaccurate `allow_password_auth` / `allow_pubkey_auth`
  config fields (SSH auth method is fixed).
- `pytest-asyncio` added to the `dev` extra (the suite runs in `asyncio_mode = auto`).
- Tests: **50 pass** (added `test_boards`, `test_payloads`, `test_security`, and
  a `test_fixes` suite pinning each fix above); live telnet + SSH smoke
  re-verified — an unregistered SSH key is refused.

## 0.1.3 — 2026-09-14 (security hardening + publication prep)

Full review with a security deep-dive, and docs made publication-ready.

### Security
- **Enforce auth-attempt rate limiting** (was configured but unused): a per-IP
  sliding-window failed-login limiter with a temporary block, applied across
  reconnects for telnet and SSH (`server.AuthLimiter`, wired in the login flow).
- **Input-flood cap**: the per-session keystroke queue is now bounded
  (`MAX_PENDING_KEYS`); excess input is dropped instead of growing memory.
- **Terminal color-code injection fixed**: user-authored text (mail, boards,
  chat, pages, one-liners, payload names/descriptions, directory entries) has
  BBS pipe codes stripped before display (`terminal.strip_pipes`). Raw control
  bytes were already impossible via the line editor.
- **SSH username sanitized** before it's ever echoed (it's attacker-controlled).
- Added `SECURITY.md` (threat model, protections, operator notes, reporting) and
  a Security section in the README. Confirmed: no `eval`/`exec`/shell, all SQL
  parameterized, secrets gitignored, runs non-root.

### Docs / publication
- Corrected the "host on your Pager" idea: the Pager is a **client only** (old
  chipset, ~2h battery); the server runs on a small VM. Reframed the hardware
  mods doc as deferred community ideas (per direction).
- README, CONTRIBUTING, and deploy docs verified for a first-time user.
- Tests: 41 pass (added auth-limiter, strip-pipes, input-flood tests).

## 0.1.2 — 2026-09-13 (payload library, network, open-source posture)

Community + federation groundwork:

- **Payload Library** — the classic file area reimagined for sharing Pager
  payloads: publish (paste/type), browse by category (Hak5 categories), view/copy,
  download counts, owner/sysop delete. Text-only, nothing executed server-side,
  with a "review before running" warning throughout.
- **BBS Network directory** — browse and "travel" to other Pager BBSes; boards
  self-list when `[bbs].public_host` is set. First layer of federation.
- **Open-source posture** — `CONTRIBUTING.md` (host your own, join the network,
  add games) and README updates; MIT, ready to extract to its own repo.
- **Design docs** — `docs/federation-design.md` (a network of self-hosted boards:
  directory → payload/echo sync → inter-BBS league / central door server, with
  SSH-key portable identity and a security model) and
  `docs/hardware-mods-ideas.md` (Bluetooth keyboard, GPS wardrive-to-earn,
  Ethernet self-hosting, Sound, and Mesh con-mode play).
- Tests: 38 pass (added payloads + directory).

## 0.1.1 — 2026-09-13 (classic BBS features)

Added the classic BBS pillars that were missing from 0.1.0:

- **Public message boards / forums** — five seeded areas (General, Hak5 &
  Hacking, L.O.R.P. Strategy, For Sale/Trade, Feedback), post/read with reply
  threading.
- **Live chat room (teleconference)** — multi-user line chat over the presence
  layer, with join/leave notices.
- **Bulletins** — sysop announcements shown at logon; sysop can post new ones.
- **User list + last callers** — directory of who's online now and recent logins.
- **Comment to sysop** — a one-key feedback path in the mail screen.
- **Two more games** — Hangman (hacker words) alongside CTF Coinflip, so the
  Games menu now lists L.O.R.P. + three others.
- Tests: 36 pass (added boards + bulletins); transcript regenerated to show the
  new menus, bulletins, and a board post/read.

## 0.1.0 — 2026-09-13 (initial build)

First working release: a complete multiplayer BBS + door-game server and the
flagship game, built from the research below.

### Added — server
- Async (asyncio) BBS server reachable over **telnet** (stdlib only) and
  **SSH** (optional asyncssh), sharing one transport-agnostic terminal layer
  (ANSI rendering, pipe colors, box drawing, UTF-8/CP437/ASCII, key decoding).
- Accounts: register/login, scrypt-hashed passwords, and **SSH public-key
  auto-login + key binding** (passwordless play, ideal for the Pager).
- BBS features: main menu, account/terminal settings, who's-online + user
  paging, inter-user mail, the daily news "Wall of Sheep", one-liner wall.
- SQLite (WAL) behind a thin async data-access layer (Postgres-ready);
  per-IP connection gating; idle timeout; nightly scheduler with startup
  catch-up; graceful shutdown.

### Added — L.O.R.P. (Legend of the Red Pineapple)
- A complete LORD-style door: 12-level curve, mentors/Dojo, the Grid (PvE with
  auto-run + death + lazy daily reset), gear & hardening shops, the Cold Wallet
  (bank + 10%/day interest), Repair Bench, PvP (pwn), the Lounge (romance +
  Forks), DJ dB, Modules, PINEAPPLE secret codes, and the boss fight.
- A **nightly NPC "ghost operator" simulation** (incl. a rival) so a small
  player base still feels alive; leaderboard + in-game news.
- A second door (**CTF Coinflip**) proving the plugin API, and dropfile
  generators (DOOR32.SYS/DORINFO1.DEF/DOOR.SYS) for future external-door interop.

### Added — clients & ops
- Pager `pagerctl` framebuffer client (telnet + ANSI VT emulator + D-pad/A/B +
  on-screen keyboard) with `payload.sh`/`pagerctl.sh` packaging *(needs
  on-device validation; the VT emulator is unit-tested)*.
- Portable desktop client (`client/reference_client.py`).
- Dockerfile + hardened docker-compose; docs: architecture, deployment (Oracle
  free tier), game design, admin guide; a sample playthrough transcript.

### Verified
- 34 pytest tests pass; live telnet AND ssh both serve the banner + login;
  scripted full register→play→relogin playthrough (`docs/sample-playthrough.txt`).

---

## 2026-09-13 (vision + payload research)
- Captured Mike's clarified vision: an always-available Pager BBS of
  classic-style door games (daily limits, turn-based, light async
  multiplayer, limited concurrent-user interaction), with **original parody
  games** (e.g. "Legend of the Big Pineapple") to sidestep IP instead of
  copying LORD, plus redistributable GPL doors like Usurper.
- Added research doc `2026-09-13-pager-payload-capabilities-and-patterns.md`
  (library-by-example) after reading the Doom port, pagerctl, the bootloader,
  and the official Hak5 payload library.
- Key payload findings: two UI worlds (stock `LOG` line-log + dialogs vs
  `pagerctl` framebuffer apps); the built-in font is 80 columns at scale 1;
  A=green/B=red; apps take the framebuffer by stopping `pineapplepager` and
  restore it via `trap ... EXIT`; deps install with `opkg -d mmc`; the
  bootloader discovers apps that ship a `pagerctl.sh`; an active game scene
  already exists (Tetris, Space Invaders, Doom, etc.).
- Design updates: client is now recommended as a **pagerctl app** (80-col
  built-in font or ~53-col PressStart2P), packaged with `payload.sh` +
  `pagerctl.sh`; hosting guidance corrected — a BBS is a long-lived stateful
  service, so **serverless does not fit**; recommend a free-tier always-on VM
  (Oracle Cloud Always Free first).
- Added research doc `2026-09-13-bbs-features-then-and-now.md` (classic BBS
  features vs the modern telnet/SSH revival) and folded its recommendations
  into the design as a "BBS features to build" section: daily-turn loop,
  async server-authoritative persistent world, single-hotkey menus, the
  social trio (leaderboards / in-game mail / async PvP) with NPC stand-ins,
  on-device notifications as the modern "Bard," and the DOOR32.SYS dropfile
  ABI for later interoperability. Added ENiGMA½ (Node.js) as a server option
  and the closest analog for building our own door engine.

## 2026-09-13 (revision)
- Grounded the design in Mike's two public Pager payloads
  (`hak5-pager-wigle-uploader`, `hak5-pager-ble-scanner`).
- Key correction: the D-pad already arrives as ANSI arrow-key escape
  sequences on stdin (his wigle payload decodes DOWN as `\x1b[B`), so
  terminal control mapping is partly free.
- Clarified that the stock `LOG` output is a line-oriented scrolling log
  (not a cursor-addressable grid), so authentic ANSI door rendering needs a
  framebuffer terminal.
- Added a simpler client option: reuse an existing framebuffer VT
  (fbterm/kmscon) + ssh client, before writing a custom pagerctl emulator.
- Documented the real payload install path
  (`/mmc/root/payloads/user/general/<Name>/payload.sh`, menu:
  Payloads -> User -> General) and runtime `opkg` install pattern.

## 2026-09-13
- Initial feasibility study and architecture design created
  (`2026-09-13-pager-bbs-door-games-design.md`).
- Researched: Pager hardware/OS, its payload UI + `pagerctl` graphics/button
  library, game licensing (Usurper GPL vs LORD owned by Metropolis),
  Synchronet/GameSrv hosting options, and SSH/RLogin authentication.
- Key finding: controls and connectivity are easy; the 480×222 screen vs the
  80×24 door-game canvas is the real constraint and drives the need to port
  open-source games to a narrow layout.
- No code written yet — decision pending (see design doc §10).
