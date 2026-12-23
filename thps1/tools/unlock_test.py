"""Linked test of the unlockables (all open while linked, own career back afterwards) and of the
rumble (port 1 = the local player only). Both test instances at the MAIN MENU, like native_test.py.

  python -I unlock_test.py

The consoles start with different careers on purpose. Host: Officer Dick, course Roswell.
"""
import importlib.util, struct, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
SHOTS = ROOT / "analysis" / "shots"
SYM = {l.split()[1]: int(l.split()[0], 16) for l in open(ROOT / "patch" / "thps.map") if len(l.split()) == 2}
NAMES = "irq ok badcrc sent retx lineerr drops sess stalls checks desync end frames resets msgs role".split()
CAREER, OPENLV, SEEN = 0x800A684C, 0x800BF2C8, 0x800D1C24


def on(i, f, *a):
    emu.INST = i
    return f(*a)


def stats(i): return dict(zip(NAMES, struct.unpack("<16I", on(i, emu.read, SYM["th_stats"], 64))))
def own(i): return on(i, emu.read, CAREER, 154) + on(i, emu.read, OPENLV, 40) + on(i, emu.read, SEEN, 4)


def w(i, a, b):
    b = b + bytes(-len(b) % 4)
    for k in range(0, len(b), 4):
        on(i, emu.cmd, "w32 %x %x" % (a + k, struct.unpack_from("<I", b, k)[0]))


def tap(i, btn, after=1.6): on(i, emu.tap, 1, btn, 250); time.sleep(after)
def shot(tag): [on(i, emu.shot, SHOTS / f"unlock_{i}_{tag}.png") for i in "AB"]
def show(t): [print(t, i, {k: stats(i)[k] for k in ("sess", "end", "frames", "checks", "desync", "retx", "drops", "role")}, flush=True) for i in "AB"]


def check(ok, what):
    print("OK  " if ok else "FAIL", what, flush=True)
    if not ok:
        shot("fail"); raise SystemExit(1)


roles = {i: stats(i)["role"] for i in "AB"}
H = next(i for i in "AB" if roles[i] == 1); G = next(i for i in "AB" if roles[i] == 2)
print("host", H, "guest", G)
# guest: a career with 12 tapes for skater 2 and the School/Mall opened; host: nothing
w(H, CAREER, bytes(156)); w(H, OPENLV, bytes(40)); w(H, SEEN, bytes(4))
c = bytearray(156); c[28] = 12; c[32] = 0x1F; c[45] = 3
w(G, CAREER, bytes(c)); w(G, OPENLV, struct.pack("<10I", 1, 1, 1, 0, 0, 0, 0, 0, 0, 0)); w(G, SEEN, struct.pack("<I", 1))
before = {i: own(i) for i in "AB"}
check(before["A"] != before["B"], "careers differ before pairing")
for i in "AB":
    on(i, emu.cmd, "w32 800d1cb0 00100000")                # main-menu idle countdown
for i in (G, H):
    tap(i, "DOWN"); tap(i, "DOWN"); tap(i, "CROSS", 4)
time.sleep(3)
a, b = own("A"), own("B")
check(a[:154] == b[:154] and a[0] == 50 and a[4] == 255, "linked: both careers fully unlocked and equal")
for i in "AB":
    on(i, emu.cmd, "rumble %x" % SYM["th_rumble"])
tap(H, "DOWN"); tap(H, "CROSS", 6)                         # TRICK ATTACK


def cursor(): return struct.unpack("<2I", on(H, emu.read, 0x800D2304, 8))   # skater select, P1 P2


time.sleep(4)
for _ in range(8):
    if cursor()[0] == 10: break
    tap(H, "LEFT", 2.5)
for _ in range(4):
    if cursor()[1] == 2: break
    tap(G, "RIGHT", 2.5)
shot("1_skaters")
cur = [struct.unpack("<2I", on(i, emu.read, 0x800D2304, 8)) for i in "AB"]
check(cur[0] == cur[1] and cur[0][0] == 10, f"P1 can pick Officer Dick, same cursors on both {cur}")
w(H, 0x800BF2A0, bytes(40)); w(G, 0x800BF2A0, bytes(40))   # filled again when the course menu opens
tap(H, "CROSS"); tap(G, "CROSS", 10); shot("2_boards")
tap(H, "UP", 3); tap(G, "UP", 3); shot("3_lastboard")      # last board: needs 21 tapes
for _ in range(8):
    if any(on(H, emu.read, 0x800BF2A0, 36)): break
    tap(H, "CROSS", 2); tap(G, "CROSS", 3)
time.sleep(5); tap(H, "LEFT", 4); shot("4_course")
lv = {i: on(i, emu.read, 0x800BF2A0, 36) for i in "AB"}
check(all(v == struct.pack("<9I", *[1] * 9) for v in lv.values()), "all 9 courses open on both")
tap(H, "CROSS", 3)
t0 = time.time()
while any(stats(i)["frames"] == 0 and not on(i, emu.read, 0x800D1780, 4)[0] == 9 for i in "AB") and time.time() - t0 < 60:
    if all(stats(i)["sess"] >= 1 and stats(i)["checks"] > 0 for i in "AB"): break
    if time.time() - t0 > 20:
        for i in (H, G): tap(i, "CROSS", .3)
    time.sleep(1)
check(all(stats(i)["checks"] > 0 for i in "AB"), "match running in lockstep")
shot("5_match")
k = 0
while not all(stats(i)["end"] for i in "AB") and time.time() - t0 < 420:
    for i in ((H, G) if k % 2 else (G,)):                  # ollies: landings rumble
        on(i, emu.tap, 1, "CROSS", 300)
    k += 1; time.sleep(.4)
show("end"); shot("6_gameover")
check(all(stats(i)["desync"] == 0 and stats(i)["end"] == 1 for i in "AB"), "match ended normally, no desync")
for i, p in ((H, 0), (G, 1)):
    log = [l.split() for l in on(i, emu.cmd, "rumble").splitlines() if l]
    req = [l for l in log if l[0] == "R"]; port = [l for l in log if l[0] == "P"]
    mine = [l for l in req if int(l[2]) == p]
    print(f"rumble {i} (P{p + 1}): asked P1 {sum(l[2] == '0' for l in req)}, P2 {sum(l[2] == '1' for l in req)}; sent port1 {sum(l[2] == '0' for l in port)}, port2 {sum(l[2] == '1' for l in port)}")
    check(len(mine) > 0 and len(mine) != len(req), f"{i}: both players asked for rumble")
    check([l[3:] for l in port] == [l[3:] for l in mine] and all(l[2] == "0" for l in port), f"{i}: port 1 got exactly P{p + 1}'s rumble")
    on(i, emu.cmd, "rumble off")
emu.INST = H
time.sleep(8); tap(H, "CROSS", 5); shot("7_after")         # CONTINUE -> RETRY .. QUIT
check(all(own(i)[0] == 50 for i in "AB"), "still unlocked in the post-match menu")
tap(H, "UP", 3); shot("8_quit"); tap(H, "CROSS", 4); tap(H, "UP", 3); shot("9_sure"); tap(H, "CROSS", 18)
shot("10_mainmenu")
for i in "AB":
    check(own(i) == before[i], f"{i}: own career back")
