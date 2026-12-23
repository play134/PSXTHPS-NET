"""Both instances at the main menu (cursor on TWO PLAYER, see relaunch.sh) -> linked match.

LINK 2 PLAYERS on both (guest first), then on the lockstep menus: Trick attack, skaters (host
keeps its own, guest two down the PRO SKATERS list), handicaps, the first level; X on both
loading screens.

  python -I flow.py [--until menus|level|match]
"""
import argparse, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu, drv, linkstat, to_main

SHOTS = Path(__file__).absolute().parents[1] / "analysis" / "shots"


def emu_r32(inst, addr):
    emu.INST = inst
    return struct.unpack("<I", emu.read(addr, 4))[0]


def calm():
    # both consoles calm (no CD work for CALM ticks): only then do the link menus take the pads
    for i in "AB":
        emu.INST = i
        if emu.read(drv.BASE + 306, 1)[0] < 20:
            return False
    return True


def tap(inst, btn, after=1.0, ms=150):
    if drv.state(inst)["lm"] == 1:
        t0 = time.time()
        while time.time() - t0 < 20:
            if calm():
                time.sleep(1.0)
                if calm():
                    break
            time.sleep(0.3)
    emu.INST = inst
    emu.tap(1, btn, ms)
    time.sleep(after)


def shot(tag):
    for i in "AB":
        emu.INST = i
        emu.shot(SHOTS / f"flow_{i}_{tag}.png")


def wait(cond, what, limit=60):
    t0 = time.time()
    while not cond():
        if time.time() - t0 > limit:
            shot("stuck")
            raise SystemExit(f"timeout: {what}: {drv.state('A')} {drv.state('B')}")
        time.sleep(0.5)


ap = argparse.ArgumentParser()
ap.add_argument("--until", default="match", help="menus, level, match or play")
ap.add_argument("--mode", type=int, default=0, help="0 Trick attack, 1 Graffiti, 2 HORSE, 3 Tag, 4 Free skate")
ap.add_argument("--from", dest="start", default="main", help="main, level or match (at SELECT TIME)")
a = ap.parse_args()

roles = {i: drv.state(i)["role"] for i in "AB"}
if sorted(roles.values()) != [1, 2]:
    raise SystemExit(f"link not up: {roles}")
H = [i for i in "AB" if roles[i] == 1][0]
G = [i for i in "AB" if roles[i] == 2][0]
print(f"host={H} guest={G}", flush=True)

def to_link(i):
    # TWO PLAYER -> LINK 2 PLAYERS. A console left idle on the main menu plays the attract demo
    # (front-end state 6): START ends it, and the main menu comes back with its cursor on top
    for _ in range(15):
        s = drv.state(i)
        if s["waiting"] or s["lm"]:
            return
        if s["mskind"] == 1:
            tap(i, "CROSS", 2.0)
        elif s["fe"] == 0:
            emu.INST = i
            if to_main.to_two_player():
                tap(i, "CROSS", 4.0)
        else:
            tap(i, "START", 4.0)
    raise SystemExit(f"{i}: LINK 2 PLAYERS not reached: {drv.state(i)}")


if a.start == "main":
    for i in (G, H):
        to_link(i)
    wait(lambda: all(drv.state(i)["lm"] == 1 for i in "AB"), "pairing")
    time.sleep(3)
    shot("1_games")
    if a.until == "menus":
        sys.exit()
    # each screen loads from CD first: tap() waits until both consoles are calm; each step is
    # checked in the game's memory and tried again (a screen ignores the pads while it opens)
    fe = lambda: drv.state(H)["fe"]
    p2 = lambda: emu_r32(H, 0x800C5350)             # P2's skater (MM_SK2 + 12, the list cursor)
    for _ in range(a.mode):                         # the mode: Trick attack, Graffiti, HORSE,
        tap(H, "DOWN", 1.2, 40)                     # Tag, Free skate (a 150 ms tap may move two rows)
    for _ in range(5):
        if fe() != 9:
            break
        tap(H, "CROSS", 2.0)
    # P1 (host's pad): CONTINUE with the skater it has. P2 (guest's pad): PRO SKATERS, two down,
    # pick (back on CONTINUE), CONTINUE. The P2 menu is CONTINUE / PRO SKATERS / SECRET SKATERS
    # (the last one: unlock()).
    k0 = p2()
    tap(H, "CROSS", 3.0)
    for b in ("DOWN", "CROSS", "DOWN", "DOWN", "CROSS"):
        tap(G, b, 1.5 if b != "CROSS" else 3.0)
    print("P2 skater", k0, "->", p2(), flush=True)
    for _ in range(4):                              # CONTINUE -> handicaps
        if fe() == 19:
            break
        tap(G, "CROSS", 3.0)
    shot("2_handicap")
    for _ in range(6):                              # handicaps -> level select
        if fe() != 19:
            break
        tap(H, "CROSS", 1.0); tap(G, "CROSS", 2.0)
    shot("3_level")
    if a.until == "level":
        sys.exit()
if a.start != "match":
    for _ in range(6):                                  # the first level (X is ignored while the
        if all(drv.state(i)["lm"] == 2 for i in "AB"):  # preview loads: the link menus count pads
            break                                       # only when both consoles are calm)
        tap(H, "CROSS", 6.0)
    wait(lambda: all(drv.state(i)["lm"] == 2 for i in "AB"), "StartGame handshake")
    time.sleep(25)                                      # level load
    tap("A", "CROSS", 0.5); tap("B", "CROSS", 0.5)      # PRESS X TO PLAY
    time.sleep(10)
    shot("4_match")
    for i in "AB":
        s = linkstat.stats(i)
        print(i, {k: s[k] for k in ("sess", "frames", "checks", "desync", "end", "ok", "badcrc")})

if a.until == "play":
    tap(H, "UP", 1.5); tap(H, "CROSS", 4.0)         # SELECT TIME: ONE MINUTE
    t0 = time.time()
    while time.time() - t0 < 90:                    # both skate: UP held, X now and then
        for i in "AB":
            emu.INST = i; emu.pad(1, "UP", 1)
        time.sleep(1.5)
        for i in "AB":
            emu.INST = i; emu.tap(1, "CROSS", 300)
        st = [linkstat.stats(i) for i in "AB"]
        if any(x["desync"] or x["end"] for x in st):  # a bad sum, or the match is over
            break
    for i in "AB":
        emu.INST = i; emu.pad(1, "UP", 0)
    time.sleep(3)
    shot("5_play")
    for i in "AB":
        s = linkstat.stats(i)
        print(i, {k: s[k] for k in ("sess", "frames", "checks", "desync", "end")})
