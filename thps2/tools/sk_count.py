"""On the skater select screen (instance given): step RIGHT until the skater cursor wraps;
prints the skater indexes offered."""
import sys,time,struct
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import emu
emu.INST = sys.argv[1] if len(sys.argv) > 1 else 'B'
cur = lambda: struct.unpack('<i', emu.read(0x800C295C, 4))[0]
seen = [cur()]
for _ in range(40):
    emu.tap(1, 'RIGHT', 150); time.sleep(0.8)
    v = cur()
    if v == seen[0]:
        break
    seen.append(v)
print(sorted(seen))
