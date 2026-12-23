"""datamap for front-end modules: THPS2 module .bin vs THPS3 module .bin (raw code, EXE addresses).

Usage: python -I modmap.py MOD2.bin MOD3.bin ADDR[:name]...
"""
import importlib.util, struct, sys
from collections import Counter, defaultdict
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("sm", here / "sigmatch.py"); sm = importlib.util.module_from_spec(spec); spec.loader.exec_module(sm)
spec = importlib.util.spec_from_file_location("dm", here / "datamap.py")
src = (here / "datamap.py").read_text().replace("\nmain()\n", "\n")
dm = {}; exec(compile(src, "datamap", "exec"), dm)
W = 6
def load(p):
    b = Path(p).read_bytes(); ws = [struct.unpack_from("<I", b, i)[0] for i in range(0, len(b) - 3, 4)]
    return ws, [sm.shape(w) for w in ws]
w2, s2 = load(sys.argv[1]); w3, s3 = load(sys.argv[2])
acc2 = dm["accesses"](w2, 0, 0x800D2CD0); acc3 = dm["accesses"](w3, 0, 0x800D51B4)
idx = defaultdict(list)
for i in range(W, len(s3) - W):
    idx[tuple(s3[i - W:i + W + 1])].append(i)
by = defaultdict(list)
for i, a in acc2.items(): by[a].append(i)
for spec_ in sys.argv[3:]:
    addr, _, name = spec_.partition(":"); a = int(addr, 16)
    votes = Counter(); n = 0
    for i in by.get(a, []):
        c = idx.get(tuple(s2[i - W:i + W + 1]), [])
        if len(c) == 1 and c[0] in acc3: votes[acc3[c[0]]] += 1; n += 1
    print("%08x %-10s sites=%-3d uniq=%-3d -> %s" % (a, name, len(by.get(a, [])), n, " ".join("%08x(%d)" % kv for kv in votes.most_common(3)) or "?"))
