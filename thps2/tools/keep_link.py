"""Keep one instance waiting on LINK 2 PLAYERS (for a remote player through the master server).

Every few seconds: paired or already waiting -> nothing. Otherwise take it back there: end the
attract demo, turn the main menu to 2 PLAYER, X, X (LINK 2 PLAYERS is the submenu's default).
A dropped peer sends the console back to the main menu, so it is ready again by itself.
Logs pairings and sessions to stdout. Stops when the emulator stops answering.

  python -I keep_link.py [-i A]
"""
import argparse, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu, drv, linkstat

MENU_CUR = (0x801C35E8, 0x801C35F8)     # main menu (circular) cursor, two copies; 0 = 2 PLAYER


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def r32(addr):
    return struct.unpack("<i", emu.read(addr, 4))[0]


ap = argparse.ArgumentParser()
ap.add_argument("-i", dest="inst", default="A")
a = ap.parse_args()
emu.INST = a.inst
last, fails = None, 0
while True:
    try:
        s = drv.state(a.inst)
        st = linkstat.stats(a.inst)
        fails = 0
    except Exception as e:                  # the emulator is gone (or busy for a long time)
        fails += 1
        if fails >= 10:
            log("emulator not answering: %s" % e)
            break
        time.sleep(3)
        continue
    now = ("paired" if s["lm"] else "waiting" if s["waiting"] else "menu",
           s["role"], st["sess"], st["end"], st["desync"])
    if now != last:
        log("%s role=%d sessions=%d last_end=%d desync=%d fe=%d" % (now + (s["fe"],)))
        last = now
    emu.INST = a.inst
    if s["lm"] or s["waiting"]:
        pass
    elif s["mskind"] == 1:                  # the 2 PLAYER submenu: LINK 2 PLAYERS
        emu.tap(1, "CROSS", 150)
    elif s["fe"] == 0:
        c = [r32(x) for x in MENU_CUR]
        if c[0] != c[1] or not 0 <= c[0] <= 6:
            log("main menu cursor not found (%r): not touching the pad" % c)
        elif c[0]:
            emu.tap(1, "RIGHT", 150)
        else:
            emu.tap(1, "CROSS", 150)
    elif s["fe"] == 6:                      # unlinked play here is only the attract demo
        emu.tap(1, "CROSS", 150)
    else:                                   # some other screen: back out
        emu.tap(1, "TRIANGLE", 150)
    time.sleep(3)
