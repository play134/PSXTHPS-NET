"""Data xrefs (lui+offset and gp-relative) and code xrefs, grouped by function.

Usage: python -I xref.py EXE ADDR... [--gp GP]
For each address prints every access and the start of the enclosing function
(found by scanning back to an 'addiu sp,sp,-N' after a 'jr ra' or to the
previous jr ra + delay slot).
"""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("md", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)

GP = 0x800D51B4
MEM = (0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x28, 0x29, 0x2A, 0x2B, 0x2E, 0x09, 0x32, 0x3A)


def s16(x):
    return x - 0x10000 if x & 0x8000 else x


def func_start(ws, a, base):
    b = a
    while b > base:
        b -= 4
        if ws.get(b) == 0x03E00008:   # jr ra -> function starts after delay slot
            return b + 8
    return base


def accesses(exe, ws, targets, gp):
    for a, w in ws.items():
        op = w >> 26
        if op in MEM and ((w >> 21) & 31) == 28:
            v = (gp + s16(w & 0xFFFF)) & 0xFFFFFFFF
            if v in targets:
                yield v, a, w
        if op == 0x0F:
            rt = (w >> 16) & 31
            hi = (w & 0xFFFF) << 16
            for k in range(1, 12):
                b = a + 4 * k
                x = ws.get(b, 0)
                xo = x >> 26
                if xo in MEM and ((x >> 21) & 31) == rt:
                    v = (hi + s16(x & 0xFFFF)) & 0xFFFFFFFF
                    if v in targets:
                        yield v, b, x
                if xo == 0x0D and ((x >> 21) & 31) == rt:
                    v = hi | (x & 0xFFFF)
                    if v in targets:
                        yield v, b, x
                # rt overwritten -> stop
                if xo in (0x09, 0x0F, 0x23, 0x0D) and ((x >> 16) & 31) == rt and xo != 0x2B:
                    if not (xo in (0x09, 0x0D) and ((x >> 21) & 31) == rt):
                        break
        if op in (2, 3):
            t = ((a + 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
            if t in targets:
                yield t, a, w


def main():
    args = sys.argv[1:]
    gp = GP
    if "--gp" in args:
        i = args.index("--gp")
        gp = int(args[i + 1], 16)
        del args[i:i + 2]
    exe = md.Exe(args[0])
    ws = dict(exe.words())
    targets = {int(t, 16) for t in args[1:]}
    rows = sorted(accesses(exe, ws, targets, gp))
    for v, a, w in rows:
        f = func_start(ws, a, exe.base)
        print(f"{v:08x}  {a:08x}  fn {f:08x}  {md.dis(a, w)}")


if __name__ == "__main__":
    main()
