# P4G3RNET on a Hak5 WiFi Pineapple Pager

**Target:** firmware 2.x. Hak5's [download portal](https://downloads.hak5.org/pineapple/pager) lists 2.1.0 stable (November 24, 2026). This client targets the modern community graphics API; it has not yet been verified on a physical 2.1.0 Pager. Earlier firmware and alternate bootloaders are not supported by this guide.

The payload is a Telnet terminal, not a server. First start a local BBS following the [root README](../../README.md). Telnet is unencrypted: use a unique BBS-only password and trusted LAN.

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

## Install from your computer

From your cloned P4G3RNET directory, download the pinned [community pagerctl.py](https://github.com/pineapple-pager-projects/pagerctl.py/tree/af96bd4cf1aafe59ecfc948b4ecb2bd200535903) dependency. It uses UI_TAKEOVER / UI_RELEASE, not a stopped system UI service. Review the downloaded code before installing it as root.

```bash
curl -fL -o pagerctl.py https://raw.githubusercontent.com/pineapple-pager-projects/pagerctl.py/af96bd4cf1aafe59ecfc948b4ecb2bd200535903/payloads/user/utilities/pagerctl/pagerctl.py
```

On Windows PowerShell use curl.exe instead of curl. The following OpenSSH commands use legacy SCP mode (-O) to avoid requiring an SFTP subsystem:

```bash
ssh root@172.16.52.1 "mkdir -p /root/payloads/user/games/PagerBBS"
scp -O client/pager/payload.sh client/pager/pagerctl.sh client/pager/pagerbbs_client.py client/pager/vt.py client/pager/bitmap.py pagerctl.py root@172.16.52.1:/root/payloads/user/games/PagerBBS/
ssh root@172.16.52.1 "chmod +x /root/payloads/user/games/PagerBBS/payload.sh /root/payloads/user/games/PagerBBS/pagerctl.sh"
```

The launcher also recognizes the older /mmc/root/payloads/user/games/PagerBBS path. Use the root path above for firmware 2.x as in the current community demo; if your device requires the older path, substitute it consistently.

## Configure and launch

Create a plain text server.conf file on your computer (UTF-8 without BOM, LF line endings). Replace the example address with YOUR BBS host LAN IP:

```ini
PAGERBBS_HOST=192.168.1.50
PAGERBBS_PORT=2323
```

```bash
scp -O server.conf root@172.16.52.1:/root/payloads/user/games/PagerBBS/server.conf
```

Alternatively the launcher attempts the stock pickers on first run. To change servers later, replace server.conf. It is read as data, not executed.

Open **Payloads → User → Games → P4G3RNET/PagerBBS** on the Pager (menu labels may vary), and launch the payload. It renders an 80x27 ANSI terminal on the 480x222 landscape display.

| Input | Action |
|---|---|
| D-pad | Terminal arrow keys |
| Green A | Enter / confirm |
| Red B | Escape / back |
| Power (short press) | Toggle keyboard; subject to firmware behavior |
| A + B outside keyboard | Disconnect |
| Keyboard D-pad | Select character/action |
| Keyboard A | Type character, Space, Shift, Enter or Exit |
| Keyboard B | Backspace |

Select Shift for uppercase, Space to enter a space, Enter to submit, or Exit to disconnect. Non-ASCII characters render with ASCII fallbacks.

## Troubleshooting

- **Connection failed:** verify BBS server is running and reachable, its LAN binding, firewall and Pager Wi-Fi. The Pager USB management address is not the server address.
- **Python missing:** verify the import command above; package names and feeds can vary with firmware.
- **Blank/frozen UI:** if reachable over SSH, stop the specific stuck client process and run UI_RELEASE. The launcher normally releases the UI on exit, INT and TERM; it does not shut down the pineapplepager service.
- **Validation checklist:** launch, connect, register, type a mixed-case password, navigate menus, play a door game, send a message, disconnect and confirm the stock UI returns. Report firmware, Git commit and failing step.

The pinned graphics library is separately MIT-licensed. See [third-party notices](THIRD_PARTY.md) for the bundled glyph data.
