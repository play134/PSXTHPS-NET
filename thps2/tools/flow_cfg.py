"""Both instances paired at 2 PLAYER GAMES (flow.py --until menus) -> a chosen match, then both
play with varied pads until a bad sum, the end, or --minutes.

  python -I flow_cfg.py [--mode 4] [--p1 19] [--p2 18] [--level 4] [--minutes 6]

mode: item of 2 PLAYER GAMES counted from 0 (TRICK ATTACK 0 .. FREE SKATE 4); p1/p2: skater
index (secret ones 17-19 need the link unlock); level 0..10.
"""
import argparse, random, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu, drv, linkstat

ap = argparse.ArgumentParser()
ap.add_argument("--mode", type=int, default=4)
ap.add_argument("--p1", type=int, default=19)
ap.add_argument("--p2", type=int, default=18)
ap.add_argument("--level", type=int, default=4)
ap.add_argument("--minutes", type=float, default=6)
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()

H = [i for i in "AB" if drv.state(i)["role"] == 1][0]
G = "AB".replace(H, "")
print("host", H, "guest", G, flush=True)


def calm():
    for i in "AB":
        emu.INST = i
        if emu.read(drv.BASE + 306, 1)[0] < 20:
            return False
    return True


def tap(i, b, after=1.5):
    t0 = time.time()
    while time.time() - t0 < 20 and not calm():
        time.sleep(0.3)
    time.sleep(0.3)
    emu.INST = i
    emu.tap(1, b, 150)
    time.sleep(after)


def r32(i, addr):
    emu.INST = i
    return struct.unpack("<i", emu.read(addr, 4))[0]


fe = lambda: drv.state(H)["fe"]
SKCUR = 0x800C295C          # skater cursor of the player picking
# 2 PLAYER GAMES: the mode
for _ in range(a.mode):
    tap(H, "DOWN", 1.0)
tap(H, "CROSS", 4.0)
print("mode", r32(H, 0x800D839C), "fe", fe(), flush=True)


def pick(who, want):
    for _ in range(25):
        if r32(who, SKCUR) == want:
            break
        tap(who, "LEFT", 1.0)
    got = r32(who, SKCUR)
    tap(who, "CROSS", 2.5)
    return got


print("P1 cursor", pick(H, a.p1), flush=True)
for _ in range(4):                      # CONTINUE (if asked) until P2 picks
    if r32(G, SKCUR) != r32(H, SKCUR) or fe() != 2:
        break
    tap(H, "CROSS", 2.0)
print("P2 cursor", pick(G, a.p2), flush=True)
for _ in range(6):
    if fe() == 19 or fe() != 2:
        break
    tap(G, "CROSS", 2.0)
for _ in range(6):                      # handicaps
    if fe() != 19:
        break
    tap(H, "CROSS", 1.0)
    tap(G, "CROSS", 2.0)
time.sleep(3)
for _ in range(15):
    if r32(H, 0x800D8278) == a.level:
        break
    tap(H, "RIGHT", 2.0)
print("level cursor", r32(H, 0x800D8278), "skaters", r32(H, 0x800BC1E8), r32(H, 0x800BC1EC), flush=True)
for _ in range(6):
    if all(drv.state(i)["lm"] == 2 for i in "AB"):
        break
    tap(H, "CROSS", 6.0)
t0 = time.time()
while not all(drv.state(i)["lm"] == 2 for i in "AB"):
    if time.time() - t0 > 60:
        raise SystemExit("no StartGame handshake")
    time.sleep(1)
time.sleep(25)
for i in "AB":
    emu.INST = i
    emu.tap(1, "CROSS", 200)
time.sleep(5)
print("match", {i: linkstat.stats(i)["sess"] for i in "AB"}, flush=True)

rng = {i: random.Random(a.seed * 7 + ord(i)) for i in "AB"}
DIRS = ["UP", "DOWN", "LEFT", "RIGHT"]
BTNS = ["CROSS", "SQUARE", "CIRCLE", "TRIANGLE"]
held = {i: None for i in "AB"}
t0 = time.time()
last = 0
while time.time() - t0 < a.minutes * 60:
    for i in "AB":
        R = rng[i]
        emu.INST = i
        if held[i]:
            emu.pad(1, held[i], 0)
        held[i] = R.choice(DIRS) if R.random() < 0.8 else None
        if held[i]:
            emu.pad(1, held[i], 1)
        if R.random() < 0.6:
            emu.tap(1, R.choice(BTNS), R.choice((80, 200, 400)))
    time.sleep(0.7)
    st = {i: linkstat.stats(i) for i in "AB"}
    if any(s["desync"] or s["end"] for s in st.values()):
        break
    if time.time() - last > 30:
        last = time.time()
        print("%3.0fs" % (time.time() - t0), {i: (st[i]["checks"], st[i]["desync"]) for i in "AB"}, flush=True)
for i in "AB":
    emu.INST = i
    if held[i]:
        emu.pad(1, held[i], 0)
for i in "AB":
    s = linkstat.stats(i)
    print(i, {k: s[k] for k in ("sess", "checks", "desync", "end", "badcrc")}, flush=True)
