# Pager BBS — architecture (as built)

A single async Python process serves telnet and SSH, presents a menu-driven,
ANSI, multi-user BBS, and hosts turn-based door games backed by SQLite. This is
the map of how it fits together.

## Data flow

```
 client (Pager / SyncTERM / ssh / telnet)
      │  bytes
      ▼
 transport/  telnet.py  (IAC/NAWS/TTYPE)      ssh.py (asyncssh, encoding=None)
      │            ╲                              ╱   captures pubkey for auto-login
      ▼             ╲____ BaseTerminal ________╱
                     key decode (arrows, ESC),  encode (utf-8/cp437/ascii)
      │  read_key() / write()
      ▼
 session.py  Session          ── login / register (auth.py, accounts.py) ──┐
      │  main menu             ── prefs (charset/width/color) ─────────────┘
      ├── screens.py           mail, news, who, page, one-liners, account
      └── doors/registry       ── door.run(session) ──► doors/lorp (game),
                                                        doors/coinflip
      │
      ▼
 db.py (SQLite WAL, async via to_thread+lock)   presence.py (who's online, paging)
      │
      ▼
 scheduler.py  nightly world tick (NPC sim + news), startup catch-up
```

## Modules

| File | Responsibility |
|---|---|
| `__main__.py` | CLI entry: load config, `asyncio.run(server.run)` |
| `config.py` | Layered config (defaults ← TOML ← `PAGERBBS_*` env), typed dataclasses |
| `server.py` | `App` (wires everything), per-IP `Gate`, transports, graceful shutdown |
| `transport/base.py` | `BaseTerminal`: key queue + ESC-timeout, charset encode, resize |
| `transport/telnet.py` | Stdlib telnet: IAC negotiation, NAWS, TTYPE, IAC doubling |
| `transport/ssh.py` | Optional asyncssh server; pubkey capture; raw bytes |
| `terminal.py` | ANSI colors, pipe codes, box drawing, responsive width helpers |
| `keys.py` | Incremental byte→key decoder (arrows, UTF-8/CP437, lone-ESC) |
| `db.py` | Thin async SQLite data-access layer (swappable for Postgres) |
| `auth.py` / `accounts.py` | scrypt hashing, handle rules; user + SSH-key DAO |
| `session.py` | Connected user lifecycle: auth, main menu, I/O helpers |
| `screens.py` | Mail, boards, chat, news, bulletins, who, users, paging, one-liners, account |
| `boards.py` | Public message boards (areas + threaded messages) |
| `presence.py` | In-process who's-online + user-to-user paging + chat room |
| `mail.py` / `news.py` | Inter-user mail; daily news, one-liners, bulletins |
| `scheduler.py` | Nightly maintenance (per-door world tick), startup catch-up |
| `doors/base.py` | The `Door` interface (`setup`, `run`, `daily_maintenance`) |
| `doors/registry.py` | Installed games; setup + maintenance fan-out |
| `doors/lorp/` | Legend of the Red Pineapple (content, model, combat, game) |
| `doors/coinflip.py` | A tiny second door proving the plugin API |
| `doors/dropfiles.py` | DOOR32.SYS/DORINFO1.DEF/DOOR.SYS for external-door interop |

## Concurrency model

- One `asyncio` **coroutine per connection**; idle terminals cost almost nothing
  (an epoll registration + a small coroutine), so one core holds thousands of
  mostly-idle sessions — ideal for turn-based play.
- **SQLite is synchronous**, so every DB call runs in a worker thread
  (`asyncio.to_thread`) serialized by an `asyncio.Lock` around one WAL
  connection: the event loop never blocks, and the connection is used by one
  thread at a time. Password hashing (scrypt) likewise runs off-loop.
- **Backpressure**: `BaseTerminal.write` awaits the transport drain after each
  burst, so a slow client can't grow an unbounded write buffer.

## Persistence

- SQLite in **WAL** mode (concurrent readers, single writer, `busy_timeout`).
- Core schema (`schema.sql`) = users, user_keys, mail, news, oneliners, meta.
- Each door ships its own schema applied at startup (`doors/lorp/schema.sql`).
- All SQL lives behind `db.py` so moving to PostgreSQL for multi-host scale is
  mechanical, not a rewrite (see `deployment.md`).

## Security

- Per-IP concurrent-connection cap + global session cap (`server.Gate`).
- Telnet input buffer bounded (`limit=`); idle timeout drops silent sessions.
- Passwords hashed with scrypt; SSH-key login avoids passwords entirely.
- Parameterized SQL throughout; runs non-root in Docker.
- SSH grants no port/X11/agent forwarding (callbacks unimplemented).

## Scaling path

1. One process (default) — thousands of idle telnet sessions on one small VM.
2. `SO_REUSEPORT`, one process per core (transports already pass `reuse_port`).
3. Multiple VMs behind an L4/TCP load balancer + PostgreSQL + Redis/PG pub-sub
   for cross-process presence/chat. Most deployments never leave step 2.

## Extending

- **A new door game**: subclass `doors/base.Door`, implement `run(session)`
  (and `setup`/`daily_maintenance` if it needs tables or a world tick), then
  register it in `doors/registry.build_default_registry`. It gets the full
  session API and shared services for free.
- **A new BBS screen**: add an `async def screen_x(session)` in `screens.py`
  and a hotkey in `session.Session._main_menu`.
