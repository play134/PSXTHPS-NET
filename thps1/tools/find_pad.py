"""Diff RAM snapshots while holding buttons to locate pad buffers."""
import importlib.util, time, sys
spec = importlib.util.spec_from_file_location("emu", r"Z:\Claude\THPS-NET\tools\emu.py")
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)

def snap(port=None, btn=None):
    if btn: emu.pad(port, btn, 1)
    time.sleep(0.4)
    r = emu.ram()
    if btn: emu.pad(port, btn, 0)
    time.sleep(0.3)
    return r

base1 = snap()
l2 = snap(1, "L2")
base2 = snap()
r2 = snap(1, "R2")
base3 = snap()
p2 = snap(2, "L2")
cands = []
for i in range(0, 0x200000):
    if base1[i] == base2[i] == base3[i] and l2[i] != base1[i] and r2[i] != base1[i] and l2[i] != r2[i]:
        cands.append(i)
print("port1 candidates:", len(cands))
for i in cands[:60]:
    print(f"  {0x80000000+i:08x}: idle={base1[i]:02x} L2={l2[i]:02x} R2={r2[i]:02x} P2L2={p2[i]:02x}")
c2 = [i for i in range(0, 0x200000) if base1[i] == base2[i] == base3[i] and p2[i] != base1[i] and l2[i] == base1[i]]
print("port2-only candidates:", len(c2))
for i in c2[:40]:
    print(f"  {0x80000000+i:08x}: idle={base1[i]:02x} P2L2={p2[i]:02x}")
