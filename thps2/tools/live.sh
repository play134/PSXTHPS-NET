#!/bin/sh
# Instance A (cd_patched) waiting on LINK 2 PLAYERS for a remote player through the master server.
#   sh tools/live.sh [HOST:PORT]     (default master.wallnet.com.br:51134)
#   sh tools/live.sh stop          (also stops the PS1 bridge below)
#   DEBUG=1 sh tools/live.sh       the debug build (cd_debug: a check every frame; at a bad sum both
#                                  freeze and send their state; python -I tools/desync_cap.py)
# It also opens the real PS1's bridge on COM3, when that port exists (pyserial is a user package:
# python -E, not -I). Log: emulator/live_ps1.log
# Local sockets stay on 127.0.0.1; to the server the bridge only connects out. Logs: emulator/
# live_cable.log, cable_nbA.log (bridge: "console says game thps2", queued, MATCH),
# live_keep.log (waiting / paired / sessions).
cd "$(dirname "$0")/.."
SERVER=${1:-master.wallnet.com.br:51134}
# only the processes this script starts (matched by their own command lines)
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { \$_.CommandLine -match 'tools.(cable|keep_link)\.py|sio1pb\.py --listen 692[12]|netbridge\.py (--tcp-listen 127\.0\.0\.1:690[12]|--serial COM3 --hdlc --server)' } | ForEach-Object { Stop-Process -Id \$_.ProcessId }"
for I in A B; do powershell -NoProfile -ExecutionPolicy Bypass -File tools/stop_emulator.ps1 -Inst $I >/dev/null; done
[ "$1" = stop ] && { echo stopped; exit 0; }
detach() {  # detach LOG ARGS...: python in the background, survives this shell and the session
    log=$1; shift
    powershell -NoProfile -Command "Start-Process -FilePath python -ArgumentList '$*' -WorkingDirectory '$(pwd -W)' -WindowStyle Hidden -RedirectStandardOutput 'emulator/$log' -RedirectStandardError 'emulator/${log%.log}.err'" 
}
DISC=cd_patched; SBD=
MAP=thps2_rel.map
[ -n "$DEBUG" ] && { DISC=cd_debug; SBD=--sbdump; MAP=thps2_dbg.map; rm -f emulator/sbdump_A.txt; }
cp patch/$MAP patch/thps2.map       # the tools read the driver's addresses from thps2.map
detach live_cable.log "-u -I tools/cable.py --server $SERVER --only A $SBD"
sleep 3
powershell -NoProfile -ExecutionPolicy Bypass -File tools/start_emulator.ps1 -Inst A -PatchedDisc -Disc $DISC -Sio1Port 6921 >/dev/null
sleep 25
python -I tools/nav.py -i A START@3 START@3 START@3 START@4 TRIANGLE@3 >/dev/null
detach live_keep.log "-u -I tools/keep_link.py -i A"
# the real PS1 on COM3 (if there is one), same server: it joins the same thps2 queue
if powershell -NoProfile -Command "if ([System.IO.Ports.SerialPort]::GetPortNames() -contains 'COM3') { exit 0 } else { exit 1 }"; then
    powershell -NoProfile -Command "Start-Process -FilePath python -ArgumentList '-u -E Z:\Claude\NETBRIDGE\netbridge.py --serial COM3 --hdlc --server $SERVER --stats 10' -WorkingDirectory 'Z:\Claude\NETBRIDGE' -WindowStyle Hidden -RedirectStandardOutput '$(pwd -W)/emulator/live_ps1.log' -RedirectStandardError '$(pwd -W)/emulator/live_ps1.err'"
fi
sleep 20
tail -n 3 emulator/live_keep.log; grep -E "game|queued|MATCH|server" emulator/cable_nbA.log | tail -n 4
echo "--- PS1 bridge"; tail -n 4 emulator/live_ps1.err 2>/dev/null
