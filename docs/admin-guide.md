# Pager BBS — sysop / admin guide

## Running

```bash
cp config.example.toml config.toml   # edit name, ports, timezone
python3 -m pagerbbs                    # telnet :2323 (+ ssh :2222 if asyncssh)
```
Or Docker / systemd — see `docs/deployment.md`.

## Becoming the sysop

Set **`[bbs] sysop_handle`** to your handle in `config.toml` *before* you open
the board to the public — then only that handle gets `is_sysop` when it
registers, so a stranger can't seize sysop just by connecting first. If you
leave `sysop_handle` empty (fine for local/dev), the **first account to
register** is flagged sysop instead. Either way, register yourself early.
(There is no separate admin console yet; sysop currently gates the "add
bulletin" and "remove listing/payload" actions and is reserved for future
admin screens.)

## Configuration

All settings are in `config.toml` (see `config.example.toml`) and every value is
overridable by an env var `PAGERBBS_<SECTION>_<KEY>` (e.g.
`PAGERBBS_TELNET_PORT=2323`). Key knobs:

| Section | Setting | Meaning |
|---|---|---|
| `[bbs]` | `name`, `tagline`, `sysop` | branding on the login/menu |
| | `sysop_handle` | handle granted sysop on registration (see above) |
| | `public_host` | if set, self-lists the board in the network directory |
| | `max_sessions` | global concurrent-session cap |
| | `idle_timeout` | seconds before an idle session is dropped |
| `[telnet]`/`[ssh]` | `enabled`, `host`, `port` | listeners |
| `[security]` | `open_registration` | allow anyone to create an account |
| | `per_ip_conn_limit`, `auth_attempts` | connection / auth abuse protection |
| | `writes_per_window`, `write_window_seconds` | per-user content-write throttle |
| `[game]` | `forest_fights_per_day`, `player_kills_per_day` | L.O.R.P. daily budget |
| | `npc_standins` | keep NPC ghost operators active |
| `[maintenance]` | `daily_reset`, `timezone` | when the nightly world tick runs |

**SSH auth** is public-key only and accepts only keys already registered to an
account (there are no SSH auth toggles). Users register over telnet, then add
their key in **Account → SSH keys**; after that SSH auto-logs them in. Disable
SSH entirely with `[ssh] enabled = false`.

## The nightly world tick

`scheduler.py` runs the per-door `daily_maintenance` once per local day at
`[maintenance].daily_reset` (default 00:00). On startup it **catches up** if a
day was missed while down, so NPCs advance and the Wall of Sheep publishes even
after downtime. Per-player turn resets are lazy (first play each day), so those
never miss regardless of the scheduler.

## Data & backups

Everything lives in `data/pagerbbs.db` (SQLite WAL). Back it up with:
```bash
sqlite3 data/pagerbbs.db ".backup data/backup-$(date +%F).db"
```
Keep `ssh_host_key` too (so returning clients don't get a host-key-changed
warning). To reset the whole world, stop the server and delete `data/`.

## Inspecting / light admin via SQLite

```bash
sqlite3 data/pagerbbs.db
sqlite> SELECT handle, is_sysop, last_login FROM users ORDER BY id;
sqlite> SELECT handle, level, boss_kills FROM lorp_operators WHERE is_npc=0
        ORDER BY level DESC;
sqlite> -- ban a handle from playing (soft): rename it
sqlite> UPDATE users SET handle='banned-'||handle WHERE handle='troublemaker';
```
n8n / external tools are not required; it's a plain SQLite file.

## Adding a game

Subclass `pagerbbs.doors.base.Door`, implement `run(session)` (and `setup` /
`daily_maintenance` if needed), and register it in
`pagerbbs.doors.registry.build_default_registry`. It appears in the Games menu
automatically. See `docs/architecture.md` and `doors/coinflip.py` for the
minimal shape.

## Tuning L.O.R.P.

Balance lives in `pagerbbs/doors/lorp/content.py` (levels, gear, enemies, NPC
roster + pace). The NPC world advances in `doors/lorp/game.py:daily_maintenance`.
Change numbers there; the combat model is in `combat.py`.

## Troubleshooting

- **"SSH enabled but asyncssh not installed"** — `pip install asyncssh` (or run
  telnet-only). The server logs this and keeps serving telnet.
- **Can't connect remotely** — on a cloud VM, open the port in BOTH the cloud
  security list AND the OS firewall (see `docs/deployment.md`).
- **Garbled box characters** — the client is in the wrong charset; users can
  switch UTF-8/CP437/ASCII in Account → charset.
