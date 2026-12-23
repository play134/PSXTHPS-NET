"""Does drawing only one player's viewport change the simulation?

Runs the same input script from the in-memory save state with virtual time (vt) under:
  split : normal 2P split screen (baseline)
  p1    : forced full-screen single viewport, player 1 camera
  p2    : forced full-screen single viewport, player 2 camera
  p2pert: like p2, plus random extra vblanks (stalled link)
and compares per-frame RNG + object region + gp data against the baseline.
Usage: python -I viewport_test.py FRAMES PERTURB [K]
"""
import importlib.util, struct, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
SHOTS = ROOT / "analysis" / "shots"
OUT = ROOT / "analysis" / "viewport"
OUT.mkdir(parents=True, exist_ok=True)

frames, pert = int(sys.argv[1]), int(sys.argv[2])
K = sys.argv[3] if len(sys.argv) > 3 else "2"
REG = [(0x801f0600, 3072), (0x800d1080, 8192)]
VT = ["800478c8=00000000"]                      # vbB no longer advanced by the vblank IRQ
SINGLE = ["80025140=00001821"]                  # split mode read -> 0 (one full-screen viewport)
P2CAM = ["800251c8=24050001"]                   # that viewport uses player index 1
CONFIGS = [("split", VT, 0), ("p1", VT + SINGLE, 0), ("p2", VT + SINGLE + P2CAM, 0),
           ("p2pert", VT + SINGLE + P2CAM, pert)]
TIME = {0x800d1a20, 0x800d1a24}


def run(name, patches, p):
    emu.cmd("patch " + " ".join(patches))
    w = " ".join(f"{a:08x}:{n}" for a, n in REG)
    emu.cmd(f"test {frames} {p} 12345 vt={K} {w}")
    while True:
        st = emu.cmd("teststatus")
        if st != "none":
            d, t = map(int, st.split("/"))
            if d >= t:
                break
        time.sleep(0.2)
    log = emu.cmd("testdump", binary=True).decode().splitlines()
    emu.shot(SHOTS / f"viewport_{name}.png")
    emu.cmd("teststop")
    (OUT / f"{name}.log").write_text("\n".join(log))
    return [bytes.fromhex(l.split()[1]) for l in log]


def name(i):
    if i < 12:
        return f"RNG+{i}"
    i -= 12
    for a, n in REG:
        if i < n:
            return f"{a + i:08x}"
        i -= n
    return "?"


def diffs(x, y):
    return [i for i in range(0, len(x), 4) if x[i:i + 4] != y[i:i + 4]
            and (name(i).startswith("RNG") or int(name(i), 16) not in TIME)]


res = {n: run(n, pt, p) for n, pt, p in CONFIGS}
base = res["split"]
for n in res:
    if n == "split":
        continue
    A = res[n]
    rng = next((f for f, (x, y) in enumerate(zip(base, A)) if x[:12] != y[:12]), None)
    firsts = {}
    for f, (x, y) in enumerate(zip(base, A)):
        for i in diffs(x, y):
            firsts.setdefault(name(i), (f, struct.unpack_from("<i", x, i)[0], struct.unpack_from("<i", y, i)[0]))
    obj = [k for k in firsts if k.startswith("801f")]
    print(f"{n} vs split: frames={len(A)} RNG {'IDENTICAL' if rng is None else f'diverges at frame {rng}'};"
          f" fields differing={len(firsts)} (object region: {len(obj)})")
    for k, (f, a, b) in sorted(firsts.items(), key=lambda kv: kv[1][0])[:25]:
        print(f"    frame {f:4d}  {k}  split={a:#x} {n}={b:#x}")
