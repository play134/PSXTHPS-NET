"""Press a sequence of buttons on an instance, then take a screenshot.

Usage: python -I nav.py [-i A|B] [--shot FILE] STEP...
STEP = BUTTON[:port][*count][@wait_s]   e.g. START@3 RIGHT*3@1 CROSS:2@2
"""
import importlib.util
import sys
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(emu)

args = sys.argv[1:]
if args[:1] == ["-i"]:
    emu.INST = args[1]
    args = args[2:]
shot = None
if "--shot" in args:
    i = args.index("--shot")
    shot = args[i + 1]
    del args[i:i + 2]
for step in args:
    wait = 1.0
    if "@" in step:
        step, w = step.split("@")
        wait = float(w)
    count = 1
    if "*" in step:
        step, c = step.split("*")
        count = int(c)
    port = "1"
    if ":" in step:
        step, port = step.split(":")
    for _ in range(count):
        if step != "WAIT":
            emu.tap(port, step, 150)
        time.sleep(wait)
if shot:
    print(emu.shot(shot))
print(emu.cmd("g"))
