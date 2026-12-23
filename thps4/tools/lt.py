"""One tap on an instance on the lockstep link menus (waits until both consoles are calm), then a
screenshot of both: analysis/shots/lt_A.png / lt_B.png.   python -I lt.py INST BTN[,BTN...] [after]"""
import struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu, drv

SHOTS = Path(__file__).absolute().parents[1] / "analysis" / "shots"


def calm():
    for i in "AB":
        emu.INST = i
        if emu.read(drv.BASE + 306, 1)[0] < 20:
            return False
    return True


inst, btns = sys.argv[1], sys.argv[2].split(",")
after = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
for b in btns:
    t0 = time.time()
    while drv.state(inst)["lm"] == 1 and not calm() and time.time() - t0 < 20:
        time.sleep(0.3)
    emu.INST = inst
    emu.tap(1, b, 150)
    time.sleep(after)
for i in "AB":
    emu.INST = i
    emu.shot(SHOTS / f"lt_{i}.png")
    s = drv.state(i)
    print(i, "fe", s["fe"], "lm", s["lm"], "p1", struct.unpack("<i", emu.read(0x800C5344, 4))[0],
          "p2", struct.unpack("<i", emu.read(0x800C5350, 4))[0])
