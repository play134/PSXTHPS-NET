"""Create an isolated PCSX-Redux profile for THPS3 runtime investigation.

  prepare_emulator.py          create profile A from the shared emu/instA template
  prepare_emulator.py B        clone profile A into B (only per-profile paths change)

WebServer and GdbServer stay OFF: they listen on 0.0.0.0. Control is file IPC (probe.lua).
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
inst = sys.argv[1] if len(sys.argv) > 1 else "A"
if inst not in ("A", "B"):
    raise SystemExit("instance must be A or B")
profile = ROOT / "emulator" / inst
profile.mkdir(parents=True, exist_ok=True)
target = profile / "pcsx.json"
if target.exists():
    raise SystemExit("Profile already exists; refusing to replace its settings")
# template: THPS2-NET profile A (Debug on, both pads connected; the emu/instA template has neither)
src = ROOT / "emulator/A/pcsx.json" if inst != "A" else ROOT.parent / "THPS2-NET/emulator/A/pcsx.json"
config = json.loads(src.read_text(encoding="utf-8-sig"))
emu = config["emulator"]
emu["AutoUpdate"] = False
emu["Bios"] = str(ROOT.parent / "emu/pcsx-redux/openbios.elf")
emu["PsxExe"] = ""
emu["IsoPath"] = "Z:/Claude/THPS3-NET/disc/Tony Hawk's Pro Skater 3.cue"
emu["SaveStateDir"] = str(profile / "states")
emu["ScreenshotDir"] = str(profile / "screenshots")
emu["Debug"].update(WebServer=False, GdbServer=False,
                    SIO1Server=False, SIO1Client=False, Trace=False, KernelLog=False)
for key in list(emu):
    if key.startswith("Mcd") and isinstance(emu[key], str):
        emu[key] = str(profile / (key.lower() + ".mcd"))
config["SPU"]["Mute"] = True
config["gui"]["Fullscreen"] = False
target.write_text(json.dumps(config, indent=2))
(profile / "ipc").mkdir(exist_ok=True)
print(profile)
