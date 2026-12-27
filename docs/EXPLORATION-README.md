# Pager BBS (exploration)

Hosting classic BBS **door games** (Usurper, a LORD-style game, others) on the
**Hak5 WiFi Pineapple Pager** — a pocket OpenWrt Linux device with a 480×222
screen, a D-pad, and two buttons.

**This is a separate project from the finance Pipeline.** It is captured here
only because a branch was provisioned on this repo. If it moves forward, it
should get its **own GitHub repo** (like FareScout / Moonshine / dailylifetips).

## Status
Feasibility study / design only — nothing is built yet.

## Read this first

Companion research docs in this folder:
- `2026-09-13-pager-payload-capabilities-and-patterns.md` — what a Pager payload can do + coding format (from real payloads incl. the Doom port).
- `2026-09-13-bbs-features-then-and-now.md` — classic BBS features vs the modern telnet/SSH revival.

- [`2026-09-13-pager-bbs-door-games-design.md`](./2026-09-13-pager-bbs-door-games-design.md)
  — full feasibility assessment, architecture, licensing, phased plan, and
  open decisions.

## One-paragraph summary
It is buildable. Connectivity (WiFi client mode + SSH), authentication
(SSH key, so no D-pad passwords), and controls (door games are single-keypress
menus) are all straightforward. The one real constraint is the **screen**:
door games assume 80×24 text and the Pager is 480×222, so the flagship game
should be **ported to a narrow layout** — which is only possible for
**open-source games (Usurper is GPL; LORD is owned by Metropolis Inc)**.
Recommended shape: a **BBS in Docker** (Synchronet, hosted on `eve`, ~$0) plus
a **custom Pager terminal app** built on the community `pagerctl` library,
launched as a payload.

## Changelog
See [`CHANGELOG.md`](./CHANGELOG.md).

> Design revised 2026-09-13 after reviewing Mike's real payloads: the D-pad already emits arrow-key escapes on stdin, and the stock `LOG` output is line-oriented, so the client needs a framebuffer terminal (reuse fbterm/kmscon first, custom pagerctl app if needed).
