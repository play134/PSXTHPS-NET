"""List jal callers of given addresses. Usage: python -I callers.py EXE ADDR..."""
import importlib.util, sys
spec = importlib.util.spec_from_file_location("mipsdis", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec); spec.loader.exec_module(md)
exe = md.Exe(sys.argv[1])
ws = dict(exe.words())
for t in sys.argv[2:]:
    t = int(t, 16)
    enc = 0x0C000000 | ((t >> 2) & 0x3FFFFFF)
    jenc = 0x08000000 | ((t >> 2) & 0x3FFFFFF)
    cs = [a for a, w in ws.items() if w in (enc, jenc)]
    print(f"{t:08x}: {len(cs)} -> " + " ".join(f"{c:08x}" for c in cs[:40]))
