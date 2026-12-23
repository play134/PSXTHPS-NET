"""Both instances skate for N seconds (UP held, X now and then), then a screenshot of each and the
link stats. Stops early on a desync or when the session ends.   python -I skate.py SECONDS [TAG]"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu, linkstat

SHOTS = Path(__file__).absolute().parents[1] / "analysis" / "shots"
secs = float(sys.argv[1]); tag = sys.argv[2] if len(sys.argv) > 2 else "skate"
t0 = time.time()
while time.time() - t0 < secs:
    for i in "AB":
        emu.INST = i; emu.pad(1, "UP", 1)
    time.sleep(1.5)
    for i in "AB":
        emu.INST = i; emu.tap(1, "CROSS", 300)
    if any(linkstat.stats(i)["desync"] or linkstat.stats(i)["end"] for i in "AB"):
        break
for i in "AB":
    emu.INST = i; emu.pad(1, "UP", 0)
time.sleep(2)
for i in "AB":
    emu.INST = i; emu.shot(SHOTS / f"{tag}_{i}.png")
    s = linkstat.stats(i)
    print(i, {k: s[k] for k in ("sess", "frames", "checks", "desync", "end", "badcrc", "retx")})
