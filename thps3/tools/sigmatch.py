"""Map functions from the THPS1/2 EXE to the THPS3 EXE by fuzzy code signature.

Usage: python -I sigmatch.py THPS1_EXE THPS2_EXE ADDR[:name] ... [--len N]

Each instruction is reduced to a "shape" (opcode/funct + registers, with jal/j
targets, lui immediates and gp/absolute offsets masked). Candidates come from
an index of 3-word shape n-grams; each candidate is scored by how many of the
first N words have the same shape. Prints the best matches per address.
"""
import importlib.util
import sys
from collections import Counter, defaultdict

spec = importlib.util.spec_from_file_location("md", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)


def shape(w):
    op = w >> 26
    if op in (2, 3):              # j / jal: keep opcode only
        return op << 26
    if op == 0x0F:                # lui: keep rt
        return w & 0xFFFF0000
    if op == 0:
        return w
    if op in (1, 4, 5, 6, 7):     # branches: keep regs, offset fuzzy
        return w & 0xFFFF0000
    rs = (w >> 21) & 31
    if op in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 0x09, 0x0D, 0x32, 0x3A):
        imm = w & 0xFFFF
        # gp-relative or lui-relative offsets differ between builds
        if rs == 28 or rs == 1 or imm >= 0x400:
            return w & 0xFFFF0000
    return w


def load(path):
    e = md.Exe(path)
    ws = [w for _, w in e.words()]
    return e, ws, [shape(w) for w in ws]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = 32
    if "--len" in sys.argv:
        n = int(sys.argv[sys.argv.index("--len") + 1])
        args.remove(str(n))
    e1, w1, s1 = load(args[0])
    e2, w2, s2 = load(args[1])
    idx = defaultdict(list)
    for i in range(len(s2) - 2):
        key = (s2[i], s2[i + 1], s2[i + 2])
        if key == (0, 0, 0):
            continue
        idx[key].append(i)
    for spec_ in args[2:]:
        addr, _, name = spec_.partition(":")
        a = int(addr, 16)
        i1 = (a - e1.base) // 4
        sig = s1[i1:i1 + n]
        votes = Counter()
        for k in range(len(sig) - 2):
            for j in idx.get((sig[k], sig[k + 1], sig[k + 2]), ())[:200]:
                votes[j - k] += 1
        scored = []
        for start, _ in votes.most_common(8):
            if start < 0:
                continue
            sc = sum(1 for k in range(len(sig)) if start + k < len(s2) and s2[start + k] == sig[k])
            scored.append((sc, start))
        scored.sort(reverse=True)
        out = " ".join(f"{e2.base + 4 * st:08x}({sc}/{len(sig)})" for sc, st in scored[:3])
        print(f"{a:08x} {name:22s} -> {out}")


if __name__ == "__main__":
    main()
