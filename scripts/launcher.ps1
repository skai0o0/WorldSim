param(
    [string]$Command = 'menu',
    [switch]$NoBrowser,
    [switch]$SkipBuild,
    [switch]$ExternalDatabase
)

$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$LocalDir = Join-Path $Root '.local'
$DepsStamp = Join-Path $LocalDir 'deps.stamp'
$AppUrl = 'http://127.0.0.1:8781/'
$DevUrl = 'http://127.0.0.1:5187/'
$ApiPort = 8781

function Get-LatestWriteTime {
    param(
        [string[]]$Paths,
        [string[]]$Include = @('*')
    )
    $latest = $null
    foreach ($p in $Paths) {
        if (-not (Test-Path $p)) { continue }
        $item = Get-Item $p -ErrorAction SilentlyContinue
        if ($null -eq $item) { continue }
        if (-not $item.PSIsContainer) {
            if ($null -eq $latest -or $item.LastWriteTime -gt $latest) {
                $latest = $item.LastWriteTime
            }
            continue
        }
        $files = Get-ChildItem -Path $p -Recurse -File -Include $Include -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -notmatch '\\(__pycache__|node_modules|dist|\.git|\.local)\\' }
        foreach ($f in $files) {
            if ($null -eq $latest -or $f.LastWriteTime -gt $latest) {
                $latest = $f.LastWriteTime
            }
        }
    }
    return $latest
}

function Get-DepsSignature {
    $parts = @()
    foreach ($rel in @('requirements.txt', 'client\package-lock.json')) {
        $full = Join-Path $Root $rel
        if (Test-Path $full) {
            $hash = (Get-FileHash -Path $full -Algorithm SHA256).Hash
            $parts += "$rel=$hash"
        }
    }
    return ($parts -join ';')
}

function Save-DepsStamp {
    New-Item -ItemType Directory -Force -Path $LocalDir | Out-Null
    [System.IO.File]::WriteAllText($DepsStamp, (Get-DepsSignature), [System.Text.Encoding]::UTF8)
}

function Test-PostgresRunning {
    $dbScript = Join-Path $PSScriptRoot 'database.ps1'
    if (-not (Test-Path $dbScript)) { return $false }
    try {
        & $dbScript status *> $null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

function Get-ApiListenerInfo {
    $listener = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $ApiPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $listener) {
        return [PSCustomObject]@{ Running = $false; Pid = $null; StartedAt = $null; CommandLine = '' }
    }
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)" -ErrorAction SilentlyContinue
    if (-not $proc) {
        return [PSCustomObject]@{ Running = $true; Pid = $listener.OwningProcess; StartedAt = $null; CommandLine = '' }
    }
    return [PSCustomObject]@{
        Running     = $true
        Pid         = $proc.ProcessId
        StartedAt   = $proc.CreationDate
        CommandLine = [string]$proc.CommandLine
    }
}

function Get-ConfigSummary {
    if (-not (Test-Path $Python)) { return $null }
    $code = @'
import json
import os
from pathlib import Path
from server.config import Settings
from server.routing import RoutePolicy

owner = Settings.load()
policy = RoutePolicy.from_env(owner.id)
summary = {
    "dotenv_exists": Path(".env").exists(),
    "base": owner.base,
    "model": owner.model,
    "has_key": bool(owner.key),
    "hosted_enabled": os.getenv("WORLDSIM_ENABLE_HOSTED") == "1",
    "writer_profile": policy.writer_profile,
    "logic_profile": policy.logic_profile,
    "adult_decision_profile": policy.adult_decision_profile,
    "decision_strategy": policy.decision_strategy,
    "decision_profiles": list(policy.decision_profiles),
    "decision_models": [m.strip() for m in os.getenv("WORLDSIM_DECISION_MODELS", "").split(",") if m.strip()],
}
print(json.dumps(summary, ensure_ascii=False))
'@
    try {
        $raw = $code | & $Python - 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $raw) { return $null }
        return ($raw | ConvertFrom-Json)
    } catch {
        return $null
    }
}

function Get-LiveRoutingStatus {
    param([bool]$ApiRunning)
    if (-not $ApiRunning) {
        return [PSCustomObject]@{ Reachable = $false; RoutingSupported = $false; Routing = $null }
    }
    try {
        $sess = New-Object Microsoft.PowerShell.Commands.WebRequestSession
        [void](Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8781/api/profiles' -WebSession $sess -TimeoutSec 2 -ErrorAction Stop)
        $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8781/api/routing' -WebSession $sess -TimeoutSec 2 -ErrorAction Stop
        if ($r.StatusCode -eq 200) {
            return [PSCustomObject]@{
                Reachable        = $true
                RoutingSupported = $true
                Routing          = ($r.Content | ConvertFrom-Json)
            }
        }
    } catch {
        $statusCode = $null
        if ($_.Exception.Response -and $_.Exception.Response.StatusCode) {
            $statusCode = [int]$_.Exception.Response.StatusCode
        }
        if ($statusCode -eq 404) {
            return [PSCustomObject]@{ Reachable = $true; RoutingSupported = $false; Routing = $null }
        }
    }
    return [PSCustomObject]@{ Reachable = $true; RoutingSupported = $false; Routing = $null }
}

function Get-WorkspaceState {
    $hasVenv = Test-Path $Python
    $hasNodeModules = Test-Path (Join-Path $Root 'client\node_modules')
    $dbRunning = if ($ExternalDatabase) { $true } else { Test-PostgresRunning }
    $api = Get-ApiListenerInfo

    $backendLatest = Get-LatestWriteTime -Paths @(
        (Join-Path $Root 'server'),
        (Join-Path $Root 'migrations')
    ) -Include @('*.py')
    $backendStale = $false
    if ($api.Running -and $api.StartedAt -and $backendLatest -and $backendLatest -gt $api.StartedAt) {
        $backendStale = $true
    }

    $live = Get-LiveRoutingStatus -ApiRunning $api.Running
    if ($api.Running -and -not $live.RoutingSupported) {
        $backendStale = $true
    }

    $distIndex = Join-Path $Root 'client\dist\index.html'
    $clientLatest = Get-LatestWriteTime -Paths @(
        (Join-Path $Root 'client\src'),
        (Join-Path $Root 'client\index.html'),
        (Join-Path $Root 'client\package.json'),
        (Join-Path $Root 'client\vite.config.ts')
    )
    $clientStale = $false
    if (-not (Test-Path $distIndex)) {
        $clientStale = $true
    } elseif ($clientLatest -and $clientLatest -gt (Get-Item $distIndex).LastWriteTime) {
        $clientStale = $true
    }

    $depsStale = $false
    if (-not (Test-Path $DepsStamp)) {
        if (-not $hasVenv -or -not $hasNodeModules) { $depsStale = $true }
    } else {
        $savedSig = [System.IO.File]::ReadAllText($DepsStamp, [System.Text.Encoding]::UTF8).Trim()
        if ($savedSig -ne (Get-DepsSignature)) { $depsStale = $true }
    }

    $config = Get-ConfigSummary

    return [PSCustomObject]@{
        HasVenv        = $hasVenv
        HasNodeModules = $hasNodeModules
        DbRunning      = $dbRunning
        Api            = $api
        Live           = $live
        BackendStale   = $backendStale
        ClientStale    = $clientStale
        DepsStale      = $depsStale
        BackendLatest  = $backendLatest
        ClientLatest   = $clientLatest
        Config         = $config
    }
}

function Show-StatusBanner {
    param([PSCustomObject]$State)
    Write-Host ''
    Write-Host '================================================================' -ForegroundColor DarkCyan
    Write-Host '  WorldSim Launcher — Bảng điều khiển & tự động cập nhật' -ForegroundColor Cyan
    Write-Host '================================================================' -ForegroundColor DarkCyan

    $dbText = if ($ExternalDatabase) { 'Dùng PostgreSQL ngoài' } elseif ($State.DbRunning) { 'Đang chạy (127.0.0.1:55487)' } else { 'Đã dừng' }
    $dbColor = if ($State.DbRunning) { 'Green' } else { 'Yellow' }
    Write-Host '  PostgreSQL : ' -NoNewline
    Write-Host $dbText -ForegroundColor $dbColor

    if ($State.Api.Running) {
        $started = if ($State.Api.StartedAt) { $State.Api.StartedAt.ToString('yyyy-MM-dd HH:mm:ss') } else { 'không rõ' }
        Write-Host '  API 8781   : ' -NoNewline
        Write-Host "Đang chạy (PID $($State.Api.Pid), khởi động $started)" -ForegroundColor Green
        if (-not $State.Live.RoutingSupported) {
            Write-Host '               Cảnh báo: tiến trình 8781 cũ chưa có /api/routing (cần cập nhật).' -ForegroundColor Yellow
        }
    } else {
        Write-Host '  API 8781   : ' -NoNewline
        Write-Host 'Đã dừng' -ForegroundColor Yellow
    }

    if ($State.Config) {
        $keyLabel = if ($State.Config.has_key) { 'Đã cấu hình (ẩn)' } else { 'Chưa có (sẽ hỏi ẩn khi chạy)' }
        $keyColor = if ($State.Config.has_key) { 'Green' } else { 'Yellow' }
        $envLabel = if ($State.Config.dotenv_exists) { '.env' } else { 'chưa có .env (dùng mặc định/biến môi trường)' }
        Write-Host "  Cấu hình   : $envLabel"
        Write-Host "  Endpoint   : $($State.Config.base)"
        Write-Host "  Model chính: $($State.Config.model)"
        Write-Host '  API key    : ' -NoNewline
        Write-Host $keyLabel -ForegroundColor $keyColor
        Write-Host "  Định tuyến : writer=$($State.Config.writer_profile) | logic=$($State.Config.logic_profile) | decision=$($State.Config.decision_strategy)"
        if ($State.Config.decision_models -and $State.Config.decision_models.Count -gt 0) {
            Write-Host "  Decisions  : $($State.Config.decision_models -join ', ')"
        }
        $hostedLabel = if ($State.Config.hosted_enabled) { 'BẬT' } else { 'TẮT (phát triển local)' }
        Write-Host "  Hosted API : $hostedLabel"
    } else {
        Write-Host '  Cấu hình   : Chưa đọc được (kiểm tra .venv)' -ForegroundColor Red
    }

    $warnings = @()
    if ($State.DepsStale) { $warnings += 'Thư viện (requirements.txt / package-lock.json) có thay đổi hoặc chưa ghi dấu.' }
    if ($State.BackendStale) { $warnings += 'Mã nguồn backend (server/migrations) mới hơn tiến trình API 8781 đang chạy.' }
    if ($State.ClientStale) { $warnings += 'Giao diện client/src mới hơn bản build client/dist (hoặc chưa build).' }

    if ($warnings.Count -gt 0) {
        Write-Host ''
        Write-Host '  Cần cập nhật:' -ForegroundColor Yellow
        foreach ($w in $warnings) {
            Write-Host "   - $w" -ForegroundColor Yellow
        }
    } else {
        Write-Host ''
        Write-Host '  Trạng thái mã nguồn: Đã đồng bộ.' -ForegroundColor Green
    }
    Write-Host ''
}

function Show-Help {
    Write-Host ''
    Write-Host 'WorldSim Launcher (worldsim.bat)' -ForegroundColor Cyan
    Write-Host 'Cách dùng: worldsim.bat [lệnh] [tùy chọn]'
    Write-Host ''
    Write-Host 'Các lệnh hỗ trợ:'
    Write-Host '  (không tham số)  Mở menu tương tác tiếng Việt'
    Write-Host '  update           Cập nhật & khởi động lại (cài deps nếu đổi, migrate DB, build UI, nạp lại API 8781)'
    Write-Host '  quick            Khởi động / khởi động lại nhanh backend 8781 (bỏ qua build UI)'
    Write-Host '  start            Khởi động WorldSim (dùng scripts\start.ps1)'
    Write-Host '  dev              Đảm bảo DB + API chạy rồi mở Vite Hot-Reload (http://127.0.0.1:5187)'
    Write-Host '  sync             Đồng bộ đầy đủ (pip, npm, migrate 2 DB, tạo lại schema.ts, build UI)'
    Write-Host '  check            Chạy bộ kiểm tra chất lượng (ruff, pytest, client build)'
    Write-Host '  init-env         Tạo file .env từ .env.example nếu chưa có'
    Write-Host '  status           Xem trạng thái DB, API 8781, đồng bộ mã nguồn và định tuyến model'
    Write-Host '  logs             Xem 35 dòng cuối của api.log, output.log và postgres.log'
    Write-Host '  stop             Dừng riêng máy chủ API 8781'
    Write-Host '  stop-all         Dừng cả API 8781 và PostgreSQL 55487'
    Write-Host '  help             Hiển thị hướng dẫn này'
    Write-Host ''
    Write-Host 'Tùy chọn:'
    Write-Host '  -NoBrowser         Không tự mở trình duyệt sau khi khởi động'
    Write-Host '  -SkipBuild         Bỏ qua bước build client'
    Write-Host '  -ExternalDatabase  Dùng PostgreSQL ngoài (WORLDSIM_DATABASE_URL)'
    Write-Host ''
}

function Invoke-EnsurePython {
    if (-not (Test-Path $Python)) {
        throw 'Chưa tìm thấy .venv\Scripts\python.exe. Hãy tạo venv và cài requirements.txt trước.'
    }
}

function Invoke-InstallDeps {
    Invoke-EnsurePython
    Write-Host '-> Cài đặt / cập nhật gói Python...' -ForegroundColor Cyan
    & $Python -m pip install -r (Join-Path $Root 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Cài đặt gói Python thất bại.' }
    Write-Host '-> Cài đặt / cập nhật gói Node (client)...' -ForegroundColor Cyan
    if (Test-Path (Join-Path $Root 'client\package-lock.json')) {
        npm --prefix client ci
    } else {
        npm --prefix client install
    }
    if ($LASTEXITCODE -ne 0) { throw 'Cài đặt gói Node thất bại.' }
    Save-DepsStamp
}

function Invoke-EnsureDatabase {
    if (-not $ExternalDatabase) {
        & (Join-Path $PSScriptRoot 'database.ps1') start
        if ($LASTEXITCODE -ne 0) { throw 'Không khởi động được PostgreSQL.' }
    }
}

function Invoke-Migrations {
    Invoke-EnsurePython
    Write-Host '-> Nâng cấp schema database chính (worldsim)...' -ForegroundColor Cyan
    & $Python -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Migration database worldsim thất bại.' }

    if (-not $ExternalDatabase) {
        Write-Host '-> Nâng cấp schema database kiểm thử (worldsim_test)...' -ForegroundColor Cyan
        $py = @'
from alembic import command
from alembic.config import Config
from server.config import ROOT, database_url
cfg = Config(str(ROOT / "alembic.ini"))
cfg.attributes["database_url"] = database_url(test=True)
command.upgrade(cfg, "head")
'@
        $py | & $Python -
        if ($LASTEXITCODE -ne 0) { throw 'Migration database worldsim_test thất bại.' }
    }
}

function Invoke-BuildClient {
    Write-Host '-> Build giao diện React (client/dist)...' -ForegroundColor Cyan
    npm --prefix client run build
    if ($LASTEXITCODE -ne 0) { throw 'Build giao diện thất bại.' }
}

function Invoke-PromptInferenceKeyIfMissing {
    $cfg = Get-ConfigSummary
    if ($cfg -and $cfg.has_key) { return $null }
    if ($env:WORLDSIM_INFERENCE_API_KEY) { return $null }
    Write-Host ''
    Write-Host 'Chưa tìm thấy khóa suy luận (WORLDSIM_INFERENCE_API_KEY) trong .env hoặc môi trường.' -ForegroundColor Yellow
    $secret = Read-Host 'Nhập khóa suy luận WorldSim (ẩn, để trống để hủy mà không tắt server cũ)' -AsSecureString
    $plain = [System.Net.NetworkCredential]::new('', $secret).Password
    $secret.Dispose()
    if (-not $plain) {
        Write-Host 'Đã hủy thao tác. Tiến trình cũ (nếu có) vẫn được giữ nguyên.' -ForegroundColor Yellow
        return ''
    }
    return $plain
}

function Invoke-RestartApi {
    param([bool]$DoBuild)
    Invoke-EnsurePython
    $state = Get-WorkspaceState

    $promptedKey = Invoke-PromptInferenceKeyIfMissing
    if ($promptedKey -eq '') { return }

    $prevKey = $env:WORLDSIM_INFERENCE_API_KEY
    try {
        if ($null -ne $promptedKey) {
            $env:WORLDSIM_INFERENCE_API_KEY = $promptedKey
        }
        if ($state.DepsStale -and (Test-Path $DepsStamp)) {
            Invoke-InstallDeps
        }
        Invoke-EnsureDatabase
        Invoke-Migrations

        if ($DoBuild) {
            Invoke-BuildClient
        } elseif (-not (Test-Path (Join-Path $Root 'client\dist\index.html'))) {
            Write-Host '-> Chưa có client/dist/index.html, tiến hành build UI...' -ForegroundColor Cyan
            Invoke-BuildClient
        }

        $apiNow = Get-ApiListenerInfo
        if ($apiNow.Running) {
            Write-Host "-> Dừng máy chủ API cũ (PID $($apiNow.Pid))..." -ForegroundColor Cyan
            & (Join-Path $PSScriptRoot 'stop.ps1')
            if ($LASTEXITCODE -ne 0) { throw 'Không dừng được tiến trình API cũ.' }
        }

        Write-Host '-> Khởi động máy chủ API mới trên cổng 8781...' -ForegroundColor Cyan
        $startArgs = @{ SkipBuild = $true }
        if ($ExternalDatabase) { $startArgs['ExternalDatabase'] = $true }
        & (Join-Path $PSScriptRoot 'start.ps1') @startArgs
        if ($LASTEXITCODE -ne 0) { throw 'Không khởi động được API mới.' }

        if (-not $NoBrowser) {
            Write-Host "-> Mở trình duyệt tại $AppUrl" -ForegroundColor Green
            Start-Process $AppUrl | Out-Null
        }
    } finally {
        $env:WORLDSIM_INFERENCE_API_KEY = $prevKey
    }
}

function Invoke-DevMode {
    $state = Get-WorkspaceState
    if (-not $state.Api.Running) {
        Invoke-RestartApi -DoBuild:$false
        $state = Get-WorkspaceState
        if (-not $state.Api.Running) { return }
    } elseif ($state.BackendStale) {
        Write-Host 'Cảnh báo: backend Python mới hơn tiến trình 8781 hiện tại. Dùng lệnh "update" hoặc "quick" để nạp lại.' -ForegroundColor Yellow
    }
    Write-Host "-> Khởi chạy Vite Hot-Reload tại $DevUrl (Nhấn Ctrl+C để dừng Vite)..." -ForegroundColor Cyan
    if (-not $NoBrowser) { Start-Process $DevUrl | Out-Null }
    npm --prefix client run dev
}

function Invoke-FullSync {
    Invoke-InstallDeps
    Invoke-EnsureDatabase
    Invoke-Migrations
    $api = Get-ApiListenerInfo
    if ($api.Running) {
        Write-Host '-> Cập nhật TypeScript schema từ API đang chạy (npm --prefix client run types)...' -ForegroundColor Cyan
        npm --prefix client run types
        if ($LASTEXITCODE -ne 0) { throw 'Không cập nhật được client/src/schema.ts.' }
    } else {
        Write-Host '-> Bỏ qua bước tạo lại schema.ts vì API 8781 chưa chạy.' -ForegroundColor Yellow
    }
    Invoke-BuildClient
    Write-Host 'Đồng bộ đầy đủ hoàn tất.' -ForegroundColor Green
}

function Invoke-QualityCheck {
    Invoke-EnsurePython
    Write-Host '-> [1/3] Kiểm tra lint (ruff)...' -ForegroundColor Cyan
    & (Join-Path $Root '.venv\Scripts\ruff.exe') check server scripts migrations tests
    if ($LASTEXITCODE -ne 0) { throw 'ruff phát hiện lỗi.' }

    Write-Host '-> [2/3] Chạy bộ kiểm thử backend (pytest)...' -ForegroundColor Cyan
    & $Python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'pytest có kiểm thử thất bại.' }

    Write-Host '-> [3/3] Kiểm tra build frontend...' -ForegroundColor Cyan
    Invoke-BuildClient
    Write-Host 'Toàn bộ kiểm tra đã vượt qua.' -ForegroundColor Green
}

function Invoke-InitEnv {
    $example = Join-Path $Root '.env.example'
    $target = Join-Path $Root '.env'
    if (Test-Path $target) {
        Write-Host 'File .env đã tồn tại — không ghi đè để bảo vệ cấu hình hiện tại.' -ForegroundColor Yellow
        return
    }
    if (-not (Test-Path $example)) {
        throw 'Không tìm thấy file .env.example.'
    }
    Copy-Item -Path $example -Destination $target
    Write-Host 'Đã tạo .env từ .env.example. Hãy điền khóa bí mật riêng (file .env được git bỏ qua).' -ForegroundColor Green
}

function Show-Logs {
    foreach ($name in @('api.log', 'output.log', 'postgres.log')) {
        $full = Join-Path $LocalDir $name
        Write-Host ''
        Write-Host "--- .local/$name ---" -ForegroundColor Cyan
        if (Test-Path $full) {
            Get-Content -Path $full -Tail 35
        } else {
            Write-Host '(chưa có file log)'
        }
    }
    Write-Host ''
}

function Invoke-StopAction {
    param([bool]$IncludeDb)
    if ($IncludeDb) {
        & (Join-Path $PSScriptRoot 'stop.ps1') -WithDatabase
    } else {
        & (Join-Path $PSScriptRoot 'stop.ps1')
    }
}

function Start-InteractiveMenu {
    while ($true) {
        $state = Get-WorkspaceState
        Show-StatusBanner -State $state
        Write-Host '  [1] Cập nhật & Khởi động lại (mặc định khi nhấn Enter)' -ForegroundColor Green
        Write-Host '  [2] Khởi động / Khởi động lại nhanh (bỏ qua build UI)'
        Write-Host '  [3] Chế độ phát triển UI (Vite Hot-Reload cổng 5187)'
        Write-Host '  [4] Đồng bộ đầy đủ (deps + 2 DB + schema.ts + build UI)'
        Write-Host '  [5] Chạy bộ kiểm tra chất lượng (ruff + pytest + build)'
        Write-Host '  [6] Tạo file .env mẫu từ .env.example'
        Write-Host '  [7] Làm mới trạng thái & định tuyến model'
        Write-Host '  [8] Xem nhật ký lỗi gần nhất (.local/*.log)'
        Write-Host '  [9] Dừng máy chủ'
        Write-Host '  [0] Thoát'
        Write-Host ''
        $choice = Read-Host 'Chọn thao tác [1]'
        if ([string]::IsNullOrWhiteSpace($choice)) { $choice = '1' }

        try {
            switch ($choice.Trim()) {
                '1' { Invoke-RestartApi -DoBuild:(-not $SkipBuild) }
                '2' { Invoke-RestartApi -DoBuild:$false }
                '3' { Invoke-DevMode }
                '4' { Invoke-FullSync }
                '5' { Invoke-QualityCheck }
                '6' { Invoke-InitEnv }
                '7' { continue }
                '8' { Show-Logs }
                '9' {
                    $sub = Read-Host 'Dừng cả PostgreSQL? (c/K)'
                    Invoke-StopAction -IncludeDb:($sub -match '^[cCyY]')
                }
                '0' { return }
                default { Write-Host 'Lựa chọn không hợp lệ.' -ForegroundColor Yellow }
            }
        } catch {
            Write-Host ''
            Write-Host "Lỗi: $($_.Exception.Message)" -ForegroundColor Red
        }
        Write-Host ''
        [void](Read-Host 'Nhấn Enter để quay lại menu')
    }
}

Push-Location $Root
try {
    switch ($Command.ToLowerInvariant()) {
        'menu'     { Start-InteractiveMenu }
        'update'   { Invoke-RestartApi -DoBuild:(-not $SkipBuild) }
        'restart'  { Invoke-RestartApi -DoBuild:(-not $SkipBuild) }
        'apply'    { Invoke-RestartApi -DoBuild:(-not $SkipBuild) }
        'start'    { Invoke-RestartApi -DoBuild:(-not $SkipBuild) }
        'quick'    { Invoke-RestartApi -DoBuild:$false }
        'dev'      { Invoke-DevMode }
        'sync'     { Invoke-FullSync }
        'check'    { Invoke-QualityCheck }
        'init-env' { Invoke-InitEnv }
        'status'   { Show-StatusBanner -State (Get-WorkspaceState) }
        'logs'     { Show-Logs }
        'stop'     { Invoke-StopAction -IncludeDb:$false }
        'stop-all' { Invoke-StopAction -IncludeDb:$true }
        'help'     { Show-Help }
        '-h'       { Show-Help }
        '--help'   { Show-Help }
        default {
            Write-Host "Không nhận ra lệnh: $Command" -ForegroundColor Red
            Show-Help
            exit 1
        }
    }
} finally {
    Pop-Location
}
