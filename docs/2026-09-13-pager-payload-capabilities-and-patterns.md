# Pager payloads: capabilities and coding patterns (library by example)

**Date:** 2026-09-13
**Purpose:** A practical reference for what a Pineapple Pager payload can do and how the code is structured, learned by reading real public payloads. This is the "capability library" for the Pager BBS client and any door-game work.

**Repos studied (all public):**
- `lmacken/doom-pager` — a full-screen interactive game (the closest analog to our BBS terminal)
- `pineapple-pager-projects/pineapple_pager_pagerctl` — the framebuffer + input library and its demos
- `pineapple-pager-projects/pineapple_pager_bootloader` — a launcher menu that auto-discovers games
- `hak5/wifipineapplepager-payloads` — the official payload library (4,700+ real command uses)
- Mike's own `hak5-pager-wigle-uploader`, `hak5-pager-ble-scanner`

---

## TL;DR — there are two UI worlds on the Pager

1. **Stock DuckyScript payload UI.** A bash script with helper commands. Output is `LOG` (a scrolling line log); input is dialog widgets (pickers, prompts) and single-button waits. Great for setup wizards and simple tools. **Cannot** paint a cursor-addressed 80×24 screen, so it cannot be a live BBS terminal by itself.
2. **`pagerctl` framebuffer apps.** A native/Python program that takes over the screen and draws pixels, text, and images with real button events. **This is where every game lives** (Doom, Tetris, Space Invaders, Breakout, a Pwnagotchi), and it is where our BBS terminal belongs.

The BBS client = a **pagerctl app** that speaks SSH and renders a small terminal. Everything below is the evidence and the reusable templates.

---

## 1. The payload contract (packaging)

- A payload is a directory containing `payload.sh`, installed under `/root/payloads/user/<category>/<Name>/` (the persistent path is `/mmc/root/payloads/...`; `/root` maps onto the mmc-backed root). `chmod +x payload.sh`.
- It appears in the device menu at **Payloads → <Category> → <Name>**.
- **Categories are effectively freeform in practice** — the Doom port and the bootloader both use a **`Games`** category, so a "Games" (or "BBS") category is fine even though Hak5's docs say to stick to the standard set.
- `payload.sh` starts with a metadata header the UI reads:
  ```bash
  #!/bin/bash
  # Title: DOOM
  # Description: The classic 1993 FPS, optimized for Pager
  # Author: @lmacken
  # Version: 6.0
  # Category: Games
  ```
- Install is just SCP: `scp -r payloads/user/games/doom root@172.16.52.1:/root/payloads/user/games/`.

## 2. The stock DuckyScript toolkit (what a payload can call)

Frequency of real command use across the official `hak5/wifipineapplepager-payloads` repo (the honest picture of what matters):

| Command | Uses | What it does |
|---|---:|---|
| `LOG` | 4451 | Append a line to the on-screen scrolling log. **Takes an optional color:** `LOG red "ERROR"`, `LOG green "OK"`. Multi-line strings render as a block. |
| `LED` | 332 | Set button/D-pad LED color/state |
| `ERROR_DIALOG` / `CONFIRMATION_DIALOG` / `PROMPT` / `ALERT` | 152–237 each | Modal dialogs (error, yes/no, acknowledge) |
| `TEXT_PICKER` | 91 | Free-text entry (on-screen keyboard) |
| `NUMBER_PICKER` | 82 | Numeric entry |
| `START_SPINNER` / `STOP_SPINNER` | 66 / 82 | Loading spinner (returns an id to stop) |
| `WAIT_FOR_BUTTON_PRESS` / `WAIT_FOR_INPUT` | 62 / 56 | Block for a specific button / any button. `WAIT_FOR_INPUT` returns the button as a **string**: `GREEN`/`A`, `RED`/`B`, `UP`, `DOWN`, `LEFT`, `RIGHT`. |
| `VIBRATE` / `RINGTONE` | 42 / 84 | Haptics / buzzer tunes |
| `PAYLOAD_GET_CONFIG` / `PAYLOAD_SET_CONFIG` | 41 / 37 | Persistent per-payload key/value config |
| `LIST_PICKER` | 38 | Pick from a list |
| `WIFI_CONNECT` / `WIFI_WAIT` | 12 each | Join a client-mode network and wait for it |
| `IP_PICKER` / `MAC_PICKER` / `BATTERY_PERCENT` | few | Specialized entry / status |

**Button naming to remember:** the **A button is GREEN**, the **B button is RED** (`WAIT_FOR_INPUT` returns either the color or the letter). This matters for consistent control docs.

Good for: config wizards, connection setup, "press A to start" screens. Not for: a live terminal.

## 3. The `pagerctl` framebuffer path (the real terminal surface)

`pagerctl` is a shared library (`libpagerctl.so`) with **C and Python** bindings. Capabilities:

- **Display:** double-buffered 480×222 RGB565; `set_rotation(270)` for landscape; `clear`, `flip`.
- **Text (bitmap):** `draw_text(x,y,text,color,scale)`, `draw_text_centered`, `text_width`. **The built-in font is 6 px wide per character at scale 1**, i.e. `480 / 6 = 80 columns` — the authentic 80-column BBS width is achievable with the stock font at scale 1.
- **Text (TTF):** `draw_ttf(...)` via stb_truetype; ships **PressStart2P** (blocky retro pixel font — perfect BBS aesthetic) and **Roboto**.
- **Images:** load/draw JPG/PNG/BMP/GIF with alpha blend, scale, rotate.
- **Input:** `wait_button()` (blocking), `poll_input()` → `(current, pressed, released)` bitmasks for game loops, plus a **thread-safe event queue** (`get_input_event()` → `(button, EVENT_PRESS/RELEASE, timestamp)`). Constants: `BTN_UP/DOWN/LEFT/RIGHT/A/B/POWER`.
- **Feedback:** RGB D-pad LEDs, A/B button LEDs, buzzer (RTTTL ringtones), vibration, backlight brightness.

Minimal Python shape:
```python
from pagerctl import Pager
with Pager() as p:
    p.set_rotation(270)                       # landscape
    p.clear(p.rgb(0, 0, 32))
    p.draw_text_centered(100, "Hello", p.WHITE, 2)
    p.flip()
    p.wait_button()
```
Deploy to `/mmc/root/payloads/...`; run by stopping the stock UI first (`/etc/init.d/pineapplepager stop`), then `python3 app.py`, then restart it.

## 4. Real-app blueprint (from the Doom port)

The Doom port is the single best template for "a serious interactive app on the Pager." What it teaches:

- **Take the framebuffer by stopping the stock services**, then restore them on exit:
  ```bash
  /etc/init.d/php8-fpm stop; /etc/init.d/nginx stop; /etc/init.d/bluetoothd stop
  /etc/init.d/pineapplepager stop; /etc/init.d/pineapd stop
  ./doomgeneric -iwad "$WAD_FILE"
  /etc/init.d/pineapplepager start &   # (and the others)
  ```
  Stopping php/nginx/bluetooth/pineapd also frees CPU and RAM for the app.
- **Input is a standard Linux evdev device at `/dev/input/event0`** (GPIO buttons). A native app can read button events directly there; in the stock payload's tty context the D-pad also arrives as ANSI arrow escapes (see Mike's wigle payload). Either layer works.
- **A USB keyboard works** via the USB host port (detected at startup, alongside the buttons) — an optional "real typing" path for names/chat.
- **Panel is portrait-native (222×480) rotated to landscape (480×222); SPI refresh caps around 20 FPS** — irrelevant for text, but sets expectations.
- **Few buttons are extended with chords:** Doom uses `Green+Up`, `Red+Green = ESC`, etc. Our client can do the same (e.g. a modifier to open the on-screen keyboard).
- **Cross-compile with the OpenWrt SDK in Docker** (`openwrt/sdk:mipsel_24kc-22.03.5`), plus `qemu-user-static` on non-x86 hosts. Same toolchain `pagerctl` uses.
- **Note on RAM:** the Doom README cites ~64 MB usable while the shop spec lists 256 MB DDR2. Either way a text terminal is tiny; just don't assume abundant RAM for heavy native code.

## 5. Robustness idioms (from the pagerctl app wrapper)

The `PAGERCTL` payload.sh is the canonical "wrap a framebuffer app" script:

- **Always restore the stock UI, even on crash:**
  ```bash
  cleanup() { pgrep -x pineapple >/dev/null || /etc/init.d/pineapplepager start 2>/dev/null; }
  trap cleanup EXIT
  ```
- **Check + install dependencies to persistent storage, streaming progress to the log:**
  ```bash
  opkg update 2>&1 | while IFS= read -r l; do LOG "  $l"; done
  opkg -d mmc install python3 python3-ctypes 2>&1 | while IFS= read -r l; do LOG "  $l"; done
  ```
- **Point the runtime at mmc-installed libs/python:**
  ```bash
  export PATH="/mmc/usr/bin:$PATH"
  export PYTHONPATH="$PAYLOAD_DIR:$PYTHONPATH"
  export LD_LIBRARY_PATH="/mmc/usr/lib:$PAYLOAD_DIR:$LD_LIBRARY_PATH"
  ```

## 6. Launcher / ecosystem (how apps are discovered)

- The **bootloader** and "Pagerctl Home" auto-discover apps by scanning `/mmc/root/payloads/user/` for a directory containing a **`pagerctl.sh`** launcher script; classic `payload.sh`-only payloads are hidden unless re-enabled. A launcher script just sets `LD_LIBRARY_PATH`, stops `pineapplepager`, and execs the binary.
- There is already an **active pagerctl game scene**: Tetris, Space Invaders, Hakanoid (Breakout), Pagergotchi (Pwnagotchi-style), Ragnar, plus tools (Loki, wardrive, wifman). Games use the `Games` category.
- **Implication for Pager BBS:** ship BOTH a `payload.sh` (so it shows in the stock menu with a nice "press A to connect" screen) AND a `pagerctl.sh` (so it appears in the bootloader/home launchers next to Tetris and Doom). Use category `Games` (or `BBS`).

## 7. Copyable templates

**A. Stock-UI payload (config/wizard style):**
```bash
#!/bin/bash
# Title: Example
# Description: ...
# Author: ...
# Version: 1.0
# Category: General
CFG_HOST=$(TEXT_PICKER "BBS host" "bbs.example.com") || exit 0
LOG green "Connecting to $CFG_HOST ..."
```

**B. pagerctl framebuffer app (the BBS client shape):**
```bash
#!/bin/bash
# Title: Pager BBS
# Description: Connect to the Pager BBS and play door games
# Author: ...
# Version: 0.1
# Category: Games
PAYLOAD_DIR="/root/payloads/user/games/pagerbbs"
export PATH="/mmc/usr/bin:$PATH"
export LD_LIBRARY_PATH="/mmc/usr/lib:$PAYLOAD_DIR:$LD_LIBRARY_PATH"

cleanup(){ pgrep -x pineapple >/dev/null || /etc/init.d/pineapplepager start 2>/dev/null; }
trap cleanup EXIT

command -v ssh >/dev/null 2>&1 || { opkg update && opkg -d mmc install openssh-client; }

LOG "PAGER BBS

Green = Connect   Red = Exit"
[ "$(WAIT_FOR_INPUT)" = "RED" ] && exit 0

/etc/init.d/pineapplepager stop 2>/dev/null; sleep 0.3
cd "$PAYLOAD_DIR" && ./pagerbbs         # the pagerctl terminal binary/py
# trap restores the stock UI on exit
```

## 8. What this means for the Pager BBS client

- Build it as a **pagerctl app** (C or Python). It opens SSH to the BBS and renders a small ANSI/CP437 terminal:
  - **80-column authentic** with the built-in 6 px font at scale 1, or **~53-column legible** with PressStart2P TTF (pick per-user).
  - Map `BTN_*` events to keys; the D-pad is already arrow-like, `A(green)=Enter`, `B(red)=Esc/back`; a chord (e.g. hold A) opens an **on-screen keyboard** for names/chat.
  - Optional **USB keyboard** for power users who want to really type.
- Ship `payload.sh` + `pagerctl.sh` so it lives in both the stock menu and the bootloader, category `Games`.
- Reuse the Doom/pagerctl idioms verbatim: service handoff, `trap … EXIT`, opkg-to-mmc dependency install, cross-compile via the OpenWrt SDK.

---

## Sources
- DOOM port: https://github.com/lmacken/doom-pager (see `payloads/user/games/doom/payload.sh`, README "Technical Details", `perf/MIPS_OPTIMIZATION_GUIDE.md`)
- pagerctl library + demos: https://github.com/pineapple-pager-projects/pineapple_pager_pagerctl (README API tables, `payloads/.../PAGERCTL/payload.sh`, `examples/demo.py`)
- Bootloader / launcher: https://github.com/pineapple-pager-projects/pineapple_pager_bootloader (`pagerctl.sh` discovery, `scripts/launch_*.sh`)
- Official payload library: https://github.com/hak5/wifipineapplepager-payloads
- brAinphreAk's Pager projects (org index of games/tools): https://github.com/pineapple-pager-projects
- Mike's payloads: https://github.com/BigBirbI-10/hak5-pager-wigle-uploader , https://github.com/BigBirbI-10/hak5-pager-ble-scanner
