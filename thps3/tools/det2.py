"""Determinism (base vs delayed frames) with virtual time, using dtlib's known-local filter.

Usage: python -I det2.py [-i A|B] STATE FRAMES PERTURB [K]
STATE is a file in emulator/states (without .state).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dtlib

if sys.argv[1:2] == ["-i"]:
    dtlib.emu.INST = sys.argv[2]; del sys.argv[1:3]
state, frames, pert = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
k = int(sys.argv[4]) if len(sys.argv) > 4 else 2
print(dtlib.emu.cmd("stateget " + state))
dtlib.set_patches([f"{dtlib.VT_STORE:08x}=00000000"])
a = dtlib.run("base", frames, 0, 1, k, state)
b = dtlib.run("pert", frames, pert, 4242, k, state)
text = dtlib.compare(f"{state}: delayed vs base (K={k}, known console-local fields filtered)", a[0], b[0])
print(text)
(dtlib.OUT / f"{state}_det.txt").write_text(text)
