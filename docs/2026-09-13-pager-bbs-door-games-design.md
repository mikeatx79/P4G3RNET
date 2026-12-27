# Pager BBS: LORD/Usurper-style door games on the Hak5 WiFi Pineapple Pager

**Status:** Feasibility study / design (exploration, not yet a build)
**Date:** 2026-09-13 (revised same day after reviewing Mike's real payloads)
**Owner:** Mike
**Scope note:** This is a *new, separate project* from the finance Pipeline. It lives here only because a branch was provisioned on this repo. When it graduates from "curious if we could" to "let's build it," it should get **its own GitHub repo** (matching Mike's existing one-repo-per-payload convention, e.g. `hak5-pager-wigle-uploader`, `hak5-pager-ble-scanner`), with its own README + CHANGELOG.

---

## 1. Verdict

**Yes, this is buildable — and the idea is sound.** The Pager is a full Linux (OpenWrt) computer with root SSH, a package manager, WiFi client mode, a framebuffer, and a documented button/graphics library. A classic BBS + door games already run in Docker with encrypted logins. Nothing here is a research problem.

**The real work is not connectivity, authentication, or controls — it is the screen.** A classic door game is drawn as **80 columns × 24 rows** of text with cursor positioning and ANSI color. The Pager screen is **480 × 222 pixels**, and the stock payload output surface (`LOG`) is a **line-by-line scrolling log**, not a cursor-addressable grid. So authentic door rendering needs a real framebuffer terminal, and wide games want porting to a narrow layout. That is exactly the "specifically ported for the screen" work you guessed at.

**Recommended shape:** a small **BBS server in Docker** (host it on `eve`, ~$0 marginal cost) plus a **Pager terminal client** delivered as a payload. Authenticate with an **SSH key baked onto the device** so nobody types a password with a D-pad.

---

## 1a. Product vision (clarified 2026-09-13)

The goal is a small, always-available **Pager-native BBS** that Pineapple Pager owners reach over SSH/telnet to play **door games in the classic style**: limited activity per day, turn-based, with light asynchronous multiplayer and limited interaction between users who happen to be online together. Open to a broad slate of games, each developed, modified, or recreated to fit the Pager's screen and controls.

- **Original parody games instead of copying protected ones.** Recreate the *feel* of LORD as an original game — e.g. **"Legend of the Big Pineapple"** — so there is no IP problem and the game is designed for ~53×24 and two buttons from day one. Same approach for any classic whose rights are not clean. (Seth Robinson, LORD's author, literally advises this.)
- **Ship redistributable real doors too.** Usurper (GPL) and other GPL/freeware doors can run as-is alongside the parody originals.
- **Keep the BBS feel:** daily turn/energy limits, a persistent shared world, player-vs-player and player-vs-world interaction, a message/one-liner wall, leaderboards, and a "who's online" presence.
- **Two companion research docs feed this design:**
  - `2026-09-13-pager-payload-capabilities-and-patterns.md` — what a Pager payload can do and the exact coding format, learned from real payloads including the Doom port.
  - `2026-09-13-bbs-features-then-and-now.md` — which classic BBS features drove engagement and what the modern telnet/SSH revival changed, to decide which features to build.

---

## 2. What the Pager actually is (hardware + software reality)

| Attribute | Detail | Why it matters |
|---|---|---|
| SoC | 580 MHz MIPS 24K (mipsle / little-endian) | Plenty for a text terminal; binaries must be **cross-compiled** for `mipsle`, not built natively |
| RAM | 256 MB DDR2 | Fine for a lean client |
| Storage | 4 GB eMMC + 128 MB SPI; persistent `/mmc/root/...` | Payloads live in `/mmc/root/payloads/...`; loot/state under `/mmc/root/...` |
| OS | OpenWrt (Linux), root via SSH at `root@172.16.52.1` | Standard Linux tooling; `opkg` package repo available |
| Display | **2.4" TFT, 480 × 222 px, 16-bit color (RGB565), 221 PPI** | **The core constraint.** See §3 |
| Controls | **4-way D-pad + A + B + Power** buttons (RGB-lit) | Only ~6 usable inputs. See §4 |
| Extras | RGB LEDs, PWM buzzer, vibration motor | Fun game feedback: flash red + buzz on combat |
| Radios | Dual WiFi (2.4/5/6 GHz), BT 5.2; client iface is **`wwan`** | **WiFi client mode** = the Pager joins your network and reaches the BBS over TCP |
| Power | 2000 mAh LiPo, USB-C | Session-length play is fine |
| Web UI | "Virtual Pager" at `http://172.16.52.1:1471/` mirrors screen + buttons and has a terminal | Great for provisioning/pairing with a *real* keyboard, and for testing |

### How payloads actually behave (grounded in Mike's `wigle-uploader` and `ble-scanner`)

Payloads are plain `#!/bin/bash` scripts with a metadata header, installed at `/mmc/root/payloads/user/general/<Name>/payload.sh` (`chmod +x`) and launched from the device menu under **Payloads → User → General → <Name>**. Inside a payload you have:

- **`LOG "text"` — the screen output primitive.** It appends a line to a **scrolling on-screen log**. This is line-oriented: it cannot reposition the cursor or paint ANSI art. (Both example payloads do all their display via `LOG`.)
- **Raw terminal input on stdin.** `read -rsn1 key` reads a single keypress, and the **D-pad arrives as standard ANSI arrow escape sequences** — the wigle payload explicitly matches DOWN as `$'\x1b[B'` (so UP/LEFT/RIGHT are `\x1b[A` / `\x1b[D` / `\x1b[C`). **This is the key finding:** at the bash/terminal layer, the D-pad already *is* arrow keys, for free.
- **Runtime package installs.** `opkg update && opkg install <pkg>` works mid-payload (the examples install `curl` and `bluez-utils` on demand). For installs that must survive reboots/space pressure, use the persistent form `opkg install -d mmc <pkg>`.
- **DuckyScript helper commands** alongside bash: `LIST_PICKER`, `TEXT_PICKER` (free-text entry), `NUMBER_PICKER`, `CONFIRMATION_DIALOG`, `PROMPT`, `WAIT_FOR_INPUT` (returns `A/B/UP/DOWN/LEFT/RIGHT`), plus `LED`, `VIBRATE`, `RINGTONE`. These prove on-device text entry and button capture are first-class, but they are menu/dialog widgets, **not** a scrolling ANSI terminal.
- **`pagerctl` (community library, `pineapple-pager-projects/pineapple_pager_pagerctl`).** Double-buffered framebuffer at 480×222 RGB565, bitmap **and TrueType** fonts, image drawing, and a button event queue (blocking + non-blocking, press/release, named A/B/Power/D-pad). C and Python bindings. Coexists with the stock UI (stop/start via `/etc/init.d/pineapplepager`). **This is what a full-screen terminal client would use for rendering.**

The takeaway: **input is already a real terminal (arrows as escapes, single-key reads); output is the missing half** — `LOG` cannot paint a cursor-addressed 80×24 screen. That asymmetry decides the client design (§6).

---

## 3. The screen problem (the crux)

A door game's canvas is **80×24 characters** of CP437 text with ANSI color and cursor moves. To show that on 480×222:

- **Fit 80 columns → 480 / 80 = 6 px per character wide.** A 6×8 or 6×9 bitmap font gives ~80×24. On a 221 PPI panel it is *sharp but tiny* (~0.7 mm per glyph). Legible up close; tiring for long sessions.
- **Legible font → fewer columns.** A ~9-px font gives ~53×24, comfortable to read but **narrower than 80**, so any game that hard-assumes 80 columns will wrap/break unless modified.

And because the stock `LOG` surface is line-only, none of this renders through a normal payload — you need a **framebuffer terminal** that understands ANSI cursor positioning (see §6).

Three honest options, in increasing effort and quality:

1. **Tiny 80-col font, no game changes.** Fastest. Authentic ANSI art. Small text.
2. **Legible reduced-width viewport + pan/scroll.** D-pad pans a virtual 80-col screen. Cheap to build, but stealing the D-pad for panning fights gameplay.
3. **Port the game to a narrow, Pager-native layout.** Modify the (open-source) game to draw ~50–60 columns, trim menu prose, and simplify full-screen ANSI intros. **This is the "specifically ported" work**, and it produces the best result. Feasible only where we have source (see §5).

**Recommendation:** prove the pipeline end-to-end with option 1, then invest in option 3 for the one or two games you care about most.

---

## 4. The controls problem (smaller than it looks)

Door games are overwhelmingly **single-keypress, menu-driven**: `(A)ttack (H)eal (R)un`, press `Y/N`, Enter to continue. And per §2, **the D-pad already emits arrow-key escapes at the terminal layer**, so half the mapping is free:

- **D-pad → arrow keys** already, natively (`\x1b[A/B/C/D`). Games that use arrows just work.
- **A → Enter / confirm**, **B → Esc / back / "no"** (map the A/B keycodes, or use `pagerctl`'s named button events).
- **On-screen keyboard (OSK)** overlay for the rare cases that need real letters or text (character name, occasional free-text). D-pad moves a cursor over an alpha grid, A selects, B backspaces. The stock `TEXT_PICKER` already proves this interaction is acceptable.

A good default: A/B/D-pad drive 95% of play; a hold-A (or dedicated menu) pops the OSK when a text field is focused. Controls are not the bottleneck — this genre was practically designed for a joystick and two buttons.

---

## 5. Games and licensing (read this before shipping anything)

This is where "LORD and Usurper" split apart legally:

| Game | Source | License / rights | Recommendation |
|---|---|---|---|
| **Usurper** (rickparrish port, v0.20e) | Free Pascal (Lazarus/FPC) | **GPLv2+** — genuinely free/redistributable and **source is available**, so it can be *ported to a narrow layout* | **Ship it.** Best flagship because we can modify its width/menus |
| **LORD (original)** | DOS binary | **Owned by Metropolis Inc** (Seth Robinson sold all his door games in 1998). **Not freely redistributable.** | Do **not** bundle the DOS game/content without a license |
| LORD JS re-implementation (Synchronet `xtrn/lord`, "Deuce") | JavaScript, ships with Synchronet | Re-creates LORD gameplay/content; **IP status is murky** | Usable to *try*, but understand the risk before making it public |
| **LORD2** (rickparrish) | open-source project | Derives from Metropolis-owned LORD IP; treat cautiously | Same caution as above |
| Legend of the Green Dragon (LotGD) | PHP, open source | Free/open, but **web game, not a BBS door** | Different animal; mention only as an alt |

Seth Robinson's own advice to porters: since he no longer owns LORD, either ask Metropolis, or **"make a similar game that is different enough."** For the Pager that is attractive — an **original LORD-style game designed from scratch for 53×24 and two buttons** would be the cleanest legally *and* the best fit.

**Bottom line:** ship **Usurper (GPL)** and other redistributable doors immediately; treat **LORD specifically** as "license it, or clone it," not "copy it."

---

## 5b. BBS features to build (what makes it sticky)

From the companion research (`2026-09-13-bbs-features-then-and-now.md`), the mechanics that actually drove decades of engagement — and that fit a glance-and-go handheld:

- **Daily turn/energy budget** as the core loop (LORD's forest-fights). The single most proven retention mechanic, and ideal for short pager sessions. Keep the daily limit as *intentional flavor*, not scarcity.
- **Fully asynchronous, server-authoritative, persistent world.** One live game state; players act on each other while offline; a **daily news bulletin** on login surfaces the drama. Never require real-time co-presence (that is exactly the part of Usurper that fits a pager worst).
- **Single-hotkey actions in a shallow menu tree.** No free-text for the core loop; reserve typing for optional flavor with quick-reply presets. This is what makes two buttons + a D-pad enough.
- **The sticky social trio:** leaderboards, lightweight in-game mail, and async PvP — with **NPC stand-ins** so a small early player base still feels alive.
- **On-device notifications as the modern "Bard":** the Pager's LED/vibration/buzzer can ping "turns refreshed" or "you were attacked/married/robbed" — the daily re-engagement hook.
- **LORD's drama engine** (marriage/flirt/rivalry announced publicly in the daily news) is the emergent-story layer — cheap in bandwidth, huge for retention. It is the heart of **"Legend of the Big Pineapple."**
- **Interoperability, later:** speak the **DOOR32.SYS dropfile ABI** over SSH/telnet so the engine can slot into Synchronet/Mystic/ENiGMA½/WWIV and eventually plug into central door networks (**DoorParty/BBSLink**) for instant cross-BBS reach — favor that central-server model over legacy InterBBS packet leagues.
- **Skip** (poor fit for this device): file libraries/ratios, heavy echomail text, full 80×25 ANSI art, and emulated DOS doors as the *primary* UX (keep those as an optional "classics wing").

---

## 6. Recommended architecture

```
  ┌─────────────────────────┐        WiFi client mode (wwan)     ┌──────────────────────────────┐
  │  Hak5 Pineapple Pager    │  ── TCP over your LAN/Internet ──  │  BBS host (Docker on eve)      │
  │                          │                                    │                                │
  │  Pager terminal (payload)│      SSH (key auth, encrypted)     │  Synchronet  (telnet/ssh/      │
  │   • framebuffer VT       │ ═════════════════════════════════> │   rlogin / websocket terminal) │
  │   • D-pad=arrows (free)  │                                    │   ├─ user accounts + SSH keys  │
  │   • A/B + on-screen kbd  │                                    │   ├─ LORD-style JS door        │
  │   • menu: User→General   │                                    │   └─ xtrn door: Usurper (GPL)  │
  └─────────────────────────┘                                    │        via GameSrv/DOSemu      │
                                                                  └──────────────────────────────┘
```

### Server — three good options
- **Synchronet in Docker** (`bbs-io/synchronet-docker`) — *recommended for the MVP.* Batteries included: telnet **and SSH** (`User Authentication Type: "Valid Key or Username"`), RLogin, an HTML5 **WebSocket terminal**, user accounts, message boards, and a **bundled LORD-style JS game**. Encrypted login out of the box.
- **GameSrv** (`rickparrish/GameSrv`, GPLv3, C#/Mono, Linux) — a purpose-built **door-game server** that accepts telnet and launches doors directly, no full BBS needed. Natural home for his **Usurper** port, pairs with his **fTelnet** WebSocket client. Lighter if you only want games; put SSH/stunnel in front for encryption.

- **ENiGMA½** (`enigma-bbs`, Node.js, cross-platform) — a modern BBS with **in-process DOS-door emulation (v86)**, **DoorParty/BBSLink built in**, and an **achievement system**. It is the **closest architectural analog to building our own door engine** (JS, async, notification-friendly), so it is the reference to study if we write "Legend of the Big Pineapple" as a native door rather than bolting onto Synchronet.

**Recommendation:** stand up **Synchronet in Docker** first for the fastest path to a playable, encrypted, account-backed BBS with a LORD-style game and Usurper. **Study ENiGMA½** as the model for our own async, notification-driven parody games — and consider building the new games as its modules if that architecture fits better than Synchronet's.

### Client — the Pager terminal (delivered as a payload)
The input side is already terminal-like (the D-pad arrives as arrow-key escapes; buttons are also on `/dev/input/event0`), but the stock `LOG` output cannot paint ANSI — so the client is a **framebuffer app** that renders a small terminal and speaks SSH. The Pager already has a thriving framebuffer-app scene (Doom, Tetris, Space Invaders, a Breakout clone), so this is a well-worn path. Two options, **recommended first**:

- **Option A (recommended) — a `pagerctl` app.** Build a small C/Python program on the community `pagerctl` library: open the SSH connection, run a minimal CP437/ANSI emulator drawing to 480×222, map `pagerctl` button events to keys, and draw the on-screen keyboard. Two font modes: the **built-in bitmap font at scale 1 is exactly 80 columns** (authentic ANSI), or **PressStart2P TTF at ~53 columns** (legible, retro). This is the path the whole Pager game ecosystem uses; it gives total control of layout, fonts, and the OSK, and it slots straight into the existing launchers.
- **Option B — reuse a framebuffer terminal emulator.** Cross-compile `fbterm`/`kmscon` for `mipsle` and run `ssh` inside it. Less rendering code, but you inherit its font handling and must plumb A/B/OSK keystrokes into the pty (via `uinput`). Fallback if the custom emulator in Option A proves more work than expected.

**Packaging (from the ecosystem):** ship both a `payload.sh` (stock menu, a "press A to connect" screen) and a `pagerctl.sh` (so the bootloader / Pagerctl Home launchers list it next to Tetris and Doom), in category `Games`. Reuse the proven idioms: `trap cleanup EXIT` to always restore the stock UI, `opkg -d mmc install` for any missing client, and stop `pineapplepager` before taking the framebuffer. An **optional USB keyboard** gives power users real typing. Copyable templates live in the payload-capabilities research doc.

---

## 7. Authentication (without D-pad password pain)

Ranked best-to-worst for this device:

1. **SSH public-key, baked at provisioning.** Generate a keypair, put the public key on the device's BBS account. The Pager logs in with **no typing**. Synchronet supports key auth directly; for GameSrv, an SSH front-end does the same. **This is the recommendation.** Store the private key under `/mmc/root/...` with tight permissions.
2. **Enroll/pair via the Virtual Pager web page.** The `:1471` web UI has a real keyboard — do any one-time credential entry there, store it on-device. No D-pad passwords.
3. **RLogin trusted-host auto-login** (Synchronet `text/rlogin.can`) — auto-login by source IP. Fine on a trusted LAN, weak over the internet.
4. **OSK password entry** — works, but slow; keep as a last-resort fallback.

Identity model: simplest is **one device = one BBS user**. For a shared Pager, add an OSK "switch user" that swaps which stored key is used.

---

## 8. Phased plan (with verification at each gate)

| Phase | Goal | How we verify it works |
|---|---|---|
| **0 — Proof of path** (a weekend) | Synchronet in Docker on `eve`; play a LORD-style game from a laptop. On the Pager, in `wwan` client mode, `opkg install` a client and open a raw session to the BBS from the shell. No custom UI yet. | Play a full game turn from SyncTERM/fTelnet on a laptop; from the Pager shell, connect (`telnet`/`dbclient`) and see the BBS banner. Also test whether `fbterm`/`kmscon` is installable/compilable for `mipsle` (decides Option A vs B) |
| **1 — Minimal Pager terminal** (the real work) | Framebuffer VT (Option A or B) rendering the BBS at a legible size; D-pad arrows + A/B + OSK; ship as a payload | Log in and navigate the BBS menus **end-to-end on the device**; capture a screenshot from `/dev/fb0` |
| **2 — Passwordless auth** | SSH key baked in; enroll via Virtual Pager web page | Cold-boot the Pager, launch the payload, land **logged in with nothing typed** |
| **3 — Game fit & porting** | Tune font/columns; **port Usurper (GPL) to ~53–60 cols** and trimmed menus; add a LORD-style game | A **full Usurper session is playable and readable** on-device; short usability write-up |
| **4 — Polish** | `LED`/`VIBRATE`/`RINGTONE` hooks (combat flash + buzz), multi-game launcher, its own repo + README + CHANGELOG | Demo: combat triggers red LED + buzz; launcher lists ≥2 games; docs published |

> **Cheapest possible experiment (optional, before Phase 1):** a "line-mode" test that runs a mostly-sequential door and pipes its output through `LOG`. Most doors use cursor positioning, so this will look rough, but it is a zero-rendering-code way to feel the latency and gameplay before committing to the framebuffer VT.

---

## 9. Cost, security, hosting

- **Cost & where to host — "serverless" won't fit, a free-tier VM will.** A BBS is a **long-lived, stateful TCP service** (telnet/SSH sessions stay open; the shared world lives in a DB). True serverless (Lambda / Cloud Run scale-to-zero, per-request billing) is built for short stateless HTTP and is a poor fit — cold starts and the per-request model break persistent terminal sessions. The cost-conscious answer is a **small always-on VM on a free tier**:
  - **Oracle Cloud Always Free** — the standout: up to 4 Arm cores / 24 GB RAM always free, easily runs Synchronet plus several doors, genuinely persistent. First choice.
  - **Google Cloud `e2-micro` free tier** or a small **fly.io** always-on instance — fine for a lean BBS.
  - **Self-host on `eve`** in its own isolated Docker container — **~$0 marginal**, but it exposes a public service from your home network; keep it firewalled and namespaced away from the finance pipeline (a VPS is safer for public access).
  A tiny serverless piece *can* help at the edges (a web signup page, a leaderboard JSON API, cron for nightly maintenance), but the BBS core stays on the always-on VM.
- **Security:**
  - **Encrypt the link** (SSH, or telnet-in-`stunnel`/WSS). Never send BBS credentials in the clear over WiFi.
  - Run the BBS container **non-root**, firewalled to only the game/login ports; if on `eve`, keep it in its **own container and network namespace**, isolated from the finance pipeline.
  - On the Pager, store only a **dedicated, scoped SSH key** for the BBS (not a reused key), permissions `600`, under `/mmc/root/...`.
- **Legal:** ship only redistributable games (Usurper = GPL). Treat LORD as license-or-clone (§5).

---

## 10. Open decisions for Mike

1. **Games:** Usurper-only (clean GPL) to start, or also pursue LORD (accept IP risk / license from Metropolis / build an original clone)?
2. **Hosting:** on `eve`, or a separate small VPS so it can be public without exposing `eve`?
3. **Screen priority:** tiny-but-authentic 80-col ANSI, or legible reduced-width with light porting?
4. **Scope now:** actually build Phase 0–1, or keep this as a captured design and revisit later?

---

## 11. Sources

- Companion research (this folder): `2026-09-13-pager-payload-capabilities-and-patterns.md`, `2026-09-13-bbs-features-then-and-now.md`

- Pager hardware specs — Hak5 shop: https://shop.hak5.org/products/pager
- Pager docs (payloads, DuckyScript commands, Virtual Pager, advanced payloads): https://documentation.hak5.org/wifi-pineapple-pager/
- `pagerctl` graphics/button library: https://github.com/pineapple-pager-projects/pineapple_pager_pagerctl
- OpenWrt / SSH / opkg notes on the Pager: https://straysheep.dev/notes/pineapple-pager/
- **Mike's own payloads (real-world reference for structure, `LOG`, `opkg`, D-pad-as-escape, install path):**
  - https://github.com/BigBirbI-10/hak5-pager-wigle-uploader
  - https://github.com/BigBirbI-10/hak5-pager-ble-scanner
- Framebuffer terminal emulators to evaluate for Option A: fbterm, kmscon (VT on `/dev/fb0`)
- Usurper (GPL port): https://github.com/rickparrish/Usurper
- GameSrv door server (GPLv3): https://github.com/rickparrish/GameSrv  •  https://www.gamesrv.ca/
- LORD ownership / freeware status (Seth Robinson FAQ): https://www.rtsoft.com/pages/lordfaq.php
- Synchronet LORD door (JS): http://wiki.synchro.net/howto:door:lord
- Synchronet terminal server (SSH auth types, RLogin trusted hosts): https://wiki.synchro.net/server:terminal
- Synchronet in Docker: https://github.com/bbs-io/synchronet-docker  •  https://wiki.synchro.net/install:docker
- Synchronet DOS doors via DOSEMU: https://wiki.synchro.net/howto:dosemu
