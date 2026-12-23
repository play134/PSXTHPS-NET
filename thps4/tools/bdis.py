"""Disassemble a raw front-end module (.bin) from offset START to END (hex), base 0.

Usage: python -I bdis.py FILE START END [--find WORD...]
"""
import importlib.util, struct, sys
spec = importlib.util.spec_from_file_location("md", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec); spec.loader.exec_module(md)
b = open(sys.argv[1], "rb").read()
if "--find" in sys.argv:
    ws = [int(x, 16) for x in sys.argv[sys.argv.index("--find") + 1:]]
    for o in range(0, len(b) - 3, 4):
        w = struct.unpack_from("<I", b, o)[0]
        if w in ws: print("%05x %08x" % (o, w))
    sys.exit()
for o in range(int(sys.argv[2], 16), int(sys.argv[3], 16), 4):
    w = struct.unpack_from("<I", b, o)[0]
    print("%05x  %08x  %s" % (o, w, md.dis(0x80000000 + o, w)))
