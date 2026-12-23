"""Find code that accesses data addresses via lui+offset or gp. Usage: python -I dataxref.py EXE ADDR..."""
import importlib.util, sys
spec = importlib.util.spec_from_file_location("md", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec); spec.loader.exec_module(md)
exe = md.Exe(sys.argv[1]); ws = dict(exe.words())
GP = exe.gp0 or None
def s16(x): return x - 0x10000 if x & 0x8000 else x
targets = [int(t, 16) for t in sys.argv[2:]]
for a, w in ws.items():
    if (w >> 26) == 0x0F:
        rt = (w >> 16) & 31; hi = (w & 0xFFFF) << 16
        for k in range(1, 10):
            x = ws.get(a + 4 * k, 0); op = x >> 26
            if op in (0x09, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B) and ((x >> 21) & 31) == rt:
                v = (hi + s16(x & 0xFFFF)) & 0xFFFFFFFF
                if v in targets:
                    print(f"{v:08x} <- {a+4*k:08x}  {md.dis(a+4*k, x)}")
