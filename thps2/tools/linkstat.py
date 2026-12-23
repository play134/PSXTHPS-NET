"""Driver counters (th_stats) of the instances. python -I linkstat.py [A B]"""
import re, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu

MAP = Path(__file__).absolute().parents[1] / "patch" / "thps2.map"
STATS = next(int(l.split()[0], 16) for l in open(MAP, encoding="latin-1") if l.split()[1:] == ["th_stats"])
NAMES = ["irq", "ok", "badcrc", "sent", "retx", "lineerr", "drops", "sess", "stalls", "checks",
         "desync", "end", "frames", "resets", "msgs", "role",
         "drops_lm", "why", "tick", "rxgap", "rxbytes", "maxirq", "dropped", "applied"]


def stats(inst):
    emu.INST = inst
    return dict(zip(NAMES, struct.unpack("<24I", emu.read(STATS, 96))))


if __name__ == "__main__":
    for i in sys.argv[1:] or ["A", "B"]:
        s = stats(i)
        print(i, " ".join(f"{k}={s[k]}" for k in NAMES))
