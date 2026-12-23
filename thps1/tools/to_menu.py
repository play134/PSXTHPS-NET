"""Bring both linked instances (native driver) from boot to the MAIN MENU.

Outside the LINK 2 PLAYERS flow each console reads its own pad, so START is tapped on both.
The menus are 640x480, the videos 320x240.

  python -I to_menu.py
"""
import importlib.util, struct, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
MAP = ROOT / "patch" / "thps.map"
STATS = next(int(l.split()[0], 16) for l in open(MAP) if l.split()[1:] == ["th_stats"])
SHOT = ROOT / "analysis" / "shots" / "to_menu.png"

t0 = time.time()
while True:                                     # boot + link up
    try:
        roles = {}
        for i in "AB":
            emu.INST = i
            roles[i] = struct.unpack("<16I", emu.read(STATS, 64))[15]
        if sorted(roles.values()) == [1, 2]:
            break
    except (TimeoutError, RuntimeError, FileNotFoundError):
        pass
    if time.time() - t0 > 120:
        raise SystemExit(f"link not up: {roles}")
    time.sleep(1)
H = [i for i in "AB" if roles[i] == 1][0]
for i in "AB":
    emu.INST = i
    for _ in range(20):                         # videos -> title (640x480)
        if "640" in str(emu.shot(SHOT)):
            break
        emu.tap(1, "START", 150); time.sleep(3)
time.sleep(1)
for i in "AB":
    emu.INST = i
    emu.tap(1, "START", 150)                    # title -> main menu
time.sleep(3)
print(f"host={H}; main menu (check {SHOT})")
