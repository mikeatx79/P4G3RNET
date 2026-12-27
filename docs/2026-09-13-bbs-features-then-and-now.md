# BBS features: then (dialup) and now (telnet/SSH), and what to build for the Pager

**Date:** 2026-09-13
**Purpose:** Decide which classic BBS/door-game features to build into the Pager BBS. Distilled from a sourced research pass across Break Into Chat, Wikipedia, the Synchronet/Mystic/ENiGMA½/WWIV docs, and design commentary. Source URLs are inline.

---

## Area 1 — What drove engagement in the dialup era (≈1985–1998)

### The daily-return engine: door games
- A **door** is an external program the BBS hands the caller to. Single phone lines and low bandwidth forced **asynchronous, turn-based** play — a set number of turns per day — and that limitation *became* the core design feature. https://breakintochat.com/wiki/BBS_door_game , https://en.wikipedia.org/wiki/Door_(bulletin_board_system)
- **The daily turn limit is the habit loop:** spend your turns, come back tomorrow for more. This is the "appointment/energy" mechanic mobile games later copied. https://andrewchen.com/bbs-door-games-social-gaming-innovation-from-the-1980s/
- **Persistence is what made it social:** your character lived in one shared world; while you were offline, others dueled you, visited your inn, or left you messages. Three systems reinforced daily returns — **leaderboards**, **in-game messaging**, and a **daily news/world-events bulletin**. https://ryanmalloy.com/bbs/doors

**LORD (Legend of the Red Dragon)** — Seth Able Robinson, 1992; "played over a million times a day" by 1993. https://en.wikipedia.org/wiki/Legend_of_the_Red_Dragon
- Daily hooks: fixed **forest fights, PvP attacks, and dragon attempts** per day. https://breakintochat.com/wiki/Legend_of_the_Red_Dragon
- **The Bard (Seth Able):** a once-a-day bonus (double your bank, or extra fights) — a pure daily-login ritual.
- **Flirting / marriage / drama** announced in the automated **daily news** — the soap-opera layer that kept people emotionally invested.
- 12 levels → challenge the Red Dragon; extensible via third-party **IGMs (In-Game Modules)**.

**TradeWars 2002** — persistent galaxy of interconnected sectors, finite daily turns, PvP + player **corporations**, good/evil alignment; ~70,000 active players by 1994. https://breakintochat.com/wiki/TradeWars_2002

**Usurper** — notable for **real-time multiplayer** (gangs delving a dungeon, fighting monsters or each other). Great game, but the real-time model is the part that fits a pager *worst*. https://breakintochat.com/wiki/Usurper_(game)

**Barren Realms Elite** — the flagship **InterBBS** game: each BBS is a competing "planet" with a coordinator; boards batch-exchange score packets. https://breakintochat.com/wiki/Barren_Realms_Elite

**Design lesson:** "limitation breeds creativity" — text-only forced a focus on **community and meaningful interaction over graphics**, and social interaction "can trump pretty much everything else." https://ryanmalloy.com/bbs/doors

### The social furniture around the games
- **Message bases + echomail + FidoNet** (store-and-forward inter-BBS mail; 20,000+ nodes by 1993). https://en.wikipedia.org/wiki/FidoNet
- **File libraries with upload/download ratios** to fight leeching (`FILE_ID.DIZ` descriptors). https://en.wikipedia.org/wiki/Bulletin_board_system
- **ANSI art scene** — competitive art groups shipping artpacks. https://en.wikipedia.org/wiki/ANSI_art
- **Sysop page/chat, last-callers list, profile comments, polls/voting booths, user levels, per-day time limits, new-user validation.** https://en.wikipedia.org/wiki/Bulletin_board_system
- **Leaderboards / top-10** — a primary retention lever. https://ryanmalloy.com/bbs/doors

### Scarcity mechanics
- **One line = one user; busy signals** made a connection feel earned; **daily time limits** rationed the line; **long-distance cost** clustered each board into a **local community** with real network effects. https://en.wikipedia.org/wiki/Bulletin_board_system , https://andrewchen.com/bbs-door-games-social-gaming-innovation-from-the-1980s/

---

## Area 2 — What the modern telnet/SSH revival changed (≈2010–2026)

### The four live platforms
- **Synchronet** — most full-featured; runs DOS, **JavaScript**, and WinSock doors; ships **JS ports of LORD/LORD2**; web/websocket built in. https://synchro.net/
- **Mystic BBS** — integrated Telnet/**SSH**/RLogin/BinkP/HTTP; **MPL** scripting; native Linux/**ARM (Raspberry Pi)** builds; modern crypto (TLS, AES-256). https://www.mysticbbs.com/features.html
- **ENiGMA½** — modern **Node.js** BBS; **in-process DOS door emulation via v86** (run LORD/TradeWars with zero external deps); **DoorParty/BBSLink/Exodus built in**; an **achievement system** ("BBSing gamified"). **This is the closest architectural analog to building our own door engine.** https://enigma-bbs.github.io/features/
- **WWIV** — open source (Apache 2.0); Telnet/SSH; **DOOR32.SYS** support. https://docs.wwivbbs.org/

### The biggest shift: connectivity
- **Always-on internet + multinode = no busy signal.** The one-line scarcity is gone; boards run many concurrent nodes. The Telnet BBS Guide lists ~1,040+ systems in 2026. https://www.telnetbbsguide.com/
- **SSH encryption** is standard now (vs cleartext telnet). https://en.wikipedia.org/wiki/Mystic_BBS
- **Web/websocket terminals** — **fTelnet** is a browser client over secure websockets with **an on-screen virtual keyboard for mobile** and 14 code pages. https://www.ftelnet.ca/
- **CP437/ANSI vs UTF-8 is a live gotcha** — pick your encoding contract early or box-drawing turns to garbage. https://webssh.net/documentation/help/howtos/use-mystic-bbs-telnet-cp437-character-translation/

### Cross-BBS multiplayer: from packet leagues to central servers
- **Old:** InterBBS leagues exchanged nightly mail packets (FidoNet-style) to sync scores — powerful but "notoriously difficult to set up." https://en.wikipedia.org/wiki/Door_(bulletin_board_system)
- **New (dominant):** central door servers tunnel callers to one shared game — **DoorParty** (RLogin over an SSH tunnel; ~50 nodes, 180+ doors) and **BBSLink** (HTTP token auth, then telnet into the door). Real concurrency, near-zero per-board setup. https://throwbackbbs.com/ , https://bbslink.net/about.php
- **Dropfile ABI is still the standard:** **DOOR.SYS**, **DORINFO1.DEF**, and the network-era **DOOR32.SYS** (built for telnet sockets). An engine that speaks these interoperates with every platform. https://github.com/NuSkooler/ansi-bbs/blob/master/docs/dropfile_formats/door32_sys.txt
- Original DOS doors run via **DOSEMU2 / DOSBox front-ends (DoorNode, GameSrv)** or ENiGMA½'s **v86**; there are also clean-room rewrites (e.g. `usurper-reborn`). https://github.com/binary-knight/usurper-reborn

### What keeps people today (vs nostalgia)
- **Social interaction, not graphics** — same lesson as the 1990s. Stated draws: a **privacy / anti-big-tech** alternative, a genuinely sociable space, and easier access than ever. https://wereallgeeks.wordpress.com/2024/05/13/bbs2024/
- **The daily-limit is kept on purpose** now — flavor and pacing, the "come back tomorrow" loop, not technical scarcity. https://massivelyop.com/2018/02/10/the-game-archaeologist-bbs-door-games/

---

## Area 3 — Fit to a tiny-screen, few-button, glance-and-go handheld

**Maps WELL (lean in):**
- **Per-day turn/energy loop** — short bounded sessions are *ideal* for a pager you check briefly.
- **Single-hotkey menu play (LORD/BRE-style)** — no free-text needed for the core loop; perfect for two buttons + D-pad.
- **Async PvP + persistent world + daily news bulletin** — act on absent players; low bandwidth, high drama.
- **Leaderboards + light in-game mail** — high stickiness per byte.

**Maps POORLY (avoid or redesign):**
- **Real-time co-presence combat** (Usurper's model) — assumes concurrent players + fast typing.
- **Full 80×25 CP437 ANSI art** — redraw a compact narrow subset instead.
- **Heavy free-text** (echomail essays, negotiation) — painful on few buttons; use canned/quick-reply.
- **File libraries / ratios** — irrelevant to a game pager.
- **Emulated DOS doors as the primary UX** — fine as an optional "classics wing," wrong for the native loop.

**Modern async patterns worth borrowing:**
- **Appointment mechanics + notifications** — the turn-reset and "you were attacked/married/robbed" are natural on-device pings (the Pager has LED/vibration/buzzer) — the modern "Bard."
- **NPC stand-ins for absent players** — lets a thin early population still feel alive.
- **Server-authoritative cross-instance play** (DoorParty/BBSLink model) over packet leagues.

---

## Top recommendations for the Pager BBS
1. **Core loop = a daily turn/energy budget** (LORD's forest-fights). Most proven retention mechanic; perfect for a glance-and-go device.
2. **Fully asynchronous, server-authoritative, persistent world.** One live state; players act on each other offline; surface drama via a **daily news bulletin** on login. No real-time co-presence required.
3. **Every core action = a single hotkey** in a shallow menu tree; reserve free-text for optional flavor with quick-reply presets.
4. **Ship the sticky social trio:** leaderboards, lightweight in-game mail, and async PvP — with **NPC stand-ins** so a small early player base feels populated.
5. **Use on-device notifications as the modern "Bard"** (turn-refresh, "you were attacked") for re-engagement.
6. **Speak the DOOR32.SYS dropfile ABI over SSH/telnet** so the engine can interoperate with Synchronet/Mystic/ENiGMA½/WWIV and later plug into DoorParty/BBSLink.
7. **Favor the central-server model** over legacy InterBBS packet leagues for multiplayer.
8. **Commit to a narrow-width UI and an explicit CP437-vs-UTF-8 contract**; redraw a compact art subset. Keep an **fTelnet/websocket** path (mobile virtual keyboard) as a fallback client.
9. **Keep the daily limit as intentional flavor**, not scarcity — the "come back tomorrow" rhythm is exactly what a pager wants.
10. **Borrow LORD's drama engine** (marriage/flirt/rivalry announced in daily news) as the emergent-story layer — cheap in bandwidth, huge for retention. This is the heart of the **"Legend of the Big Pineapple"** parody game.

**Keep open while building:** Break Into Chat wiki https://breakintochat.com/ ; DOOR32.SYS spec https://github.com/NuSkooler/ansi-bbs/blob/master/docs/dropfile_formats/door32_sys.txt ; ENiGMA½ (closest architectural analog) https://enigma-bbs.github.io/features/ ; door-game retention essay https://andrewchen.com/bbs-door-games-social-gaming-innovation-from-the-1980s/
