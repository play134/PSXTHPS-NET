"""List jal call sites of each target. Usage: python -I jalsites.py EXE ADDR..."""
import importlib.util, sys
spec = importlib.util.spec_from_file_location("md", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec); spec.loader.exec_module(md)
exe = md.Exe(sys.argv[1])
ws = list(exe.words())
for t in sys.argv[2:]:
    a = int(t, 16)
    w = 0x0C000000 | ((a >> 2) & 0x3FFFFFF)
    sites = [hex(pc) for pc, x in ws if x == w]
    print(t, len(sites), ' '.join(sites))
