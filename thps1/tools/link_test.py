"""Two-instance lockstep test: A plays P1 and draws only P1's camera, B plays P2 and draws only
P2's camera. Pad input travels between them through files (emulator/link/), with a fixed input
delay, and each side gets its own random extra vblanks (different machine timing).
Both start from the same save state file and must end with identical game state.

Usage: python -I link_test.py FRAMES DELAY PERTURB [K|a] [STATE]
  K=a: per-frame K agreed between the two sides (max of the vblanks each frame really took).
"""
import importlib.util, struct, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
LINK = ROOT / "emulator" / "link"
OUT = ROOT / "analysis" / "link"
SHOTS = ROOT / "analysis" / "shots"
LINK.mkdir(exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)

frames, delay, pert = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
K = sys.argv[4] if len(sys.argv) > 4 else "2"
STATE = sys.argv[5] if len(sys.argv) > 5 else "thps2p"
REG = [(0x801f0600, 3072), (0x800d1080, 8192)]
VT, SINGLE, P2CAM = "800478c8=00000000", "80025140=00001821", "800251c8=24050001"
SETUP = {"A": (1, [VT, SINGLE], 1111), "B": (2, [VT, SINGLE, P2CAM], 2222)}
TIME = {0x800d1a20, 0x800d1a24}
# Known per-console render / audio state (see STATUS.md, "Viewport única").
LOCAL = {0x800d2048, 0x800d217c, 0x800d2180, 0x800d2184, 0x800d2198, 0x800d219c, 0x800d21a0,
         0x800d1730, 0x800d1a54, 0x800d1654, 0x800d1ab0, 0x800d1ab4, 0x800d1ab8, 0x800d1abc,
         0x800d2b5c, 0x800d2b60, 0x800d2b64, 0x800d2b68, 0x801f0dc8, 0x801f0f08, 0x800d21b8, 0x800d21bc, 0x800d21c0, 0x800d21c4,
         # sound engine (gp+0xa24/0xa28) and SPU voice attributes read back (800d2b8c..)
         0x800d1aa4, 0x800d1aa8, *range(0x800d2b8c, 0x800d2ba0, 4),
         # memory card state machine polled on the GAME OVER screen (gp+0x300..0x33c)
         *range(0x800d1380, 0x800d13c0, 4)}


def call(inst, line, **kw):
    emu.INST = inst
    return emu.cmd(line, **kw)


for f in LINK.glob("*.txt"):
    f.unlink()
w = " ".join(f"{a:08x}:{n}" for a, n in REG)
for inst, (port, patches, seed) in SETUP.items():
    print(inst, call(inst, f"stateget {STATE}"), call(inst, "patch " + " ".join(patches)))
for inst, (port, patches, seed) in SETUP.items():
    print(inst, call(inst, f"link {frames} {delay} {pert} {seed} {port} vt={K} {w}"))

t0 = time.time()
while True:
    st = {i: call(i, "linkstatus") for i in SETUP}
    done = all(s != "none" and int(s.split("/")[0]) >= frames for s in st.values())
    if done or time.time() - t0 > 60 + frames / 10:
        break
    time.sleep(1)
print("status:", st, f"{time.time() - t0:.0f}s")

logs = {}
for inst in SETUP:
    log = call(inst, "testdump", binary=True).decode().splitlines()
    emu.INST = inst; emu.shot(SHOTS / f"link_{inst}.png")
    call(inst, "linkstop")
    (OUT / f"{inst}.log").write_text("\n".join(log))
    logs[inst] = [bytes.fromhex(l.split()[1]) for l in log]


def name(i):
    if i < 12:
        return "RNG"
    i -= 12
    for a, n in REG:
        if i < n:
            return a + i
        i -= n
    return "K"


A, B = logs["A"], logs["B"]
print("frames logged:", len(A), len(B))
rng = next((f for f, (x, y) in enumerate(zip(A, B)) if x[:12] != y[:12]), None)
print("RNG:", "IDENTICAL" if rng is None else f"diverges at frame {rng}")
ks = {n: [x[-4] for x in L] for n, L in logs.items()}
print("K sequence:", "IDENTICAL" if ks["A"] == ks["B"] else "DIFFERENT",
      " histogram:", {k: ks["A"].count(k) for k in sorted(set(ks["A"]))},
      f" game vblanks: {sum(ks['A'])} in {len(ks['A'])} frames")
print("match loop exit frame:", {i: s.split("exit=")[1].split()[0] for i, s in st.items()})
bad, local = {}, {}
for f, (x, y) in enumerate(zip(A, B)):
    for i in range(12, len(x), 4):
        if x[i:i + 4] != y[i:i + 4]:
            a = name(i)
            if a in TIME:
                continue
            d = local if a in LOCAL else bad
            d.setdefault(a, (f, struct.unpack_from("<I", x, i)[0], struct.unpack_from("<I", y, i)[0]))
print(f"known per-console fields that differ: {len(local)}")
print(f"OTHER fields that differ: {len(bad)}")
for a, (f, x, y) in sorted(bad.items(), key=lambda kv: kv[1][0])[:30]:
    print(f"   frame {f:4d} {a:08x} A={x:#x} B={y:#x}")
