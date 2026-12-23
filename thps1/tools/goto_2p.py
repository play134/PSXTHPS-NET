"""Drive a freshly booted THPS instance to a 2P Trick Attack match (Warehouse) and save state in memory.
Usage: python -I goto_2p.py [-i A|B]   (screenshots go to analysis/shots/goto_*.png)"""
import importlib.util, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
if sys.argv[1:2] == ["-i"]:
    emu.INST = sys.argv[2]
SHOTS = Path(__file__).absolute().parents[1] / "analysis" / "shots"


def wait(s):
    time.sleep(s)


def tap(port, btn, after=0.8):
    emu.tap(port, btn, 120); wait(after)


def shot(tag):
    emu.shot(SHOTS / f"goto_{emu.INST}_{tag}.png")


# Start from the MAIN MENU (CAREER MODE highlighted). Boot/intro timing varies too much
# to automate blindly; get there by hand or with "tap 1 START" and a screenshot check.
if "--from-menu" not in sys.argv:
    sys.exit("navigate to the main menu first, then run with --from-menu")
shot("1_menu")
tap(1, "DOWN", 0.6); tap(1, "CROSS", 2.5)      # 2 PLAYERS
tap(1, "DOWN", 0.6); tap(1, "CROSS", 3.0)      # TRICK ATTACK
tap(1, "CROSS", 0.8); tap(2, "CROSS", 3.0)     # skaters
for _ in range(3):                             # boards / level (defaults)
    tap(1, "CROSS", 0.5); tap(2, "CROSS", 1.5)
wait(20)                                       # level load
shot("2_match")
if "--save" in sys.argv:
    print(emu.cmd("save"))
else:
    print("check the screenshot, then: emu.py save")
