# Pager BBS — build status & roadmap

> Historical September 2026 report. For the December firmware 2.x client,
> LAN-only deployment and current validation status, see the [README](../README.md)
> and [changelog](../CHANGELOG.md). Prior test totals below are not a new run.

**v0.1 is complete and verified.** A full multiplayer BBS with SSH + telnet, the
flagship game L.O.R.P., two more games, the Pager client, tests, Docker, and
docs. 50 tests pass; live telnet and SSH both serve; a sample playthrough is in
`docs/sample-playthrough.txt`.

## Legend
- [x] done and verified   - [~] done, needs on-device validation   - [ ] future

## Milestone 1 — Foundation
- [x] Project skeleton, package layout, MIT license, .gitignore, README, config

## Milestone 2 — Server core
- [x] config, logging, terminal (ANSI/pipe/box/responsive), keypress decoder
- [x] async SQLite (WAL) data-access layer
- [x] transport-agnostic terminal; telnet (IAC/NAWS/TTYPE); SSH (asyncssh)
- [x] session lifecycle; server wiring; per-IP gating; graceful shutdown

## Milestone 3 — BBS features
- [x] register/login; scrypt passwords; SSH-key auto-login + binding
- [x] main menu, account/settings (charset/color), presence (who's online + paging)
- [x] inter-user mail; daily news (Wall of Sheep); one-liner wall
- [x] **message boards** (forums, threaded); **chat room** (teleconference)
- [x] **bulletins** (logon announcements); **user list + last callers**
- [x] **comment to sysop**; two extra doors (Hangman, CTF Coinflip)
- [x] nightly scheduler + startup catch-up

## Milestone 4 — Door framework + L.O.R.P.
- [x] Door interface + registry
- [x] L.O.R.P.: 12-level curve, mentors/Dojo, the Grid (auto/single) + death
- [x] gear/hardening shops, Cold Wallet (interest), Repair Bench
- [x] PvP (pwn), Lounge (romance/forks), DJ dB, Modules, PINEAPPLE codes
- [x] boss fight; leaderboard; in-game news
- [x] NPC "ghost operator" world simulation (keeps a small base alive)
- [x] second door (CTF Coinflip) proving the plugin API

## Milestone 5 — Client + packaging
- [x] portable desktop client (`client/reference_client.py`)
- [~] Pager pagerctl client (`client/pager/`) — VT emulator unit-tested;
      framebuffer/button glue needs on-device validation
- [x] payload.sh + pagerctl.sh packaging; on-screen keyboard
- [x] SSH-key passwordless path (server side); [ ] wire ssh into the Pager client

## Milestone 6 — Tests, Docker, deploy, docs
- [x] 34 tests (terminal, keys, config, auth, combat, model, VT, dropfiles,
      full register→play→relogin integration)
- [x] Dockerfile + docker-compose.yml (hardened)
- [x] architecture, deployment (Oracle free tier), game-design, admin docs
- [x] dropfile interop (DOOR32.SYS/DORINFO1.DEF/DOOR.SYS)
- [x] end-to-end verification: live telnet + ssh banner; sample playthrough

## What's verified here vs. needs hardware
- **Verified in this environment:** the whole server + all three games over
  telnet AND ssh (real sockets), 50 automated tests, a scripted full playthrough.
- **Needs a physical Pager:** the `pagerctl` framebuffer rendering + button
  mapping in `client/pager/` (the ANSI VT emulator it relies on is unit-tested;
  the device glue is thin). Cross-compile note: none needed — it's pure Python
  (`opkg -d mmc install python3`) atop the community `pagerctl` shared library.

## Milestone 7 — Community & network (v0.1.2)
- [x] Payload Library (publish/browse/view/download, text-only, warned)
- [x] BBS Network directory (travel to other boards; self-list via public_host)
- [x] Open-source posture: CONTRIBUTING.md, README host-your-own/join-network
- [x] Design docs: federation (network of boards), hardware mods (GPS/Eth/Sound/Mesh)

## Milestone 8 — Security review & publication prep (v0.1.3)
- [x] Full review + security deep-dive (no eval/exec/shell; parameterized SQL)
- [x] Enforce auth-attempt rate limiting (per-IP, sliding window + block)
- [x] Cap the per-session keystroke queue (input-flood DoS protection)
- [x] Strip BBS color codes from user text (terminal-injection prevention)
- [x] Sanitize the SSH-provided username before display
- [x] SECURITY.md + README security section; secrets gitignored; non-root Docker
- [x] Corrected Pager-as-host docs (client only); deferred hardware mods
- [x] 41 tests pass; live telnet + ssh smoke re-verified

## Milestone 9 — Second security deep-dive + correctness pass (v0.1.4)
- [x] **SSH is public-key ONLY and accepts only registered keys** — closes an
      impersonation gap where merely *offering* someone's public key could log
      in as them; asyncssh now verifies signature/possession (`transport/ssh.py`)
- [x] Pre-auth per-IP SSH handshake counter (bounds floods before a session)
- [x] Per-user **content-write throttle** on every write path (mail, boards,
      payloads, one-liners, directory, paging) — anti-spam / disk-fill
- [x] **Single live session per account** (blocks a concurrent-login race that
      could duplicate turns/creds)
- [x] `sysop_handle` config — a public board can't have sysop seized by the
      first caller; min password raised 4→8; C1 control chars rejected in input
- [x] Bounded telnet subnegotiation buffer; strip color codes from ALL
      user-authored display (taglines, directory host/added_by included)
- [x] Correctness: Darknet Market buff (was a no-op), Cold Wallet interest cap,
      class-skill combat scaling, idempotent nightly scheduler, DJ dB downside,
      Phreak PvP bank-skim
- [x] Fixed a regression that left `App._servers` unset (would crash `serve()`)
- [x] Docs/config aligned (SSH key-only flow, `sysop_handle`, write-throttle);
      `pytest-asyncio` added to dev extras
- [x] 50 tests pass (added boards, payloads, security, and v0.1.4-fix suites);
      live telnet + ssh smoke re-verified (unregistered SSH key refused)

## Next ideas (not started)
- [ ] Federation Layer 2/3: signed payload/echo sync + inter-BBS L.O.R.P. league
- [ ] Bluetooth/USB keyboard passthrough in the Pager client
- [ ] GPS wardrive-to-earn bridge; coarse "nearby operators"
- [ ] Mesh transport (con-mode offline play) — same league packets, different pipe
- [ ] Wire SSH (dbclient) into the Pager client; web/websocket terminal
- [ ] Extract to its own GitHub repo (`pager-bbs`) for the public launch
