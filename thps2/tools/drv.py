"""Driver state S of an instance (field offsets of thps2_link.c's S, -O2 layout). python -I drv.py [A B]"""
import struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu
MAP = Path(__file__).absolute().parents[1] / "patch" / "thps2.map"
BASE = next(int(l.split()[0], 16) for l in open(MAP, encoding="latin-1") if l.split()[1:] == ["__bss_org"])


def state(inst):
    emu.INST = inst
    d = emu.read(BASE, 360)
    i = lambda o: struct.unpack_from("<i", d, o)[0]
    r = dict(role=i(216), prevfe=i(224), waiting=i(228), mskind=i(232), lm=i(284))
    r.update(zip(("round", "lw", "lsent", "rl", "zn", "zrx", "go", "ep"), d[288:296]))
    r.update(t=i(296), quitrx=d[307], fe=struct.unpack("<i", emu.read(0x800d8394, 4))[0])
    return r


if __name__ == "__main__":
    for x in sys.argv[1:] or ["A", "B"]:
        print(x, state(x))
