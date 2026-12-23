# Start an isolated THPS3 PCSX-Redux instance (visible window).
# The web server is OFF: it would listen on 0.0.0.0 and expose RAM read/write to the network.
# Control happens through files inside emulator\<Inst>\ipc (see emulator\probe.lua).
param([string]$Inst = 'A', [string]$Lua = 'probe.lua', [string]$PatchedExe = '', [int]$Sio1Port = 0, [switch]$PatchedDisc, [string]$Disc = 'cd_patched')
$ErrorActionPreference = 'Stop'
if ($Inst -notmatch '^[AB]$') { throw 'Inst must be A or B.' }
if ($Lua -notmatch '^[a-z0-9_]+\.lua$') { throw 'Bad Lua file name.' }
$root = Split-Path -Parent $PSScriptRoot
$profileDir = Join-Path $root ('emulator\' + $Inst)
$cfg = Get-Content -Raw -LiteralPath (Join-Path $profileDir 'pcsx.json') | ConvertFrom-Json
if ($cfg.emulator.Debug.WebServer -or $cfg.emulator.Debug.GdbServer) { throw 'Refusing to start: WebServer/GdbServer enabled in profile.' }
# SIO1 cable: only the client mode, only to this machine (the bridge listens on 127.0.0.1).
# The emulator's SIO1 server mode is never used: it would accept connections from the network.
$dbg = $cfg.emulator.Debug
$dbg.SIO1Server = $false
if ($Sio1Port) {
    if ($Sio1Port -lt 1024 -or $Sio1Port -gt 65535) { throw 'Bad Sio1Port.' }
    $dbg.SIO1Client = $true; $dbg.SIO1Clienthost = '127.0.0.1'; $dbg.SIO1ClientPort = $Sio1Port; $dbg.SIO1Mode = 0  # 0 = Protobuf (the client refuses Raw); see sio1pb.py
} else { $dbg.SIO1Client = $false }
$cfg | ConvertTo-Json -Depth 30 | Set-Content -Encoding utf8 -LiteralPath (Join-Path $profileDir 'pcsx.json')
$exe = Join-Path (Split-Path -Parent $root) 'emu\pcsx-redux\pcsx-redux.exe'
$marker = '-portable "' + $profileDir + '"'
$owned = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($marker) })
if ($owned.Count) { throw 'THPS instance already running; stop it first.' }
$exeArgs = @()
if ($PatchedExe) {
    # only patched EXEs built by this project (build\*.exe) are loaded over the disc's own
    if ($PatchedExe -notmatch '^[A-Za-z0-9_\-]+\.exe$') { throw 'PatchedExe must be a file name inside build\.' }
    $exePath = Join-Path (Join-Path $root 'build') $PatchedExe
    if (-not (Test-Path -LiteralPath $exePath)) { throw ('Missing ' + $exePath) }
    $exeArgs = @('-exe', ('"' + $exePath + '"'))
}
# -PatchedDisc: boot the injected copy (cd_patched, made by DUKE-NET\tools\inject_exe.py) the way
# a console does: BIOS -> SYSTEM.CNF -> SLUS_014.19, no -exe override.
$iso = Join-Path $root "disc\Tony Hawk's Pro Skater 3.cue"
if ($PatchedDisc) {
    if ($PatchedExe) { throw 'Use either -PatchedExe or -PatchedDisc.' }
    $iso = Join-Path $root "$Disc\Tony Hawk's Pro Skater 3.cue"
    if (-not (Test-Path -LiteralPath $iso)) { throw ('Missing ' + $iso) }
}
$luaPath = (Join-Path $root ('emulator\' + $Lua)).Replace('\', '/')
$emuArgs = @('-portable', ('"' + $profileDir + '"'),
    '-iso', ('"' + $iso + '"'), '-run', '-fastboot') + $exeArgs + @(
    '-exec', ('"THPS3_INST=''' + $Inst + ''';dofile(''' + $luaPath + ''')"'))
$p = Start-Process -FilePath $exe -WorkingDirectory $profileDir -ArgumentList $emuArgs -PassThru `
    -RedirectStandardOutput (Join-Path $profileDir 'stdout.log') `
    -RedirectStandardError (Join-Path $profileDir 'stderr.log')
$p.Id | Set-Content -LiteralPath (Join-Path $profileDir 'process.pid')
Write-Output $p.Id
