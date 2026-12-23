"""Match-start handshake test, driven through the real menus of both instances.

Both instances sit on the post-match menu of a 2P match. Each one picks a course on its own:
A (host) keeps the current course, B (guest) moves one course to the right, and B's own
player (P2) is switched to another skater. The handshake at StartLevel must make both load
the host's course with the guest's P2 skater; then the lockstep runs FRAMES frames.

Usage: python -I handshake_test.py FRAMES DELAY PERTURB [P2_SKATER]
"""
import importlib.util, struct, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
LINK, OUT, SHOTS = ROOT / "emulator" / "link", ROOT / "analysis" / "handshake", ROOT / "analysis" / "shots"
LINK.mkdir(exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
frames, delay, pert = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
p2sk = int(sys.argv[4]) if len(sys.argv) > 4 else 3
REG = [(0x801f0600, 0x2a00), (0x800d1080, 8192)]   # objects incl. both skaters, gp data
VT, SINGLE, P2CAM = "800478c8=00000000", "80025140=00001821", "800251c8=24050001"
ROLE = {"A": ("host", [SINGLE], 1111), "B": ("guest", [SINGLE, P2CAM], 2222)}   # VT: netarm, per session


def call(inst, line, **kw):
    emu.INST = inst
    return emu.cmd(line, **kw)


def tap(inst, btn, after):
    emu.INST = inst; emu.tap(1, btn, 120); time.sleep(after)


def shot(inst, tag):
    emu.INST = inst; emu.shot(SHOTS / f"hs_{inst}_{tag}.png")


for f in LINK.glob("*"):
    f.unlink()
w = " ".join(f"{a:08x}:{n}" for a, n in REG)
for inst, (role, patches, seed) in ROLE.items():
    call(inst, "patch " + " ".join(patches)); print(inst, call(inst, "apply"))
    print(inst, call(inst, f"netarm {role} {frames} {delay} {pert} {seed} vt=a {w}"))
call("B", f"w32 800d16d8 {p2sk:08x}")          # guest's own player picks another skater

# --from-match: end the running match first (pause -> END RUN -> CONTINUE).
if "--from-match" in sys.argv:
    for inst in ROLE:
        tap(inst, "START", 1.5)
        for _ in range(3):
            tap(inst, "DOWN", 0.4)
        tap(inst, "CROSS", 3.0); tap(inst, "CROSS", 3.0)
# Both on the post-match menu (RETRY highlighted): open LEVEL SELECT.
for inst in ROLE:
    tap(inst, "DOWN", 0.5); tap(inst, "CROSS", 4.0)
    shot(inst, "1_levelsel")
tap("B", "RIGHT", 1.5)                          # guest wants a different course
for inst in ROLE:
    tap(inst, "CROSS", 0.5)
time.sleep(4)
for inst in ROLE:
    shot(inst, "2_tips"); tap(inst, "CROSS", 0.5)

t0 = time.time()
while True:
    st = {i: call(i, "netstatus") for i in ROLE}
    done = all("|" in s and s.split("| ")[1].split("/")[0].isdigit()
               and int(s.split("| ")[1].split("/")[0]) >= int(s.split("| ")[1].split("/")[1].split()[0]) > 0
               for s in st.values())
    if done or time.time() - t0 > 120 + frames / 10:
        break
    time.sleep(2)
print(st)
logs = {}
for inst in ROLE:
    shot(inst, "3_match")
    log = call(inst, "testdump", binary=True).decode().splitlines()
    (OUT / f"{inst}.log").write_text("\n".join(log))
    logs[inst] = [bytes.fromhex(l.split()[1]) for l in log]
    call(inst, "netoff")
A, B = logs["A"], logs["B"]
print("frames logged:", len(A), len(B))
print("RNG:", "IDENTICAL" if all(x[:12] == y[:12] for x, y in zip(A, B)) else "DIFFERENT")
n = REG[0][1]
obj = {}
for f, (x, y) in enumerate(zip(A, B)):
    for i in range(12, 12 + n, 4):
        if x[i:i + 4] != y[i:i + 4]:
            obj.setdefault(0x801f0600 + i - 12, (f, x[i:i + 4].hex(), y[i:i + 4].hex()))
sk = struct.unpack_from("<II", A[-1], 12 + n + 0x748)
print("skater objects (gp+0x748/0x74c):", [hex(v) for v in sk])
print(f"object-region fields that ever differ: {len(obj)}")
for a, (f, x, y) in sorted(obj.items()):
    print(f"   {a:08x} first frame {f:4d}  A={x} B={y}")
