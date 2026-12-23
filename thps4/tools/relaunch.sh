#!/bin/sh
# restart both instances with build/thps4_net.exe on the emulated cable (cable.py must be running)
# THPS4-NET uses ports 79xx (THPS2/3-NET use 69xx) so both setups can run at once.
# and take each to the main menu, cursor on TWO PLAYER.  relaunch.sh disc: boot cd_patched instead
cd "$(dirname "$0")/.."
BOOT="-PatchedExe ${EXE:-thps4_net.exe}"; [ "$1" = disc ] && BOOT="-PatchedDisc"
for I in A B; do powershell -ExecutionPolicy Bypass -File tools/stop_emulator.ps1 -Inst $I >/dev/null; done
powershell -ExecutionPolicy Bypass -File tools/start_emulator.ps1 -Inst A $BOOT -Sio1Port 7921 >/dev/null
powershell -ExecutionPolicy Bypass -File tools/start_emulator.ps1 -Inst B $BOOT -Sio1Port 7922 >/dev/null
sleep 25
for I in A B; do python -I tools/to_main.py $I; done
python -I tools/drv.py
