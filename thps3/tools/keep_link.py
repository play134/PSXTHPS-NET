"""Keep one instance waiting on LINK 2 PLAYERS (for a remote player through the master server).

Every few seconds: paired or already waiting -> nothing. Otherwise take it back there: end the
attract demo (START), turn the main menu to TWO PLAYER (read from the screen, see to_main.py),
X, X (LINK 2 PLAYERS is the submenu's default). A dropped peer sends the console back to the
main menu, so it is ready again by itself. Logs pairings and sessions to stdout. Stops when the
emulator stops answering.

  python -I keep_link.py [-i A]
"""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu, drv, linkstat, to_main


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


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
        log("%s role=%d sessions=%d last_end=%d desync=%d badcrc=%d fe=%d"
            % (now + (st["badcrc"], s["fe"])))
        last = now
    emu.INST = a.inst
    if s["lm"] or s["waiting"]:
        pass
    elif s["mskind"] == 1:                  # the TWO PLAYER submenu: LINK 2 PLAYERS
        emu.tap(1, "CROSS", 150)
    elif s["fe"] == 0:
        row = to_main.menu_row()
        if row is None:                     # still drawing (a CROSS now could open CAREER)
            pass
        elif row != to_main.TWO_PLAYER:
            emu.tap(1, "DOWN" if row < to_main.TWO_PLAYER else "UP", 150)
        else:
            time.sleep(0.5)
            if to_main.menu_row() == to_main.TWO_PLAYER:
                emu.tap(1, "CROSS", 150)
    elif s["fe"] == 6:                      # unlinked play here is only the attract demo
        emu.tap(1, "START", 150)
    else:                                   # some other screen: back out
        emu.tap(1, "TRIANGLE", 150)
    time.sleep(3)
