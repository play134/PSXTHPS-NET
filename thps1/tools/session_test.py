"""Full link-session test, from the MAIN MENU of both instances (CAREER MODE highlighted).

Menus are mirrored (each console's port-1 pad shows up as the other console's remote
player), so only A drives P1 and only B drives P2, exactly as two people with one pad each:
  A: 2 PLAYERS, TRICK ATTACK, P1 skater; B: P2 picks a different skater; boards/course.
StartLevel handshake -> session 1 lockstep (script input, consistency check every CHK
frames) until GAME OVER, then CONTINUE + RETRY -> session 2 for a while.

Usage: python -I session_test.py DELAY PERTURB [CHK] [SESSION2_SECONDS]
"""
import importlib.util, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
LINK, OUT, SHOTS = ROOT / "emulator" / "link", ROOT / "analysis" / "session", ROOT / "analysis" / "shots"
LINK.mkdir(exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
delay, pert = int(sys.argv[1]), int(sys.argv[2])
chk = int(sys.argv[3]) if len(sys.argv) > 3 else 16
s2 = int(sys.argv[4]) if len(sys.argv) > 4 else 30
SINGLE, P2CAM = "80025140=00001821", "800251c8=24050001"
ROLE = {"A": ("host", [SINGLE], 1111), "B": ("guest", [SINGLE, P2CAM], 2222)}


def call(inst, line, **kw):
    emu.INST = inst
    return emu.cmd(line, **kw)


def tap(inst, btn, after=0.8):
    emu.INST = inst; emu.tap(1, btn, 150); time.sleep(after)


def shot(tag):
    for inst in ROLE:
        emu.INST = inst; emu.shot(SHOTS / f"sess_{inst}_{tag}.png")


def status():
    return {i: call(i, "netstatus") for i in ROLE}


for f in LINK.glob("*"):
    f.unlink()
for inst, (role, patches, seed) in ROLE.items():
    call(inst, "patch"); call(inst, "apply")            # stock code; session patches are netarm's
    print(inst, call(inst, f"netarm {role} 100000 {delay} {pert} {seed} vt=a chk={chk}"))

tap("A", "DOWN", 0.8); tap("A", "CROSS", 2.5)          # 2 PLAYERS
tap("A", "DOWN", 0.8); tap("A", "CROSS", 3.0)          # TRICK ATTACK
shot("1_skaters")
tap("A", "CROSS", 1.0)                                 # P1 skater (default)
tap("B", "RIGHT", 0.8); tap("B", "RIGHT", 0.8); tap("B", "CROSS", 3.0)   # P2 skater
shot("2_after_skaters")
for _ in range(3):                                     # boards / course (defaults)
    tap("A", "CROSS", 0.8); tap("B", "CROSS", 2.0)
shot("3_before_load")

t0 = time.time()
while time.time() - t0 < 400:                          # load, tips screen, whole match
    st = status()
    if "S1:" in st["A"] and "S1:" in st["B"]:
        break
    if "sess=0" in st["A"] and time.time() - t0 > 20:
        tap("A", "CROSS", 0.5)                         # "PRESS X TO START" (mirrored to B)
    time.sleep(3)
print("session 1:", st)
shot("4_gameover")

for inst in ROLE:
    log = call(inst, "netlog 1", binary=True)
    (OUT / f"{inst}_s1.log").write_bytes(log)
A = [l.split()[1][:24] for l in (OUT / "A_s1.log").read_text().splitlines()]
B = [l.split()[1][:24] for l in (OUT / "B_s1.log").read_text().splitlines()]
print(f"session 1 frames A={len(A)} B={len(B)}; RNG", "IDENTICAL" if A == B else "DIFFERENT")

tap("A", "CROSS", 3.0)                                 # CONTINUE -> post-match menu
shot("5_postmatch")
tap("A", "CROSS", 2.0)                                 # RETRY
time.sleep(s2)
print("session 2:", status())
shot("6_retry")
