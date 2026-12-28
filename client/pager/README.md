# P4G3RNET on a Hak5 WiFi Pineapple Pager

**Target:** firmware 2.x. Hak5's [download portal](https://downloads.hak5.org/pineapple/pager) lists 2.1.0 stable (November 24, 2026). This client targets the modern community graphics API; initial physical Pager QA has verified the display, D-pad, key-only login, hold-Red guide and L.O.R.P. wallet over USB Ethernet; the exact firmware version and Wi-Fi compatibility have not yet been verified in the QA record. Earlier firmware and alternate bootloaders are not supported by this guide.

The payload is an SSH terminal, not a server. Start a self-hosted server following the [server project](https://github.com/mikeatx79/P4G3RNET). No BBS password is needed.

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
python3 -c 'import socket,select,struct,threading,subprocess,pty,tty,fcntl,termios'
command -v ssh
command -v ssh-keygen
command -v UI_TAKEOVER
command -v UI_RELEASE
```

If Python/modules are missing, while the device has internet access:

```sh
opkg update
opkg -d mmc install python3
python3 -c 'import socket,select,struct,threading,subprocess,pty,tty,fcntl,termios'
```

If either UI command is missing, STOP and verify firmware and prerequisites. Do not forcibly stop the stock system UI. Exit SSH.

## Install as a standard payload

This directory contains the complete payload source, including the pinned community [pagerctl.py](https://github.com/pineapple-pager-projects/pagerctl.py/tree/af96bd4cf1aafe59ecfc948b4ecb2bd200535903) library and its MIT license. No staged code download, binary executable, shared library, precompiled bytecode, or proprietary component is bundled. Hak5's installed firmware and Python packages are device prerequisites, and all project-specific code is readable Bash/Python source. Python 3, stock OpenSSH (`ssh` and `ssh-keygen`) and the firmware UI takeover commands are required.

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
PAGERBBS_PORT=2222
PAGERBBS_USER=yourhandle
```

```bash
scp -O server.conf root@172.16.52.1:/root/payloads/user/games/P4G3RNET/server.conf
```

If the handle is omitted, the launcher uses the Pager's stock TEXT_PICKER once. The launcher saves the handle and locally generates an Ed25519 key at `/root/.ssh/p4g3rnet_ed25519`; keep that private key secret and back it up securely if you want to keep your account after a reset. To enroll a new key, the server must explicitly set `[ssh] allow_key_registration = true` and `[security] open_registration = true`. Unknown keys cannot claim existing accounts or the reserved sysop handle.

Before launching, obtain the server public host key from its administrator through a trusted channel (not an unauthenticated network scan). Create `known_hosts` next to `server.conf` with a line such as `[192.168.1.50]:2222 ssh-ed25519 PUBLIC_KEY_FROM_SERVER`, substituting the actual host, port, algorithm and public key. Copy `known_hosts` to the installed payload folder. The client refuses unknown or changed host keys; do not disable verification. To change servers later, update both files. The configuration is read as data, never sourced as shell code.

Open **Payloads → User → Games → P4G3RNET** on the Pager (menu labels may vary), and launch the payload. It renders an 40x13 ANSI terminal with a double-size bitmap font with controls footer on the 480x222 landscape display.

| Input | Action |
|---|---|
| D-pad | Terminal arrow keys |
| Green | Enter / confirm |
| Red | Escape / back |
| Hold Red (0.7 seconds) | Open in-game help from anywhere; use Left/Right to change pages |
| Green or Red on help | Resume |
| Keyboard arrows | Select character/action |
| Keyboard Green | Select a character or action |
| Keyboard Red | Cancel text entry |

The main BBS menu opens immediately after SSH authentication, with Games first. Help appears only when you hold Red. The footer tracks the current action: red labels on the left, green labels next, and active directional controls on the right. Arrow buttons navigate, Green selects or continues, and Red returns. No keyboard appears on menus or continue screens. The stock Hak5 picker handles first-run configuration. The optional in-session keyboard appears only when the BBS requests free-form text; Del deletes, Shift changes case, Enter submits, Red cancels. The flagship game supports button-only menu selections and numeric amounts (Up/Down changes the value, Left/Right changes the step). Camp > Field Guide explains each game area. Non-ASCII characters render with ASCII fallbacks.

## Troubleshooting

- **Connection failed:** verify BBS server is running and reachable, its LAN binding, firewall and Pager Wi-Fi. The Pager USB management address is not the server address.
- **Python missing:** verify the import command above; package names and feeds can vary with firmware.
- **Blank/frozen UI:** if reachable over SSH, stop the specific stuck client process and run UI_RELEASE. The launcher normally releases the UI on exit, INT and TERM; it does not shut down the pineapplepager service.
- **Validation checklist:** launch, enroll a key with a new handle, navigate menus, play L.O.R.P., bank credits, send an optional message, disconnect and reconnect without typing, and confirm the stock UI returns. Report firmware, Git commit and failing step.

The pinned graphics library is bundled with its original MIT license. See [third-party notices](THIRD_PARTY.md) for the bundled glyph data.

### Development: inspect the actual LCD

Virtual Pager may continue displaying the firmware launch screen while a payload owns the framebuffer. The actual 480×222 image can be captured directly without stopping the firmware service. From the repository root on a computer with a trusted SSH login to the Pager:

```sh
python tools/capture_pager_frame.py screen.png --ssh root@172.16.52.1
```

For Wi-Fi testing, substitute the Pager's reachable Wi-Fi address. SSH verifies the known host; no password or identity is embedded. The tool streams exactly one 213,120-byte RGB565 frame with OpenSSH and decodes it using only Python's standard library. `--raw screen.raw` converts an existing dump; `--clockwise` switches the rotation if needed. On the Pager itself the same standalone script accepts `--device`, so a screenshot can be previewed through Virtual Pager's Files page. Do not publish captures containing private BBS text or other user data.

### Wi-Fi and power

P4G3RNET uses normal outbound SSH, not PineAP, monitor mode, or USB-specific networking. Use the firmware's Wi-Fi Client Mode and a reachable BBS address; USB Ethernet is only a development option. The payload uses UI_TAKEOVER / UI_RELEASE, not a full `pineapplepager stop`, to avoid disrupting the API and network services. Keep unrelated scanning/rogue AP features off when not needed via the device's normal settings. An optional battery-saving mode would require testing Wi-Fi association, reassociation, DNS, SSH, screen idle behavior and restoration on supported firmware before enabling it; the payload does not change any radio or service configuration.
