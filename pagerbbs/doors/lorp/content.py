"""Static game content for L.O.R.P.: levels, gear, enemies, NPCs, codes, flavor.

All values are original and internally balanced to combat.py. Themed around the
WiFi Pineapple / wardriving / hacker world.
"""

from __future__ import annotations

# --- Levels ---------------------------------------------------------------
# index = level (1..12). Each entry:
#   xp        : cumulative experience required to be allowed to fight the mentor
#   max_hp    : max Integrity at this level
#   payload   : base Payload (attack) from level (weapon adds more)
#   harden    : base Hardening (defense) from level (armor adds more)
#   mentor    : the Dojo mentor guarding advancement to the NEXT level
#   m_hp/m_pl : mentor stats (a gate check: ~70% of a maxed player, low payload)

LEVELS: dict[int, dict] = {
    1:  dict(xp=0,          max_hp=30,    payload=5,   harden=0,   mentor="SCRIPT-E",         m_hp=20,    m_pl=5),
    2:  dict(xp=100,        max_hp=55,    payload=8,   harden=2,   mentor="PHR34K",           m_hp=40,    m_pl=11),
    3:  dict(xp=400,        max_hp=100,   payload=12,  harden=5,   mentor="r00tkit",          m_hp=75,    m_pl=22),
    4:  dict(xp=1000,       max_hp=175,   payload=18,  harden=9,   mentor="Cap'n Crumbs",     m_hp=130,   m_pl=42),
    5:  dict(xp=4000,       max_hp=300,   payload=26,  harden=15,  mentor="N3TRUNN3R",        m_hp=220,   m_pl=78),
    6:  dict(xp=10000,      max_hp=500,   payload=38,  harden=24,  mentor="GH0STSH3LL",       m_hp=370,   m_pl=130),
    7:  dict(xp=40000,      max_hp=850,   payload=55,  harden=38,  mentor="BL4CKH4T BETTY",   m_hp=620,   m_pl=220),
    8:  dict(xp=100000,     max_hp=1400,  payload=80,  harden=60,  mentor="THE ADMIN",        m_hp=1050,  m_pl=370),
    9:  dict(xp=400000,     max_hp=2300,  payload=115, harden=95,  mentor="0V3RCL0CK",        m_hp=1750,  m_pl=620),
    10: dict(xp=1000000,    max_hp=3800,  payload=165, harden=150, mentor="SENSEI SEGFAULT",  m_hp=2900,  m_pl=1050),
    11: dict(xp=4000000,    max_hp=6200,  payload=240, harden=240, mentor="r00t",             m_hp=4800,  m_pl=1750),
    12: dict(xp=10000000,   max_hp=10000, payload=340, harden=380, mentor="THE RED PINEAPPLE", m_hp=15000, m_pl=2000),
}
MAX_LEVEL = 12

# --- Gear (weapons) : tier 1..12 -----------------------------------------
# (name, price in creds, payload)
WEAPONS: list[tuple[str, int, int]] = [
    ("Rubber Ducky (USB)",     200,       8),
    ("WiFi Pineapple Nano",    1000,      18),
    ("Yagi Antenna",           3000,      35),
    ("Alfa High-Gain Card",    10000,     60),
    ("LAN Turtle",             30000,     95),
    ("Bash Bunny",             100000,    150),
    ("Directional Panel Array",200000,    240),
    ("HackRF SDR Rig",         500000,    380),
    ("O.MG Cable",             1200000,   600),
    ("Packet Squirrel Mesh",   3000000,   950),
    ("Quantum Deauth Cannon",  8000000,   1500),
    ("ZeroDay Railgun",        20000000,  2400),
]

# --- Hardening (armor) : tier 1..12 --------------------------------------
ARMOR: list[tuple[str, int, int]] = [
    ("Duct-Tape Case",     200,       2),
    ("MAC Randomizer",     1000,      6),
    ("VPN Tunnel",         3000,      12),
    ("Host Firewall",      10000,     22),
    ("Faraday Sleeve",     30000,     38),
    ("IDS/IPS Suite",      100000,    60),
    ("Endpoint EDR",       200000,    95),
    ("Zero-Trust Mesh",    500000,    150),
    ("Hardened Firmware",  1200000,   240),
    ("Air-Gap Rig",        3000000,   380),
    ("Quantum Encryption", 8000000,   600),
    ("Ghost Protocol",     20000000,  950),
]

# --- Enemies (Grid mobs) by level : (name, hp, payload, xp, creds) --------
ENEMIES: dict[int, list[tuple[str, int, int, int, int]]] = {
    1:  [("Rubber-Ducky Kiddie", 10, 6, 20, 15), ("Default-Creds IP Cam", 12, 5, 25, 20)],
    2:  [("'FREE_WIFI' Rogue AP", 22, 12, 90, 60), ("Smart-Toaster Bot", 18, 10, 80, 50)],
    3:  [("Unpatched Printer", 45, 22, 350, 200), ("Crypto-Miner Worm", 40, 25, 380, 180)],
    4:  [("Zombie Router", 80, 40, 900, 500), ("Deauth Drone", 70, 45, 950, 550)],
    5:  [("Botnet Node", 140, 70, 3500, 1500), ("Ransomware Daemon", 130, 80, 3800, 1400)],
    6:  [("Corporate IDS", 230, 120, 9000, 4000), ("Black-Hat Freelancer", 210, 130, 9500, 4500)],
    # Level 7 is a "trap": tough for low creds (skip-if-you-can, per LORD lore).
    7:  [("Smart-Fridge Zombie Horde", 400, 210, 35000, 8000), ("Fuzzing Bot", 360, 225, 38000, 8500)],
    8:  [("Rootkit Wraith", 620, 340, 90000, 30000), ("Supply-Chain Implant", 580, 360, 95000, 32000)],
    9:  [("APT Operator", 1000, 560, 350000, 90000), ("AI Red-Teamer", 950, 600, 380000, 95000)],
    10: [("Nation-State Implant", 1700, 950, 900000, 250000), ("Firmware Wraith", 1600, 1000, 950000, 260000)],
    # Level 11 is a "trap": brutal.
    11: [("The Deauth Knight", 2800, 1650, 3000000, 500000), ("Quantum Botnet", 2600, 1700, 3200000, 550000)],
}

# --- The boss -------------------------------------------------------------
BOSS = dict(
    name="THE RED PINEAPPLE",
    hp=15000, payload=2000, harden=0,
    attacks=["Packet Storm", "Evil-Twin Clone", "Credential Harvest", "Flaming Deauth"],
    flaming_index=3,  # index into attacks that deals x2
)

# --- Classes --------------------------------------------------------------
CLASSES = {
    "R": ("Red Team", "raw payload — crit chance up"),
    "F": ("RF-Wizard", "shields — take less damage"),
    "P": ("Phreak", "thievery — steal creds, rob the Cold Wallet"),
}
SKILL_CAP = 30

# --- Secret PINEAPPLE codes (typed while Caffeinated on the Grid) ---------
# name -> (effect_key, human description)
CODES = {
    "PWND": ("grid", "+1 Grid Run today"),
    "SP00F": ("pwn", "+1 Pwn today"),
    "L33T": ("zeroday", "+1 zero-day"),
    "ROOT": ("creds", "creds = level x 1,000"),
    "JUICE": ("heal", "+15% Integrity (temporary)"),
    "CHILL": ("rapport", "+1 Rapport (if not at full Integrity)"),
    "BRICK": ("brick", "!! soft-bricked — booted at 1 Integrity"),
}

# --- NPC "ghost operators" — keep a small player base feeling alive --------
# (handle, class, personality, pace)  pace scales daily XP gain vs the curve.
NPCS: list[tuple[str, str, str, float]] = [
    ("WOPR",            "R", "aggro",    0.85),
    ("phr34kshow",      "P", "thief",    0.80),
    ("n0v4",            "F", "cautious", 0.75),
    ("d1gitalh0b0",     "R", "reckless", 0.70),
    ("sudo_nym",        "P", "sneaky",   0.72),
    ("caffeine_ghost",  "F", "manic",    0.78),
    ("NULLpointer",     "R", "chaotic",  0.68),
    ("Miss Configuration", "P", "chaotic", 0.66),
    ("l33tsp34k_lucy",  "R", "rival",    1.00),  # the designated rival
]

# --- Flavor ---------------------------------------------------------------
GRID_INTRO = [
    "|10You slip the antenna out and drift onto |15the Grid|10...",
    "|10Beacon frames flicker. Somewhere a rogue AP is squatting.|07",
]

# Wall of Sheep news templates. {a},{b} are handles; {n} a number.
NEWS_PVP = [
    "|12{a}|07 pwned |15{b}|07 for |14{n}|07 creds and won't shut up about it.",
    "|15{b}|07 got deauthed by |12{a}|07 mid-handshake. Brutal.",
    "|12{a}|07 owned |15{b}|07's session. Screenshots were taken.",
]
NEWS_DEATH = [
    "|15{a}|07 got fried by a |08{b}|07 on the Grid. RIP.",
    "|15{a}|07 tripped an IDS and lost the run. Embarrassing.",
]
NEWS_LEVEL = [
    "|10{a}|07 reached |14Level {n}|07 — sharpening the antenna.",
    "|10{a}|07 beat their mentor and ranked up to |14Level {n}|07.",
]
NEWS_MARRY = [
    "|13{a}|07 and |13{b}|07 paired their devices. It's official. <3",
]
NEWS_BOSS = [
    "|12*** {a} SLAYED THE RED PINEAPPLE! The airwaves are free... for now. ***|07",
]
NEWS_RIVAL = [
    "|14{a}|07 hit |14Level {n}|07 — she's coming for the Pineapple.",
]
NEWS_FLAVOR = [
    "|08A drunken old operator reports a Red Pineapple sighting near the water tower.|07",
    "|08More IoT devices went dark today. The botnet grows.|07",
    "|08Someone is selling 0-days in the back of the Darknet Market.|07",
]


def weapon(tier: int) -> tuple[str, int, int]:
    """1-based tier -> (name, price, payload). Clamped to valid range."""
    t = max(1, min(tier, len(WEAPONS)))
    return WEAPONS[t - 1]


def armor(tier: int) -> tuple[str, int, int]:
    t = max(1, min(tier, len(ARMOR)))
    return ARMOR[t - 1]


def enemies_for(level: int) -> list[tuple[str, int, int, int, int]]:
    lvl = max(1, min(level, 11))
    return ENEMIES.get(lvl, ENEMIES[1])
