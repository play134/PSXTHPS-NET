"""List stores of a call's return value (v0) to base+OFF within N words after each jal TARGET.

Usage: python -I fieldst.py EXE TARGET [N]
Prints offset counts (the struct fields that receive the result).
"""
import importlib.util, sys
from collections import Counter
spec = importlib.util.spec_from_file_location("md", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec); spec.loader.exec_module(md)
e = md.Exe(sys.argv[1]); ws = dict(e.words()); t = int(sys.argv[2], 16)
n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
j = 0x0C000000 | ((t >> 2) & 0x3FFFFFF); c = Counter(); sites = {}
for a, w in ws.items():
    if w != j: continue
    for k in range(2, n + 2):
        x = ws.get(a + 4 * k, 0)
        if x >> 26 == 0x2B and ((x >> 16) & 31) == 2 and ((x >> 21) & 31) not in (28, 29):
            off = x & 0xFFFF; c[off] += 1; sites.setdefault(off, []).append(a + 4 * k); break
for off, v in sorted(c.items()):
    print("+%04x %3d  %s" % (off, v, " ".join("%08x" % s for s in sites[off][:6])))
