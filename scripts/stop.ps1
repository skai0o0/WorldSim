param([switch]$WithDatabase)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root '.venv\Scripts\python.exe'
$listener = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 8781 -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    $worker = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($worker.ParentProcessId)"
    if (($worker.ExecutablePath -ne $exe -and $parent.ExecutablePath -ne $exe) -or
        $worker.CommandLine -notmatch ' -m uvicorn server\.main:create_app --factory --host 127\.0\.0\.1 --port 8781 ') {
        throw 'Port 8781 is owned by a different application'
    }
    Stop-Process -Id $worker.ProcessId
    Wait-Process -Id $worker.ProcessId -Timeout 10 -ErrorAction SilentlyContinue
    Write-Output 'WorldSim API stopped'
}
if ($WithDatabase) { & "$PSScriptRoot/database.ps1" stop }
