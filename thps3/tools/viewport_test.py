"""Single-viewport test: split vs P1-only vs P2-only (and P2-only with delayed frames).

All runs use virtual time K. Patches (applied after each state load):
  8003b3c8 = addu v1,zero,zero   screen mode always 0 (one full-screen viewport)
  8003b458 = addiu a1,zero,1     that viewport shows player index 1 (P2)
Usage: python -I viewport_test.py FRAMES PERTURB [K]
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dtlib

if sys.argv[1:2] == ["-i"]:
    dtlib.emu.INST = sys.argv[2]; del sys.argv[1:3]
frames, pert = int(sys.argv[1]), int(sys.argv[2])
k = int(sys.argv[3]) if len(sys.argv) > 3 else 2
VT = f"{dtlib.VT_STORE:08x}=00000000"
ONE = "8003b3c8=00001821"
P2 = "8003b458=24050001"
tag = "viewport"

print(dtlib.emu.cmd("stateget match2p"))
dtlib.set_patches([VT]);           split = dtlib.run("split", frames, 0, 1, k, tag)
dtlib.set_patches([VT, ONE]);      p1 = dtlib.run("p1", frames, 0, 1, k, tag)
SHOTS = dtlib.OUT.parent / "shots"
dtlib.emu.shot(str(SHOTS / "viewport_p1.png"))
dtlib.set_patches([VT, ONE, P2]);  p2 = dtlib.run("p2", frames, 0, 1, k, tag)
dtlib.emu.shot(str(SHOTS / "viewport_p2.png"))
p2p = dtlib.run("p2pert", frames, pert, 777, k, tag)
rep = [dtlib.compare("p1 vs split", split[0], p1[0]),
       dtlib.compare("p2 vs split", split[0], p2[0]),
       dtlib.compare("p2 vs p1 (the real case: each console draws its own camera)", p1[0], p2[0]),
       dtlib.compare("p2 delayed vs p1", p1[0], p2p[0])]
text = "\n".join(rep)
print(text)
(dtlib.OUT / "viewport_report.txt").write_text(text)
