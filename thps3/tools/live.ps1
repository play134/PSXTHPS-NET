# Instance A (cd_patched) waiting on LINK 2 PLAYERS for a remote player through the master server,
# and the real PS1's bridge on a serial port (when that port exists) queued on the same server.
#
#   powershell -ExecutionPolicy Bypass -File tools\live.ps1 [-Server HOST:PORT] [-Com COM3]
#   powershell -ExecutionPolicy Bypass -File tools\live.ps1 -Stop
#
# Both bridges only connect out to the server; the local sockets stay on 127.0.0.1. The PS1's
# bridge needs python -E (pyserial is a user package). Logs in emulator\: live_cable.log,
# cable_nbA.log (emulator's bridge: "console says game thps3", queued, MATCH), live_keep.log
# (waiting / paired / sessions), live_ps1.log/.err (PS1's bridge). Stops only what it started
# (emulator\live.pids, plus the children of those processes) and instances A/B.
param([string]$Server = 'master.wallnet.com.br:51134', [string]$Com = 'COM3', [switch]$Stop)

$root = Split-Path $PSScriptRoot -Parent
$emu = Join-Path $root 'emulator'
$pidfile = Join-Path $emu 'live.pids'
$nb = 'Z:\Claude\NETBRIDGE\netbridge.py'

if (Test-Path $pidfile) {
    $ids = @(Get-Content $pidfile | ForEach-Object { [int]$_ })
    $kids = @(Get-CimInstance Win32_Process | Where-Object { $ids -contains $_.ParentProcessId } |
              ForEach-Object { $_.ProcessId })
    foreach ($i in $ids + $kids) { try { Stop-Process -Id $i -ErrorAction Stop } catch {} }
    Remove-Item $pidfile
}
foreach ($I in 'A', 'B') { & "$PSScriptRoot\stop_emulator.ps1" -Inst $I | Out-Null }
if ($Stop) { 'stopped'; return }

function Start-Detached([string]$log, [string]$argline, [string]$wd) {
    $err = $log -replace '\.log$', '.err'
    $p = Start-Process -FilePath python -ArgumentList $argline -WorkingDirectory $wd -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $emu $log) -RedirectStandardError (Join-Path $emu $err) -PassThru
    Add-Content $pidfile $p.Id
}

Start-Detached 'live_cable.log' "-u -I tools/cable.py --server $Server --only A" $root
Start-Sleep 3
& "$PSScriptRoot\start_emulator.ps1" -Inst A -PatchedDisc -Sio1Port 6921 | Out-Null
Start-Sleep 25
python -I "$PSScriptRoot\to_main.py" A
Start-Detached 'live_keep.log' "-u -I tools/keep_link.py -i A" $root

if ([System.IO.Ports.SerialPort]::GetPortNames() -contains $Com) {
    Start-Detached 'live_ps1.log' "-u -E $nb --serial $Com --hdlc --server $Server --stats 10" 'Z:\Claude\NETBRIDGE'
    "PS1 bridge on $Com started"
} else {
    "no $Com here: start the PS1's bridge where the PS1 is (see STATUS.md)"
}
Start-Sleep 20
Get-Content (Join-Path $emu 'live_keep.log') -Tail 3
Select-String -Path (Join-Path $emu 'cable_nbA.log') -Pattern 'game|queued|MATCH|server' | Select-Object -Last 4 | ForEach-Object { $_.Line }
