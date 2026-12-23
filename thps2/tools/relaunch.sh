#!/bin/sh
# restart both instances with build/thps2_net.exe on the emulated cable (cable.py must be running)
# and take each to the main menu, cursor on 2 PLAYER.  relaunch.sh disc: boot cd_patched instead
cd "$(dirname "$0")/.."
BOOT="-PatchedExe ${EXE:-thps2_net.exe}"; [ "$1" = disc ] && BOOT="-PatchedDisc"
for I in A B; do powershell -ExecutionPolicy Bypass -File tools/stop_emulator.ps1 -Inst $I >/dev/null; done
powershell -ExecutionPolicy Bypass -File tools/start_emulator.ps1 -Inst A $BOOT -Sio1Port 6921 >/dev/null
powershell -ExecutionPolicy Bypass -File tools/start_emulator.ps1 -Inst B $BOOT -Sio1Port 6922 >/dev/null
sleep 25
for I in A B; do python -I tools/nav.py -i $I START@3 START@3 START@3 START@4 TRIANGLE@3 RIGHT@1.2 RIGHT@1.2 RIGHT@1.2 >/dev/null; done
python -I tools/drv.py
