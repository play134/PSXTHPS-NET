"""LINK 2 PLAYERS pairing test on two linked instances at the MAIN MENU (see to_menu.py).

Rounds, each checked by the link-menu traffic (both consoles keep exchanging 'T' messages while
the menus are linked, none while they are local):
  1. host picks LINK alone, cancels with TRIANGLE        -> local
  2. host first, then guest                              -> linked
  3. host backs out of the 2 PLAYERS menu (both follow)  -> local, both at the main menu
  4. guest first, then host                              -> linked
  5. back out again                                      -> local
Leaves both at the main menu.

  python -I pair_test.py
"""
import importlib.util, struct, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
STATS = next(int(l.split()[0], 16) for l in open(ROOT / "patch" / "thps.map")
             if l.split()[1:] == ["th_stats"])
SHOTS = ROOT / "analysis" / "shots"


def stats(i):
    emu.INST = i
    return struct.unpack("<16I", emu.read(STATS, 64))


def tap(i, b, after=1.5):
    emu.INST = i; emu.tap(1, b, 300); time.sleep(after)


def linked():
    m0 = {i: stats(i)[14] for i in "AB"}
    time.sleep(4)
    d = {i: stats(i)[14] - m0[i] for i in "AB"}
    return all(v > 20 for v in d.values()), d


def shot(tag):
    for i in "AB":
        emu.INST = i; emu.shot(SHOTS / f"pair_{tag}_{i}.png")


def wake(i):
    """the main menu goes to the title/demo after 1600 idle ticks (countdown 800d1cb0)"""
    emu.INST = i; emu.cmd("w32 800d1cb0 00100000")


def pick_link(i, after=4):
    tap(i, "DOWN"); tap(i, "DOWN"); tap(i, "CROSS", after)


def back_out():
    for _ in range(4):                          # 2 PLAYERS menu -> main menu (lockstep: slow)
        tap(H, "TRIANGLE", 6)
        ok, d = linked()
        if not ok:
            return d
    raise SystemExit(f"still linked after 4 TRIANGLE: {d}")


roles = {i: stats(i)[15] for i in "AB"}
H = [i for i in "AB" if roles[i] == 1][0]
G = [i for i in "AB" if roles[i] == 2][0]
fails = 0


def expect(name, want):
    global fails
    ok, d = linked()
    res = "ok" if ok == want else "FAIL"
    fails += res == "FAIL"
    print(f"{name}: linked={ok} {d} -> {res}", flush=True)
    shot(name)


print(f"host={H} guest={G}")
wake(G); wake(H); pick_link(H); tap(H, "TRIANGLE", 4)
expect("1_cancel", False)
wake(G); pick_link(H); pick_link(G, 8)
expect("2_hostfirst", True)
print("back:", back_out()); expect("3_back", False)
wake(H); pick_link(G); pick_link(H, 8)
expect("4_guestfirst", True)
print("back:", back_out()); expect("5_back", False)
print("FAILURES:", fails)
