# Community & future ideas (deferred)

These are inspiration for the community, not on the near-term roadmap. Mods and
hardware integrations are left for others to build.

## Ground truth: the Pager is a CLIENT, not a host

The WiFi Pineapple Pager has an old, power-hungry chipset, only a couple of hours
of battery, and it's usually busy with PineAP/recon. It is **not** suitable for
hosting anything 24/7. In this project the Pager is always a **thin client**; the
BBS server runs on a small always-on VM or box (see `docs/deployment.md`). Do not
try to run a board on the Pager itself.

## Bluetooth / USB keyboard (works today, worth wiring up)

The Pager has no keyboard, but a BT or USB keyboard pairs with it — which is what
makes chat, boards, mail, and payload authoring pleasant. A near-term client
enhancement: when a keyboard is attached, forward its keystrokes and treat the
on-screen keyboard as the fallback. No server changes needed.

## Glytch mod ideas (community territory)

Sketches only — build if you have the mod. Everything must degrade gracefully so
a stock Pager is never blocked.

- **GPS** — the richest fit, since L.O.R.P. is literally wardriving: earn game
  turns/loot for real APs discovered or distance travelled; opt-in, coarse
  "operators near you"; geo-tagged payload/loot caches.
- **Mesh** — offline, peer-to-peer con-mode. L.O.R.P. is turn-based and
  federation is already store-and-forward, so a cross-the-room pwn or a payload
  drop can ride a mesh packet with no internet. Mesh is just another federation
  transport (see `docs/federation-design.md`).
- **Sound (future)** — real audio for combat, boss, level-up, and notification
  tones; DJ dB plays actual chiptunes. The buzzer already does RTTTL.
- **Ethernet** — a more reliable *client* uplink at a crowded con than congested
  2.4 GHz. (Not for hosting — see above.)

The through-line: L.O.R.P. is async and turn-based and federation is
store-and-forward, so most mod ideas plug in as either extra game fuel (GPS) or
another transport (Mesh), without changing the BBS core.
