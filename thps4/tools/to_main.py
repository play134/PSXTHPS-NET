"""Take an instance from the boot videos to the main menu, cursor on TWO PLAYER.

The THPS 4 main menu is a vertical list (CAREER MODE, SINGLE SESSION, FREE SKATE, TWO PLAYER,
CREATE SKATER, PARK EDITOR, OPTIONS) that wraps around. Its cursor lives in a heap object, so the
selected row is read from the screen: its text turns yellow (rows 14 px apart from y = 48.5).
  python -I to_main.py A|B
"""
import struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu

TWO_PLAYER = 3


def fe():
    return struct.unpack("<i", emu.read(0x800D9F78, 4))[0]


def menu_row():
    """Selected main-menu row: THPS 4 draws it in yellow text (rows 14 px apart from y = 48.5)."""
    blob = emu.cmd("shot", binary=True)
    head, data = blob.split(b"\n", 1)
    w, h, bpp = map(int, head.split())
    if bpp not in (0, 16) or w < 500:
        return None
    ys = []
    for y in range(40, 150):
        n = 0
        for x in range(60, 450, 2):
            v = struct.unpack_from("<H", data, (y * w + x) * 2)[0]
            r, g, b = (v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3
            if r >= 180 and g >= 180 and b < 100:
                n += 1
        if n >= 10:
            ys.append(y)
    if not ys:
        return None
    return round((sum(ys) / len(ys) - 48.5) / 14)


def to_two_player():
    for _ in range(12):
        row = menu_row()
        if row == TWO_PLAYER:
            return True
        emu.tap(1, "DOWN" if row is None or row < TWO_PLAYER else "UP", 150)
        time.sleep(1.2)
    return False


if __name__ == "__main__":
    emu.INST = sys.argv[1]
    t0 = time.time()
    while time.time() - t0 < 120:          # the videos, the title, the attract demo (fe 6):
        if fe() == 0 and menu_row() is not None:   # START ends each of them
            break
        f = fe()
        emu.tap(1, "TRIANGLE" if f not in (0, 6, -1) and time.time() - t0 > 20 else "START", 150)
        time.sleep(4)                      # (TRIANGLE: START went on into a submenu: back out)
    ok = to_two_player()
    print(sys.argv[1], "fe", fe(), "row", menu_row(), "ok" if ok else "NOT ON TWO PLAYER")
