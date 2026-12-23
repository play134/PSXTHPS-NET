"""Linked, on skater select: both pick, handicaps, then count the levels offered (host steps RIGHT).
Then TRIANGLE back out to the main menu on the host (the link flow ends)."""
import sys,time,struct
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import emu, drv
H=[i for i in 'AB' if drv.state(i)['role']==1][0]; G='AB'.replace(H,'')
def calm():
    for i in 'AB':
        emu.INST=i
        if emu.read(drv.BASE+306,1)[0]<20: return False
    return True
def tap(i,b,after=1.5):
    t0=time.time()
    while time.time()-t0<20 and not calm(): time.sleep(0.3)
    time.sleep(0.3); emu.INST=i; emu.tap(1,b,150); time.sleep(after)
def r(i,a): emu.INST=i; return struct.unpack('<i',emu.read(a,4))[0]
fe=lambda: drv.state(H)['fe']
p2=lambda: r(H,0x800BC1EC)
for _ in range(10):                                  # P1 picks, CONTINUE
    if fe()!=2: break
    tap(H,'CROSS',2.0)
    tap(G,'CROSS',2.0)
for _ in range(6):
    if fe()!=19: break
    tap(H,'CROSS',1.0); tap(G,'CROSS',2.0)
print('fe',fe())
time.sleep(3)
seq=[r(H,0x800d8278)]
for _ in range(13):
    tap(H,'RIGHT',1.5); seq.append(r(H,0x800d8278))
print('levels host',seq,'guest',r(G,0x800d8278))
