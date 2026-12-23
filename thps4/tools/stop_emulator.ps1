param([string]$Inst = 'A')
$ErrorActionPreference = 'Stop'
if ($Inst -notmatch '^[AB]$') { throw 'Inst must be A or B.' }
$thpsRoot = Split-Path -Parent $PSScriptRoot
$thpsProfile = Join-Path $thpsRoot ('emulator\' + $Inst)
$thpsEmuDir = Join-Path (Split-Path -Parent $thpsRoot) 'emu\pcsx-redux'
$thpsMarker = '-portable "' + $thpsProfile + '"'
# The .exe is a launcher; the .main child can outlive it. Match both the exact
# profile argument and the expected binary path before stopping either one.
$thpsOwned = @(Get-CimInstance Win32_Process | Where-Object {
    ($_.ExecutablePath -eq (Join-Path $thpsEmuDir 'pcsx-redux.exe') -or
     $_.ExecutablePath -eq (Join-Path $thpsEmuDir 'pcsx-redux.main')) -and
    $_.CommandLine -and $_.CommandLine.Contains($thpsMarker)
})
foreach ($thpsProcess in ($thpsOwned | Sort-Object Name -Descending)) {
    Stop-Process -Id $thpsProcess.ProcessId -ErrorAction SilentlyContinue
    Write-Output ('Stopped isolated instance process ' + $thpsProcess.ProcessId)
}
