"""THPS2 determinism test on one instance, from the in-memory save state.

Each run loads the state, drives both pads from the same frame-indexed script and logs
per gameplay frame: RNG (12), RNG2 (12), skater 0 and 1 objects (SK bytes each) and the
watched global regions. Runs:
  base  : no perturbation
  base2 : no perturbation again (must match base exactly)
  pert  : random extra vblanks (1..PERTURB) before ReadPads on ~1/3 of the frames
With --vt=K the runs use virtual time: the VSync callback's vbB store is patched out and
the hook adds K to vbB each frame.

Usage: python -I determinism.py FRAMES PERTURB [--vt=K] [--patch=ADDR=WORD,...] [--tag NAME]
"""
import importlib.util
import struct
import sys
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(emu)
OUT = Path(__file__).absolute().parents[1] / "analysis" / "determinism"
OUT.mkdir(parents=True, exist_ok=True)

SK = 0x1de0
WATCH = [(0x800d5000, 0x3000), (0x800d8000, 0x1000)]
VT_STORE = 0x8004e7c8   # VSyncCB: sw v0, gp+0x48e0 (vbB)
# expected to differ (timers): vbA, vbB, frame pacing copy of vbA, FrameTimeStep's last vbB
IGNORE = {0x800d70c8, 0x800d70cc, 0x800d6480, 0x800d6570}

args = sys.argv[1:]
frames, perturb = int(args[0]), int(args[1])
vt = next((int(a[5:]) for a in args if a.startswith("--vt=")), 0)
patches = next((a.split("=", 1)[1] for a in args if a.startswith("--patch=")), "")
tag = args[args.index("--tag") + 1] if "--tag" in args else ("vt%d" % vt)
plist = [p for p in patches.split(",") if p]
if vt:
    plist.append(f"{VT_STORE:08x}=00000000")
print(emu.cmd("patch " + " ".join(plist)))

LAYOUT = [("RNG", None, 12), ("RNG2", None, 12), ("SK0", None, SK), ("SK1", None, SK)] + \
         [(f"{a:08x}", a, n) for a, n in WATCH]


def run(name, pert, seed):
    w = " ".join(f"{a:08x}:{n}" for a, n in WATCH)
    extra = f"vt={vt}" if vt else ""
    print(name, emu.cmd(f"test {frames} {pert} {seed} sk={SK} {extra} {w}"), end=" ", flush=True)
    t0 = time.time()
    while True:
        st = emu.cmd("teststatus")
        if st != "none":
            d, t = map(int, st.split("/"))
            if d >= t:
                break
        if time.time() - t0 > 1800:
            raise SystemExit("timeout " + st)
        time.sleep(0.5)
    blob = emu.cmd("testdump", binary=True, timeout=120)
    ram = emu.cmd("testram", binary=True)
    emu.cmd("teststop")
    recs, o = [], 0
    while o < len(blob):
        n = struct.unpack_from("<I", blob, o)[0]
        recs.append(blob[o + 4:o + 4 + n])
        o += 4 + n
    (OUT / f"{tag}_{name}.ram").write_bytes(ram)
    print(f"{len(recs)} frames, {time.time() - t0:.0f}s")
    return recs, ram


def field(i):
    for nm, base, n in LAYOUT:
        if i < n:
            if base is None:
                return f"{nm}+{i:#x}", None
            return f"{base + i:08x}", base + i
        i -= n
    return "?", None


def diffs(x, y):
    out = []
    for i in range(0, min(len(x), len(y)), 4):
        if x[i:i + 4] != y[i:i + 4]:
            nm, addr = field(i)
            if addr is not None and addr in IGNORE:
                continue
            out.append((i, nm))
    return out


base = run("base", 0, 1)
base2 = run("base2", 0, 1) if "--nobase2" not in args else None
pert = run("pert", perturb, 12345)
report = []
for name, (recs, ram) in [x for x in (("base2", base2), ("pert", pert)) if x[1]]:
    firsts = {}
    for f, (x, y) in enumerate(zip(base[0], recs)):
        for i, nm in diffs(x, y):
            if nm not in firsts:
                firsts[nm] = (f, struct.unpack_from("<I", x, i)[0], struct.unpack_from("<I", y, i)[0])
    rng = [k for k in firsts if k.startswith("RNG")]
    sk = [k for k in firsts if k.startswith("SK")]
    report.append(f"{name} vs base: {len(firsts)} fields ever differ (RNG {len(rng)}, skaters {len(sk)})")
    for k, (f, a, b) in sorted(firsts.items(), key=lambda kv: kv[1][0])[:60]:
        report.append(f"  frame {f:4d}  {k:14s} base={a:08x} {name}={b:08x}")
    diff = [i for i in range(len(ram)) if ram[i] != base[1][i]]
    report.append(f"  RAM bytes differing at the last frame: {len(diff)}")
text = "\n".join(report)
print(text)
(OUT / f"{tag}_report.txt").write_text(text)
