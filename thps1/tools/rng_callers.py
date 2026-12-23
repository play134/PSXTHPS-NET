"""Histogram RNG callers (by return address) for an unperturbed and a perturbed run.
Usage: python -I rng_callers.py FRAMES PERTURB [ADDR=WORD,...]"""
import importlib.util, sys, time
from pathlib import Path
spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
frames, pert = int(sys.argv[1]), int(sys.argv[2])
import os
TARGET = os.environ.get("RA_TARGET", "8004794c")
patches = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] else []
extra = sys.argv[4] if len(sys.argv) > 4 else ""   # e.g. vt=2
print(emu.cmd("patch " + " ".join(patches)))

def run(p, frames_to_log):
    emu.cmd(f"rahist {TARGET}"); emu.cmd(f"test {frames_to_log} {p} 12345 {extra}".strip())
    while True:
        st = emu.cmd("teststatus")
        if st == "none":
            time.sleep(0.1); continue
        d, t = map(int, st.split("/"))
        if d >= t: break
        time.sleep(0.3)
    h = {int(k, 16): int(v) for k, v in (l.split() for l in emu.cmd("rahist dump").splitlines())}
    emu.cmd("rahist off"); emu.cmd("teststop")
    return h

h0, h2 = run(0, frames), run(pert, frames)
for ra in sorted(set(h0) | set(h2)):
    flag = "<-- differs" if h0.get(ra, 0) != h2.get(ra, 0) else ""
    print(f"{ra:08x}  base={h0.get(ra,0):5d}  perturbed={h2.get(ra,0):5d}  {flag}")
