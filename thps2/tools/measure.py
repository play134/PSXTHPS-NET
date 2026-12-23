"""In a linked match at SELECT TIME (flow.py --until match): pick TEN MINUTES, both skate for SEC
seconds; prints game ticks per second (CHK=16 ticks per check), stalls/s and CRC loss per side.
  python -I measure.py [SEC]"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu, drv, linkstat
SEC = float(sys.argv[1]) if len(sys.argv) > 1 else 40
H = [i for i in "AB" if drv.state(i)["role"] == 1][0]
emu.INST = H
for b in ("DOWN", "DOWN", "DOWN", "CROSS"):
    emu.tap(1, b, 150); time.sleep(1.5)
time.sleep(4)
s0 = {i: linkstat.stats(i) for i in "AB"}; t0 = time.time()
while time.time() - t0 < SEC:
    for i in "AB":
        emu.INST = i; emu.pad(1, "UP", 1)
    time.sleep(1.5)
    for i in "AB":
        emu.INST = i; emu.tap(1, "CROSS", 300)
for i in "AB":
    emu.INST = i; emu.pad(1, "UP", 0)
dt = time.time() - t0
for i in "AB":
    s = linkstat.stats(i); d = {k: s[k] - s0[i][k] for k in s}
    tot = d["ok"] + d["badcrc"]
    print("%s ticks/s %.1f  stalls/s %.0f  crc loss %.0f%%  retx %d  desync %d end %d" % (
        i, d["checks"] * 16 / dt, d["stalls"] / dt, 100.0 * d["badcrc"] / max(tot, 1), d["retx"],
        s["desync"], s["end"]), flush=True)
