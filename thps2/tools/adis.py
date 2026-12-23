"""Annotated disassembly: names jal targets and gp/lui data from names.txt.

Usage: python -I adis.py EXE START END
names.txt (next to this script, in analysis/): lines 'ADDR name'.
"""
import importlib.util
import re
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("md", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)

GP = 0x800D27EC
names = {}
nf = Path(__file__).resolve().parent.parent / "analysis" / "names.txt"
if nf.exists():
    for line in nf.read_text().splitlines():
        p = line.split(None, 1)
        if len(p) == 2 and not line.startswith("#"):
            names[int(p[0], 16)] = p[1].strip()


def s16(x):
    return x - 0x10000 if x & 0x8000 else x


exe = md.Exe(sys.argv[1])
a0, a1 = int(sys.argv[2], 16), int(sys.argv[3], 16)
lui = {}
for a in range(a0, a1, 4):
    w = exe.word(a)
    op = w >> 26
    txt = md.dis(a, w)
    note = ""
    if op in (2, 3):
        t = ((a + 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
        note = names.get(t, "")
    elif op == 0x0F:
        lui[(w >> 16) & 31] = (w & 0xFFFF) << 16
    else:
        rs = (w >> 21) & 31
        if op in (0x09, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 0x0D):
            if rs == 28:
                v = (GP + s16(w & 0xFFFF)) & 0xFFFFFFFF
                note = f"[{v:08x}] " + names.get(v, "")
            elif rs in lui:
                v = (lui[rs] | (w & 0xFFFF)) if op == 0x0D else (lui[rs] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                note = f"[{v:08x}] " + names.get(v, "")
    if w == 0x03E00008:
        lui.clear()
    print(f"{a:08x}  {w:08x}  {txt:40s} {note}")
