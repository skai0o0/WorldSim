param([ValidateSet('start', 'stop', 'status')] [string]$Action = 'start')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root '.local'
$data = Join-Path $dir 'postgres'
$secret = Join-Path $dir 'db-password'
$bin = if ($env:WORLDSIM_PG_BIN) { $env:WORLDSIM_PG_BIN } else { 'C:\Program Files\PostgreSQL\17\bin' }
$ctl = Join-Path $bin 'pg_ctl.exe'
if ($Action -ne 'start') {
    & $ctl -D $data $Action
    exit $LASTEXITCODE
}
New-Item -ItemType Directory -Force -Path $dir | Out-Null
if (-not (Test-Path (Join-Path $data 'PG_VERSION'))) {
    if (Test-Path $data) { throw 'Existing database directory is incomplete. Check it before initializing.' }
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 32
    $random.GetBytes($bytes)
    $random.Dispose()
    [IO.File]::WriteAllText($secret, [Convert]::ToBase64String($bytes))
    & (Join-Path $bin 'initdb.exe') -D $data -U worldsim -A scram-sha-256 "--pwfile=$secret" --encoding=UTF8 --locale=C
    if ($LASTEXITCODE -ne 0) { throw 'Database initialization failed' }
}
& $ctl status -D $data | Out-Null
if ($LASTEXITCODE -ne 0) {
    # Give PostgreSQL its own console so closing a login prompt cannot interrupt a commit.
    $log = Join-Path $dir 'postgres.log'
    $startup = Start-Process -FilePath $ctl -WindowStyle Hidden -PassThru -ArgumentList @(
        'start', '-D', ('"{0}"' -f $data), '-w', '-l', ('"{0}"' -f $log),
        '-o', '"-p 55487 -h 127.0.0.1"'
    )
    # Wait only for pg_ctl's readiness result. The database must outlive this launcher.
    $startup.WaitForExit()
    if ($startup.ExitCode -ne 0) { throw 'Database startup failed. Check .local/postgres.log' }
}
$prior = $env:PGPASSWORD
try {
    $env:PGPASSWORD = [IO.File]::ReadAllText($secret).Trim()
    foreach ($name in @('worldsim', 'worldsim_test')) {
        $found = & (Join-Path $bin 'psql.exe') -X -w -h 127.0.0.1 -p 55487 -U worldsim -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname = '$name'"
        if ($LASTEXITCODE -ne 0) { throw 'Cannot connect to WorldSim database' }
        if ($found -ne '1') {
            & (Join-Path $bin 'createdb.exe') -w -h 127.0.0.1 -p 55487 -U worldsim $name
            if ($LASTEXITCODE -ne 0) { throw 'Database creation failed' }
        }
    }
} finally { $env:PGPASSWORD = $prior }
Write-Output 'WorldSim PostgreSQL is ready on 127.0.0.1:55487'
