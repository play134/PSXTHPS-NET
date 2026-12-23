"""Sanity check of a det2 run: skaters move, RNG advances, delays happened (vbA differs)."""
import sys, struct
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dtlib
state = sys.argv[1]; frames = int(sys.argv[2]) if len(sys.argv) > 2 else 300
dtlib.emu.cmd("stateget " + state)
dtlib.set_patches([f"{dtlib.VT_STORE:08x}=00000000"])
a, _ = dtlib.run("base", frames, 0, 1, 2, state + "_chk")
b, _ = dtlib.run("pert", frames, 6, 4242, 2, state + "_chk")
rng = [r[:12] for r in a]
print("RNG distinct values:", len(set(rng)))
sk0 = [r[24:24 + dtlib.SK] for r in a]
print("SK0 nonzero bytes frame0:", sum(1 for x in sk0[0] if x), " words changed 0->last:",
      sum(1 for i in range(0, dtlib.SK, 4) if sk0[0][i:i+4] != sk0[-1][i:i+4]))
print(dtlib.compare("pert vs base, unfiltered", a, b, limit=12, ignore_known=False))
