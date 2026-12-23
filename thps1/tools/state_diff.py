"""Per-frame comparison of game object region + gp data between an unperturbed and a perturbed run.
Usage: python -I state_diff.py FRAMES PERTURB "PATCHES" [vt=K]"""
import importlib.util, sys, time, struct
from pathlib import Path
spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
frames, pert = int(sys.argv[1]), int(sys.argv[2])
patches = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] else []
extra = sys.argv[4] if len(sys.argv) > 4 else ""
REG = [(0x801f0600, 3072), (0x800d1080, 8192)]
print(emu.cmd("patch " + " ".join(patches)))

def run(p):
    w = " ".join(f"{a:08x}:{n}" for a, n in REG)
    emu.cmd(f"test {frames} {p} 12345 {extra} {w}")
    while True:
        st = emu.cmd("teststatus")
        if st != "none":
            d, t = map(int, st.split("/"))
            if d >= t: break
        time.sleep(0.2)
    log = emu.cmd("testdump", binary=True).decode().splitlines()
    emu.cmd("teststop")
    return [bytes.fromhex(l.split()[1]) for l in log]

def name(i):
    if i < 12: return f"RNG+{i}"
    i -= 12
    for a, n in REG:
        if i < n: return f"{a + i:08x}"
        i -= n
    return "?"

# Time counters are expected to differ between runs; ignore them.
TIME = {0x800d1a20, 0x800d1a24}
import os
TIME |= {int(x, 16) for x in os.environ.get("IGNORE", "").split(",") if x}
def diffs(x, y):
    return [i for i in range(0, len(x), 4) if x[i:i+4] != y[i:i+4] and int(name(i), 16 if not name(i).startswith("RNG") else 10 if False else 16) not in TIME] if False else            [i for i in range(0, len(x), 4) if x[i:i+4] != y[i:i+4] and (name(i).startswith("RNG") or int(name(i), 16) not in TIME)]
A, B = run(0), run(pert)
first = next((i for i, (x, y) in enumerate(zip(A, B)) if diffs(x, y)), None)
print("frames compared:", len(A), " first frame with non-timer differences:", first)
tdiff = sum(1 for x, y in zip(A, B) if x != y)
print("frames where only timers differ:", tdiff if first is None else "n/a")
if first is not None:
    x, y = A[first], B[first]
    for i in diffs(x, y)[:30]:
        print(f"  {name(i)}: base={struct.unpack_from('<i', x, i)[0]} perturbed={struct.unpack_from('<i', y, i)[0]}")

# Summary over all frames: every field that ever differs, with its first frame.
firsts = {}
for f, (x, y) in enumerate(zip(A, B)):
    for i in diffs(x, y):
        firsts.setdefault(name(i), (f, struct.unpack_from('<i', x, i)[0], struct.unpack_from('<i', y, i)[0]))
obj = {k: v for k, v in firsts.items() if k.startswith("801f")}
print(f"\nfields that ever differ: {len(firsts)}  (object region 801f0600..801f11ff: {len(obj)})")
for k, (f, a, b) in sorted(firsts.items(), key=lambda kv: kv[1][0])[:40]:
    print(f"  frame {f:3d}  {k}  base={a} perturbed={b}")
