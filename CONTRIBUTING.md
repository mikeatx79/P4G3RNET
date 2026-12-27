# Contributing to Pager BBS

Pager BBS is open source (MIT) so anyone can **host their own board**, **join the
network**, and **add games and features**. Contributions welcome.

## Run it locally

```bash
python3 -m pagerbbs            # telnet :2323 (add `pip install asyncssh` for SSH)
telnet localhost 2323
python3 -m pytest -q           # the test suite (needs pytest, pytest-asyncio)
```
Core runs on Python 3.11+ standard library; install `tzdata` for local timezone data where missing and `asyncssh` for SSH.

## Host your own board

Follow the [self-hosting guide](README.md). Use existing equipment, register
sysop locally, then restrict access to a trusted private LAN. Do not publish
plaintext Telnet. Federation remains a planned design.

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
