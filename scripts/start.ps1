param([switch]$SkipBuild, [switch]$ExternalDatabase)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv/Scripts/python.exe'
Push-Location $root
try {
    if (-not (Test-Path $python)) { throw 'Create .venv and install requirements.txt first' }
    $existing = Get-NetTCPConnection -LocalPort 8781 -State Listen -ErrorAction SilentlyContinue
    if ($existing) { throw 'Port 8781 is already in use. Check the current WorldSim server before starting another one.' }
    if (-not $ExternalDatabase) { & "$PSScriptRoot/database.ps1" start }
    New-Item -ItemType Directory -Force -Path '.local' | Out-Null
    & $python -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
    if (-not $SkipBuild) {
        npm --prefix client run build
        if ($LASTEXITCODE -ne 0) { throw 'Client build failed' }
    }
    if (-not (Test-Path 'client/dist/index.html')) { throw 'Build the client first' }
    $identity = & $python -c "from server.config import Settings; print('ready' if Settings.load().key else 'empty')"
    if ($LASTEXITCODE -ne 0) { throw 'Invalid configuration' }
    $previous = $env:WORLDSIM_INFERENCE_API_KEY
    try {
        if ($identity -eq 'empty') {
            $secret = Read-Host 'WorldSim inference key' -AsSecureString
            $env:WORLDSIM_INFERENCE_API_KEY = [Net.NetworkCredential]::new('', $secret).Password
            $secret.Dispose()
        }
        $process = Start-Process -FilePath $python -WorkingDirectory $root -ArgumentList @(
            '-m','uvicorn','server.main:create_app','--factory','--host','127.0.0.1','--port','8781',
            '--no-access-log'
        ) -WindowStyle Hidden -PassThru -RedirectStandardError '.local/api.log' -RedirectStandardOutput '.local/output.log'
    } finally { $env:WORLDSIM_INFERENCE_API_KEY = $previous }
    for ($i = 0; $i -lt 35; $i++) {
        Start-Sleep -Milliseconds 300
        if ($process.HasExited) { throw 'API failed to start. Check .local/api.log' }
        try {
            $check = Invoke-RestMethod 'http://127.0.0.1:8781/api/profiles' -TimeoutSec 2
            if ($check[0].id -eq 'owner_chat') {
                Write-Output "WorldSim http://127.0.0.1:8781 (PID $($process.Id))"
                return
            }
        } catch { continue }
    }
    throw 'Timed out. Check .local/api.log'
} finally { Pop-Location }
