"""CD.HED/CD.WAD reader for THPS3 (and THPS2): name hash from 80054b44.

Usage: python -I wad.py [--root PROJECT] NAME... [--out DIR]
Reads analysis/CD.HED and the CD.WAD from the disc image (read-only).
"""
import json, struct, sys
from pathlib import Path
import importlib.util
spec = importlib.util.spec_from_file_location("iso", r"Z:\Claude\V8-NET\tools\inspect_disc.py")
iso = importlib.util.module_from_spec(spec); spec.loader.exec_module(iso)
ROOT = Path(__file__).resolve().parent.parent
if "--root" in sys.argv:
    i = sys.argv.index("--root"); ROOT = Path(sys.argv[i + 1]); del sys.argv[i:i + 2]

def h(name):
    v = 0xFFFFFFFF
    for c in name.encode():
        if 65 <= c < 91: c += 32
        a = (c ^ v) & 0xFF
        for _ in range(8):
            v = ((v << 1) | (v >> 31)) & 0xFFFFFFFF
            if a & 1: v ^= 0xEDB88320
            a >>= 1
    return v

def main():
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        out = Path(args[args.index("--out") + 1]); del args[args.index("--out"):args.index("--out") + 2]
    hed = (ROOT / "analysis/CD.HED").read_bytes()
    ents = {}
    for i in range(0, len(hed) - 11, 12):
        k, off, size = struct.unpack_from("<3I", hed, i)
        ents[k] = (i // 12, off, size)
    disc = iso.Disc(next((ROOT / "disc").glob("*.bin")))
    inv = json.loads((ROOT / "analysis/extracted/inventory.json").read_text())
    wad = next(x for x in inv if x["path"] == "CD.WAD")
    for n in args:
        e = ents.get(h(n))
        if not e:
            print(f"{n:20s} {h(n):08x} not found"); continue
        print(f"{n:20s} {h(n):08x} entry {e[0]:4d} off {e[1]:08x} size {e[2]:#x}")
        if out:
            out.mkdir(parents=True, exist_ok=True)
            assert e[1] % 2048 == 0
            (out / n).write_bytes(disc.read(wad["lba"] + e[1] // 2048, e[2]))
main()
