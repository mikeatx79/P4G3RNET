# P4G3RNET on a Hak5 WiFi Pineapple Pager

**Target:** firmware 2.x. Hak5's [download portal](https://downloads.hak5.org/pineapple/pager) lists 2.1.0 stable (November 24, 2026). This client targets the modern community graphics API; it has not yet been verified on a physical 2.1.0 Pager. Earlier firmware and alternate bootloaders are not supported by this guide.

The payload is a Telnet terminal, not a server. First start a local BBS following the [server project](https://github.com/mikeatx79/P4G3RNET). Telnet is unencrypted: use a unique BBS-only password and trusted LAN.

## Prerequisites

Finish [official device setup](https://hak5.org/pages/pager-setup). Connect the Pager over USB data and configure trusted Wi-Fi for network access. The stock USB management address is **172.16.52.1**. Use your actual management address if changed.

From your computer:

```bash
ssh root@172.16.52.1
```

Inside the device shell, check:

```sh
export PATH=/mmc/usr/bin:/usr/bin:/bin:$PATH
export LD_LIBRARY_PATH=/mmc/usr/lib:$LD_LIBRARY_PATH
python3 -c 'import socket,select,struct,threading,subprocess'
command -v UI_TAKEOVER
command -v UI_RELEASE
```

If Python/modules are missing, while the device has internet access:

```sh
opkg update
opkg -d mmc install python3
python3 -c 'import socket,select,struct,threading,subprocess'
```

If either UI command is missing, STOP and verify firmware and prerequisites. Do not forcibly stop the stock system UI. Exit SSH.

## Install as a standard payload

This directory contains the complete payload source, including the pinned community [pagerctl.py](https://github.com/pineapple-pager-projects/pagerctl.py/tree/af96bd4cf1aafe59ecfc948b4ecb2bd200535903) library and its MIT license. No staged code download, binary executable, shared library, precompiled bytecode, or proprietary component is bundled. Hak5's installed firmware and Python packages are device prerequisites, and all project-specific code is readable Bash/Python source. Python 3 and the firmware UI takeover commands are the only device prerequisites.

From the repository root on your computer, build the standard payload folder:

```bash
python3 tools/build_pager_payload.py
```

On Windows use `py -3 tools/build_pager_payload.py`. This creates `dist/P4G3RNET/` and `dist/P4G3RNET.zip` using only the tracked payload files (no private configuration or other user data). Alternatively, copy the complete payload folder manually with the following commands after building it:

```bash
ssh root@172.16.52.1 "mkdir -p /root/payloads/user/games"
scp -O -r dist/P4G3RNET root@172.16.52.1:/root/payloads/user/games/
ssh root@172.16.52.1 "chmod +x /root/payloads/user/games/P4G3RNET/payload.sh"
```

The resulting folder is the same type of standard payload as other entries in the Games menu: the entrypoint is `payload.sh`. Legacy SCP mode (-O) avoids requiring SFTP. The launcher recognizes the firmware's root and MMC payload paths and the older PagerBBS folder for existing installations. Do not maintain two copies concurrently.

Future distribution: after physical validation, the contents of the built folder are intended for a pull request to [Hak5's official Pager payload library](https://github.com/hak5/wifipineapplepager-payloads) under `library/user/games/P4G3RNET/`. If accepted, users can install via Hak5's on-device Payload Portal. There is no requirement to run a custom bootloader or load a separate app.

## Configure and launch

Create a plain text server.conf file on your computer (UTF-8 without BOM, LF line endings). Replace the example address with YOUR BBS host LAN IP:

```ini
PAGERBBS_HOST=192.168.1.50
PAGERBBS_PORT=2323
```

```bash
scp -O server.conf root@172.16.52.1:/root/payloads/user/games/P4G3RNET/server.conf
```

Alternatively leave DEFAULT_BBS_HOST empty and the launcher attempts the stock pickers on first run. To change servers later, replace server.conf. It is read as data, not executed.

Open **Payloads → User → Games → P4G3RNET** on the Pager (menu labels may vary), and launch the payload. It renders an 80x26 ANSI terminal with controls footer on the 480x222 landscape display.

| Input | Action |
|---|---|
| D-pad | Terminal arrow keys |
| Green A | Enter / confirm |
| Red B | Escape / back |
| Hold Red (0.7 seconds) | Open in-game help from anywhere; use Left/Right to change pages |
| Green on help | Keyboard |
| Red on help | Resume |
| Power (short press) | Optional keyboard shortcut if exposed by firmware |
| Keyboard D-pad | Select character/action |
| Keyboard A | Type character, Space, Shift, Enter or Exit |
| Keyboard B | Backspace |

The help guide opens on connection and includes L.O.R.P. instructions. The control footer is always visible during play. Select Shift for uppercase, Space to enter a space, Enter to submit, Close to return without submitting, or Exit to disconnect. The flagship game supports D-pad selection and amount entry (Up/Down changes the value, Left/Right changes step size). Camp → Field Guide explains each game area; optional secret codes and BBS text entry use the keyboard. Some non-game BBS screens still use classic hotkeys: open the keyboard to enter the indicated key. Non-ASCII characters render with ASCII fallbacks.

## Troubleshooting

- **Connection failed:** verify BBS server is running and reachable, its LAN binding, firewall and Pager Wi-Fi. The Pager USB management address is not the server address.
- **Python missing:** verify the import command above; package names and feeds can vary with firmware.
- **Blank/frozen UI:** if reachable over SSH, stop the specific stuck client process and run UI_RELEASE. The launcher normally releases the UI on exit, INT and TERM; it does not shut down the pineapplepager service.
- **Validation checklist:** launch, connect, register, type a mixed-case password, navigate menus, play a door game, send a message, disconnect and confirm the stock UI returns. Report firmware, Git commit and failing step.

The pinned graphics library is bundled with its original MIT license. See [third-party notices](THIRD_PARTY.md) for the bundled glyph data.
