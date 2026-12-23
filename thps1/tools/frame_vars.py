"""Capture N consecutive gameplay frames and find gp-area words that track vblank deltas."""
import importlib.util, struct, sys, time
spec = importlib.util.spec_from_file_location("emu", r"Z:\Claude\THPS-NET\tools\emu.py")
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ADDR, N = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40
print(emu.h("capture", f"{ADDR}:{N}").decode())
while int(emu.h("captured", "").decode()) < N:
    time.sleep(0.3)
frames = [emu.h("captured", str(i + 1)) for i in range(N)]
emu.h("capture")
gp = 0x800C8E80 if len(sys.argv) < 4 else int(sys.argv[3], 16)
vb = [struct.unpack_from("<I", f, 0x10000)[0] for f in frames]
dv = [b - a for a, b in zip(vb, vb[1:])]
print("vblank deltas:", dv)
base = gp - 0x8000
hits = []
for off in range(0, 0x10000, 4):
    vals = [struct.unpack_from("<i", f, off)[0] for f in frames]
    d = [b - a for a, b in zip(vals, vals[1:])]
    if len(set(dv)) > 1 and d == dv:
        hits.append((off, "== vblank delta (counter)"))
    elif len(set(dv)) > 1 and vals[1:] == dv:
        hits.append((off, "holds vblank delta"))
    elif len(set(vals[1:])) > 1 and all(v == x for v, x in zip(vals[1:], dv)):
        hits.append((off, "holds delta"))
    elif all(x == 1 for x in d):
        hits.append((off, "+1 per frame"))
for off, why in hits[:40]:
    a = base + off
    vals = [struct.unpack_from("<i", f, off)[0] for f in frames[:8]]
    print(f"{a:08x} (gp{a-gp:+#x}) {why}: {vals}")
