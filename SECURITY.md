# Security policy

P4G3RNET is an experimental multi-user BBS intended for trusted private networks.
This describes the implemented defenses and known limitations; not an independent security audit.

## Reporting a vulnerability

Please **do not** open a public issue for a security bug. Contact the board's
sysop / maintainer privately first. Include steps to reproduce and impact. We'll
confirm, fix, and credit you if you'd like.

## Threat model

Even on a private network, clients may be untrusted and may share payloads (code)
and post text other users see. Assume every
connected user and every remote board (once federation exists) is adversarial.

## Implemented defenses

- **Shared content is not intentionally executed.** The server never runs user content.
  Shared payloads are stored and displayed as text only; nothing is executed
  server-side. All SQL is parameterized (no injection). No `eval`/`exec`/shell.
- **Passwords** are hashed with `scrypt` (memory-hard), hashed off the event
  loop, and are at least 8 characters. They are entered over telnet only.
- **SSH is public-key only.** By default only registered keys are allowed;
  opt-in key registration admits signed new keys for non-admin signup only. Returning `True` for a registered key makes `asyncssh` demand and
  verify the client's signature (proof of private-key possession) before the
  session starts — so an attacker who merely *offers* someone's public key (a
  public value) cannot impersonate them. There is no SSH password or
  keyboard-interactive path. A separate pre-auth per-IP counter bounds SSH
  handshake floods before any session exists.
- **Brute force** is rate-limited: per-IP concurrent-connection caps plus a
  sliding-window failed-login limiter with a temporary block
  (`[security]` in config), enforced across reconnects for both telnet and SSH.
- **Spam / disk-fill** is rate-limited: a per-user sliding-window throttle caps
  content writes (mail, board posts, payloads, one-liners, directory entries,
  pages). One live session per account is enforced, closing a concurrent-login
  race that could otherwise duplicate game turns or credits.
- **Sysop bootstrap.** Set `[bbs] sysop_handle` to your handle before
  going public and only that handle is granted sysop on registration; otherwise
  the first registrant is sysop (local/dev convenience). Register privately before
  allowing any other clients: an unregistered handle does not prove ownership.
- **Input-flood / DoS**: bounded read buffers, a capped per-session keystroke
  queue (excess dropped), a bounded telnet subnegotiation buffer, idle-timeout
  disconnects, and line-length limits.
- **Terminal-escape filtering:** the line editor accepts only
  printable characters (no raw control/ESC or C1 bytes), and user-authored text
  has BBS color codes stripped before it's shown to other users (including
  taglines, board/mail bodies, payload metadata, and directory listings).
- **Least privilege**: runs as a non-root user; the Docker image is read-only
  root FS with all capabilities dropped and `no-new-privileges`. SSH grants no
  port/X11/agent forwarding.
- **Secrets** (the SQLite DB, the SSH host key, `config.toml`, `.env`) are
  gitignored and never committed.

## Important operator notes

- **Payloads are user-submitted code.** The UI warns readers to review before
  running. Never run a downloaded payload on a device you care about without
  reading it. The server stores shared payloads as text; executing them on a Pager is a
  separate trust decision.
- **SSH is key-only.** Existing keys auto-login regardless of username. With explicit `allow_key_registration`, an unknown key may create only a new, non-admin user after signature verification; account and reserved-handle collisions are rejected atomically. The SSH-provided username is treated as
  untrusted and sanitized before display (it's only a prefill hint).
- **LAN-only by default.** Telnet transmits credentials and messages in plaintext.
  Do not publicly expose or forward TCP 2323. Use a unique BBS password and a
  trusted private LAN. No independent internet-facing security audit is claimed.
- **The Pager is a client, not a host** — run the server on a small VM/box, not
  on the Pager.

## Federation (when enabled)

Cross-board data (shared payloads, message echoes, league packets) is **data,
never commands**: it will be schema-validated, value-clamped, per-peer
rate-limited, and signed by the origin board with pinned keys. See
`docs/federation-design.md`. Sysops choose which peers to federate with.
