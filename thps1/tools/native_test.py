"""Two-instance test of the native link driver (build/thps_net.exe on both, emulated SIO1 cable).

Both instances at the MAIN MENU (CAREER MODE highlighted), started with
  start_emulator.ps1 -PatchedExe thps_net.exe -Sio1Port 682x   (+ sio1pb.py + netbridge.py)
The driver decides host/guest by itself (th_stats[15]: 1 host = P1, 2 guest = P2). Both pick
LINK 2 PLAYERS (guest first, then host) and pair; from there the menus run in lockstep, the
host's pad driving P1 and the guest's pad P2 on both consoles, like two people.
Then: StartLevel handshake -> session 1 (live pads: nobody touches them) until GAME OVER,
CONTINUE + RETRY -> session 2 for --s2 seconds. With --poke 1 the guest's RNG is then broken
(both consoles must abort to GAME OVER) and a further RETRY must give a clean session 3.

  python -I native_test.py [--s2 SECONDS] [--poke 1]
"""
import argparse, importlib.util, struct, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
SHOTS = Path(__file__).absolute().parents[1] / "analysis" / "shots"
MAP = Path(__file__).absolute().parents[1] / "patch" / "thps.map"
STATS = next(int(l.split()[0], 16) for l in open(MAP) if l.split()[1:] == ["th_stats"])
NAMES = ["irq", "ok", "badcrc", "sent", "retx", "lineerr", "drops", "sess", "stalls", "checks",
         "desync", "end", "frames", "resets", "msgs", "role"]


def stats(inst):
    emu.INST = inst
    return dict(zip(NAMES, struct.unpack("<16I", emu.read(STATS, 64))))


def tap(inst, btn, after=0.8):
    emu.INST = inst; emu.tap(1, btn, 250); time.sleep(after * 2)


def shot(tag):
    for inst in "AB":
        emu.INST = inst; emu.shot(SHOTS / f"native_{inst}_{tag}.png")


def show(label):
    for inst in "AB":
        s = stats(inst)
        print(f"{label} {inst}:", " ".join(f"{k}={s[k]}" for k in NAMES))


ap = argparse.ArgumentParser()
ap.add_argument("--s2", type=int, default=30)
ap.add_argument("--poke", type=int, default=0)
ap.add_argument("--paired", action="store_true", help="already in the 2 PLAYERS menu, linked")
a = ap.parse_args()

roles = {i: stats(i)["role"] for i in "AB"}
if sorted(roles.values()) != [1, 2]:
    raise SystemExit(f"link not up: roles {roles}")
H = [i for i in "AB" if roles[i] == 1][0]
G = [i for i in "AB" if roles[i] == 2][0]
print(f"host={H} guest={G}")
show("start")

if not a.paired:                                       # LINK 2 PLAYERS on both, guest first
    for i in "AB":                                     # main-menu idle countdown (title/demo after
        emu.INST = i; emu.cmd("w32 800d1cb0 00100000")  # 1600 ticks): out of the way for the test
    for i in (G, H):
        tap(i, "DOWN"); tap(i, "DOWN"); tap(i, "CROSS", 2.0)
shot("0_paired")
show("paired")
m0 = {i: stats(i)["msgs"] for i in "AB"}               # linked menus exchange 'T' all the time
time.sleep(5)
if not all(stats(i)["msgs"] - m0[i] > 20 for i in "AB"):
    raise SystemExit("not linked (a menu tap was lost?): see analysis/shots/native_*_0_paired.png")
tap(H, "DOWN"); tap(H, "CROSS", 3.0)                   # TRICK ATTACK
shot("1_skaters")
tap(H, "CROSS", 1.0)                                   # P1 skater
tap(G, "RIGHT"); tap(G, "RIGHT"); tap(G, "CROSS", 3.0) # P2 skater
shot("2_after_skaters")
for _ in range(3):                                     # boards / course (defaults)
    tap(H, "CROSS", 0.8); tap(G, "CROSS", 2.0)
shot("3_before_load")

t0 = time.time(); last = 0
while time.time() - t0 < 420:                          # load, tips, whole match
    s = {i: stats(i) for i in "AB"}
    if all(s[i]["sess"] >= 1 and s[i]["end"] for i in "AB"):
        break
    for i in (H, G):                                   # PRESS X TO START: each console's own pad
        if s[i]["sess"] == 0 and time.time() - t0 > 20:
            tap(i, "CROSS", 0.25)
    if time.time() - last > 20:
        last = time.time(); show(f"t={int(time.time() - t0)}")
    time.sleep(3)
show("session 1 end")
shot("4_gameover")

def retry(label, wait):
    s0 = stats(H)["sess"]
    t = time.time()
    while stats(H)["sess"] == s0 and time.time() - t < 150:
        tap(H, "CROSS", 3.0)                           # CONTINUE -> post-match menu -> RETRY
    print(f"{label}: started after {int(time.time() - t)} s", flush=True)
    t = time.time()
    while time.time() - t < wait:
        time.sleep(2)
    show(label)


retry("session 2", a.s2)
shot("5_session2")
if a.poke:
    emu.INST = G; emu.cmd("w32 800d2238 12345678")     # break the guest's RNG: both must abort
    time.sleep(8)
    show("after poke")
    shot("6_abort")
    retry("session 3 (after abort)", a.s2)
    shot("7_session3")
