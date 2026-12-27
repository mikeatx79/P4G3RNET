# Legend of the Red Pineapple (L.O.R.P.) — game design (as built)

An original homage to *Legend of the Red Dragon* (LORD), rebuilt for very short
handheld sessions and a small, always-on, shared world. Original code and
content (MIT); the *mechanics* are modeled on LORD's proven, well-documented
design. Exact numbers live in `pagerbbs/doors/lorp/content.py` — this doc is the
rationale and the shape.

## The loop

Grind **the Grid** (wardriving = PvE) for XP + creds → beat your **mentor** at
**the Dojo** to rank up → out-gear rivals → reach Level 12 → slay **THE RED
PINEAPPLE**. A persistent, asynchronous shared world stitched together by the
**Wall of Sheep** (the daily news), with PvP, romance, and rivalry drama.

Designed so a full day's turns finish in **60–120 seconds** — perfect for a
device you glance at. The Grid has an **auto-run-all** button.

## Theme map (LORD → L.O.R.P.)

| LORD | L.O.R.P. |
|---|---|
| Town / Forest | The Camp / **the Grid** (the airwaves) |
| Monsters | rogue APs, IoT bots, botnet nodes, APTs |
| Weapons / Armour | Gear Locker (tools/antennas) / Hardening Bench |
| Gold / Bank | creds (stealable) / the Cold Wallet (safe, 10%/day) |
| Gems | 0-days |
| Turgon's training | the Dojo (beat your mentor) |
| Death Knight/Mystical/Thief | Red Team / RF-Wizard / Phreak |
| Violet / Seth the bard | Pia Colada / DJ dB |
| Fairy / Horse | (0-day revive item) / wardriving rig (via Forks) |
| The Red Dragon | **THE RED PINEAPPLE** |
| IGMs | Modules |
| Daily news | **the Wall of Sheep** |

HP = **Integrity**, Attack = **Payload**, Defense = **Hardening**, Charm =
**Rapport**, "High Spirits" = **Caffeinated**.

## Numbers (summary; see `content.py` for the full tables)

- **Daily budget** (config `[game]`): 6 Grid runs (+1 per Fork), 2 Pwns (PvP),
  one DJ set, one Lounge flirt, 10%/day Cold Wallet interest. Per-player reset
  is lazy (on first play each local day) so it's robust to downtime.
- **12 levels** with a LORD-shaped XP curve (100 → 10,000,000) and rising
  Integrity/Payload/Hardening; each level has a named **mentor** gate. Levels 7
  and 11 are deliberate "traps" (stingy Grid tiers) as an homage.
- **Gear & Hardening**: 12 tiers each, ~200 → 20,000,000 creds. Tip: keep
  Hardening a tier ahead of Gear.
- **Enemies**: 2 per level band (early/mid/late) plus the boss (15,000 HP, four
  attacks, "Flaming Deauth" ×2).
- **Combat** (`combat.py`): `hit = max(1,(payload − harden)·rand(0.85..1.15))`;
  a free "power move" gamble doubles a hit; class tweaks (Red Team +payload,
  RF-Wizard +hardening). Same-level mobs die in ~2–4 hits and hit for ~10–20% of
  max Integrity, so runs resolve in seconds.
- **PINEAPPLE codes** (typed while Caffeinated on the Grid): `PWND` +1 run,
  `SP00F` +1 pwn, `L33T` +1 zero-day, `ROOT` creds=level×1000, `JUICE` +15%
  Integrity, `CHILL` +1 Rapport, `BRICK` penalty (boots at 1 Integrity).

## Keeping a small player base alive (the critical piece)

Nine **NPC "ghost operators"** live in the same table as players (`is_npc=1`) so
they share all combat/news/leaderboard code. A **nightly world tick**
(`daily_maintenance`) advances them: they gain XP (paced to reach Level 12 in
~3–4 weeks), auto-buy gear, sometimes die on the Grid, sometimes **pwn a human
while they're offline** (leaving them a note + a Wall of Sheep headline), and
rank up. One NPC — `l33tsp34k_lucy` — is the **rival**, paced to race you to the
boss. The tick then publishes a mixed **Wall of Sheep**. This single feed is what
makes a 90-second-a-day game feel social.

## Extensibility

The **Modules** menu is the LORD-IGM idea: reference modules (Darknet Market,
CTF Coinflip wager) mutate the operator record within bounds. New doors are just
`Door` subclasses (see `docs/architecture.md`).

## Sources (design reference only; all code/content original)

- Break Into Chat — Legend of the Red Dragon: https://breakintochat.com/wiki/Legend_of_the_Red_Dragon
- Unofficial LORD FAQ (weapon/armor/flirt tables): https://oocities.org/timessquare/alley/2400/lordfaq.html
- Serion BBS LORD reference: https://serionbbs.com/lord-info
- Wikipedia — LORD (classes, romance, IGMs): https://en.wikipedia.org/wiki/Legend_of_the_Red_Dragon
- Door-game retention design: https://andrewchen.com/bbs-door-games-social-gaming-innovation-from-the-1980s/
