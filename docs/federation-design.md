# A network of Pager BBSes — federation design

Goal: many people host their own Pager BBS, and those boards link up so users can
hop between them, share payloads, and play door games together. Think 1990s
inter-BBS leagues (Barren Realms Elite across boards) and the modern DoorParty /
BBSLink model, rebuilt for ~5,000 Hak5 Pager owners.

This is a design and roadmap. Layer 1 is already built.

## The three layers (ship in this order)

### Layer 1 — Directory + travel (BUILT, v0.1.1)
Every board is fully independent. A shared **directory** (`directory.py`, the
"BBS Network" menu) lists known boards by name, host, and port. The menu lists a board's name, address and port; the user reconnects manually
by configuring their client. A one-click client board picker is not implemented. Zero trust between boards, zero
shared state. This alone creates a browsable network.

- **Directory distribution:** start with a human-maintained list (users add
  boards in-app; a canonical list ships in the repo / a gist). Later, a tiny
  read-only HTTPS "directory server" that boards register with and clients pull,
  so new boards appear automatically.

### Layer 2 — Shared payloads + inter-BBS message echo (near term)
Async, store-and-forward, FidoNet-style. Boards periodically exchange:
- **Payload library sync** — a signed feed of new payloads so the community
  library is the same everywhere. Each payload carries its origin board + author
  + a content hash; boards pull feeds from peers they trust.
- **Message echo** — selected boards (e.g. "General", "Hak5 & Hacking") become
  *echo areas* mirrored across boards, like Fidonet echomail.

Transport: JSON over HTTPS, pull-based, each item signed by the origin board's
key. Simple, robust, no inbound ports needed on peers.

### Layer 3 — Shared door play (the headline feature)
Two proven models; we can support both:

- **Inter-BBS league (async, peer sync).** Each board runs its own L.O.R.P.
  world, and nightly they exchange **league packets**: PvP challenges against
  players on other boards, cross-board leaderboard entries, and Wall-of-Sheep
  headlines. This is exactly how Barren Realms Elite worked. Fits our async,
  turn-based design perfectly and needs no always-connected central node. A
  player on board A can pwn a player on board B; the result is applied when the
  packet arrives. Downside: eventually-consistent (yesterday's standings).

- **Central door server (real-time shared world, DoorParty/BBSLink model).** One
  authoritative L.O.R.P. instance; boards proxy their users to it over
  RLogin/telnet through a tunnel, or via our own thin proxy. Every player is in
  the *same* world, live. Simplest for players, but needs one always-on host and
  a trust/auth handshake between board and hub (BBSLink uses time-based MD5
  tokens; we'd use signed tokens). Good for a flagship "everyone plays the same
  L.O.R.P." world that Mike's board could host.

**Recommendation:** Layer 1 now (done). Then Layer 3's **inter-BBS league** for
L.O.R.P., because it matches the async design and needs no central dependency.
Offer the **central door server** as an option for boards that want one shared
world (Mike's board is the natural hub given the audience).

## Identity across boards

The SSH public key is the natural **portable identity**. The current server accepts registered keys only. New accounts must be
registered and keys enrolled on each board independently. A future verified
identity exchange could let the same key identify a person across boards, and league packets can attribute cross-board actions to a stable
key fingerprint rather than a handle (handles collide across boards). Display
name = `handle@board` when showing cross-board data.

## Security (this is a network of hacker boards — assume adversarial peers)

- **Never trust a remote board's data.** League packets and echo messages are
  data, not commands. Validate schemas, clamp numbers (no "I have 1e9 creds"
  from board X), rate-limit per peer, and sandbox nothing you don't parse
  strictly.
- **Sign everything between boards** with the origin board's key; pin peer keys
  on first contact (TOFU) and let sysops manage a peer allowlist.
- **Payloads are executable code.** The library already warns readers. For synced
  payloads, keep origin + author + content hash visible, and never auto-run
  anything, ever. A board opts in to which peers it federates payloads with.
- **Anti-abuse:** per-peer and per-key rate limits; a sysop can defederate a
  board; cross-board PvP is bounded by the same daily budget.
- **Privacy:** federation shares only what a user opts into (leaderboard, echoes
  they post). Geo/GPS data (see hardware-mods-ideas.md) is coarse and opt-in.

## Protocol sketch (Layer 2/3, illustrative)

```
GET https://board-b.example/federation/v1/feed?since=<cursor>
-> { "board": "board-b", "key_fp": "SHA256:...",
     "payloads": [ {id, name, category, author_fp, sha256, body, sig} ... ],
     "league":   [ {type:"pvp", from_fp, to_fp, result, day, sig} ... ],
     "news":     [ {area:"general", from_fp, text, day, sig} ... ],
     "next": "<cursor>" }
```
Each item's `sig` is verified against the peer's pinned key. Boards pull peers on
a schedule (reuse `scheduler.py`), apply valid items idempotently by id.

## Standards and optional community hub

The BBS directory is not an implementation of a standard inter-BBS protocol.
FidoNet-style echomail and interoperable door networking require real protocol
implementations or adapters, test peers and operators willing to participate.
Do not advertise automatic federation or any standards compatibility before
those tests exist.

An optional community hub (potentially operated by Hak5 or a volunteer) could
run the same open-source server and provide a shared game world and directory.
Independent boards must remain usable when the hub is offline, with opt-in
peer relationships. The payload must never hard-code a live endpoint. Public
hub access additionally needs encrypted Pager transport, secure initial
enrollment, abuse controls and a review of federation trust and privacy.

## Why this fits the audience

~5,000 Pager owners, mostly hackers, many who'll happily run their own node.
Self-hostable + federated + open source is the model this community trusts, and
"play LORD with people on other boards" is the exact nostalgia hook that made
inter-BBS leagues legendary.
