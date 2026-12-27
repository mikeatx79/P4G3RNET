# Contributing to Pager BBS

Pager BBS is open source (MIT) so anyone can **host their own board**, **join the
network**, and **add games and features**. Contributions welcome.

## Run it locally

```bash
python3 -m pagerbbs            # telnet :2323 (add `pip install asyncssh` for SSH)
telnet localhost 2323
python3 -m pytest -q           # the test suite (needs pytest, pytest-asyncio)
```
Core requires only the Python 3.11+ standard library; SSH needs `asyncssh`.

## Host your own board

1. Copy `config.example.toml` to `config.toml`; set `name`, `sysop`, `timezone`,
   and (to appear in the network) `public_host`.
2. Run under Docker (`docker compose up -d`) or systemd — see
   [`docs/deployment.md`](docs/deployment.md). Oracle Cloud Always Free is a
   solid free host.
3. Open your telnet/ssh ports (two firewall layers on cloud VMs — see the guide).
4. Add your board in-app under **BBS Network → Add**, or share your host/port so
   others can list it. Federation (shared payloads + cross-board play) is
   designed in [`docs/federation-design.md`](docs/federation-design.md).

## Add a door game

Subclass `pagerbbs.doors.base.Door`, implement `run(session)` (plus `setup` /
`daily_maintenance` if you need tables or a world tick), and register it in
`pagerbbs.doors.registry.build_default_registry`. See `doors/coinflip.py` and
`doors/hangman.py` for minimal examples, and [`docs/architecture.md`](docs/architecture.md).

## Add a BBS screen

Write `async def screen_x(session)` in `screens.py` and add a hotkey in
`session.Session._main_menu` + `_draw_menu`.

## Conventions

- **Stdlib-first.** Keep third-party deps minimal (asyncssh for SSH is the only
  runtime dep). Pure-Python, readable, documented.
- **All DB access behind `db.py`** so the PostgreSQL path stays open.
- **Never block the event loop** — `await` all I/O; offload CPU work to threads.
- **Security matters here.** Validate all input; parameterized SQL only; treat
  anything from another user or board as data, never as a command. Payloads are
  user-submitted code — display and warn, never execute server-side.
- Add a test for new logic (`tests/`), and run `pytest` before a PR.

## Reporting / ideas

Open an issue. For security issues, contact the sysop privately rather than
filing a public issue.
