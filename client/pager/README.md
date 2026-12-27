# Pager BBS — Pineapple Pager client

A `pagerctl` framebuffer app that connects the Hak5 WiFi Pineapple Pager to a
Pager BBS over telnet and renders the ANSI session on the 480x222 screen, with
the D-pad and A/B/Power buttons mapped to terminal input and an on-screen
keyboard for typing.

> **Status: needs on-device validation.** This is written against the documented
> `pagerctl` API and this project's server output. The tricky part — the ANSI
> screen emulator (`vt.py`) — is covered by tests you can run on any machine
> (`pytest tests/test_vt.py`). The framebuffer/button glue is thin but has only
> been exercised on hardware informally; treat first run as a bring-up.

## Controls

| Input | Action |
|-------|--------|
| D-pad | Arrow keys (menus, navigation) |
| A (green) | Enter / confirm |
| B (red) | Esc / back |
| Power | Toggle the on-screen keyboard (for names, chat, passwords) |

In the on-screen keyboard: D-pad moves the selector, A types the character,
B is backspace, Power closes it.

## Files

- `pagerbbs_client.py` — the app (telnet client + VT renderer + input).
- `vt.py` — the ANSI screen-buffer emulator (unit-tested).
- `payload.sh` — stock-menu payload: installs python3 if needed, prompts for the
  server address once (via the stock on-screen keyboard), runs the client.
- `pagerctl.sh` — launcher so the bootloader / Pagerctl Home list this app next
  to Tetris/Doom (they discover apps that ship a `pagerctl.sh`).

## Prerequisites on the Pager

1. **pagerctl** deployed at `/mmc/root/payloads/user/utilities/PAGERCTL/`
   (`libpagerctl.so` + `pagerctl.py`). See
   https://github.com/pineapple-pager-projects/pineapple_pager_pagerctl
2. **python3** — auto-installed on first run via `opkg -d mmc install python3
   python3-ctypes` (needs the Pager online once).

## Install

```bash
scp -r client/pager root@172.16.42.1:/mmc/root/payloads/user/games/PagerBBS
ssh root@172.16.42.1 "chmod +x /mmc/root/payloads/user/games/PagerBBS/*.sh"
```

Then on the device: **Payloads → User → Games → Pager BBS** (or pick it from the
bootloader). First launch asks for the BBS host/IP and telnet port and saves
them to `server.conf`.

## Transport

Telnet is the default (no ssh client needed on the device). For encrypted play,
run the BBS behind an SSH port and pipe `dbclient` through a PTY — a future
enhancement; the server already supports SSH with public-key auto-login, which
is the nicer path once wired here.
