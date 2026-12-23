"""Translate THPS2 data/code addresses to THPS3 through the code that uses them.

Usage: python -I datamap.py THPS2_EXE THPS3_EXE ADDR[:name]...
For a data address: every THPS2 access (gp-relative or lui+imm) is located; a
window of instruction shapes around it is searched in THPS3; the address the
matching THPS3 instruction uses is reported, with votes.
For a call/jump site (a word that is jal/j): the same window search gives the
THPS3 site.
"""
import importlib.util, sys
from collections import Counter, defaultdict
spec = importlib.util.spec_from_file_location("sm", r"Z:\Claude\THPS3-NET\tools\sigmatch.py")
sm = importlib.util.module_from_spec(spec); spec.loader.exec_module(sm)
GP = {0: 0x800D27EC, 1: 0x800D2CD0}
W = 6

def s16(x): return x - 0x10000 if x & 0x8000 else x

def accesses(ws, base, gp):
    """pc index -> effective address, for gp- and lui-relative memory/addiu."""
    lui = {}; out = {}
    for i, w in enumerate(ws):
        op = w >> 26; rt = (w >> 16) & 31; rs = (w >> 21) & 31; rd = (w >> 11) & 31; imm = w & 0xFFFF
        if op == 0x0F:
            lui[rt] = (imm << 16, i); continue
        if op in (0x09, 0x0D, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x28, 0x29, 0x2A, 0x2B, 0x2E, 0x32, 0x3A):
            a = None
            if rs == 28: a = gp + s16(imm)
            elif rs in lui and i - lui[rs][1] < 12:
                a = (lui[rs][0] + (imm if op == 0x0D else s16(imm))) & 0xFFFFFFFF
            if a is not None: out[i] = a & 0xFFFFFFFF
        if op == 0: lui.pop(rd, None)
        elif op in (2, 3): lui.clear()
        elif op in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26): lui.pop(rt, None)
        if op == 0 and (w & 0x3F) in (8, 9): lui.clear()
    return out

def main():
    args = sys.argv[1:]
    e2, w2, s2 = sm.load(args[0]); e3, w3, s3 = sm.load(args[1])
    b2, b3 = e2.base if hasattr(e2, 'base') else 0x80010000, e3.base if hasattr(e3, 'base') else 0x80010000
    acc2 = accesses(w2, b2, GP[0]); acc3 = accesses(w3, b3, GP[1])
    idx = defaultdict(list)
    for i in range(len(s3) - 2 * W):
        idx[tuple(s3[i:i + 2 * W + 1])].append(i + W)
    byaddr = defaultdict(list)
    for i, a in acc2.items(): byaddr[a].append(i)
    for spec_ in args[2:]:
        addr, _, name = spec_.partition(":")
        a = int(addr, 16)
        votes = Counter(); n = 0
        sites = byaddr.get(a, [])
        word = w2[(a - b2) // 4] if b2 <= a < b2 + 4 * len(w2) else None
        if not sites and word is not None and (word >> 26) in (2, 3):
            sites = [(a - b2) // 4]; code = True
        else: code = False
        for i in sites:
            key = tuple(s2[i - W:i + W + 1])
            c = idx.get(key, [])
            if len(c) != 1: continue
            n += 1
            j = c[0]
            if code: votes[b3 + 4 * j] += 1
            elif j in acc3: votes[acc3[j]] += 1
        top = ' '.join('%08x(%d)' % (k, v) for k, v in votes.most_common(3))
        print('%08x %-14s sites=%-3d uniq=%-3d -> %s' % (a, name, len(sites), n, top or '?'))
main()
