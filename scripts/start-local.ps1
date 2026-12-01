$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$env:ADC_DB_PATH = Join-Path $project 'data\adc.sqlite3'
$env:ADC_AUDIO_DIR = Join-Path $project 'data\audio'
if (-not $env:ADC_TOKEN_SECRET) { $env:ADC_TOKEN_SECRET = 'local-development-secret-change-before-sharing' }
$python = Join-Path $project '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python.exe' }
$pgData = Join-Path $project 'data\postgres18'
$pgEnv = Join-Path $project 'data\local-db.env'
$pgBin = Join-Path $env:ProgramFiles 'PostgreSQL\18\bin'
if (-not (Test-Path $pgData)) {
    $initdb = Join-Path $pgBin 'initdb.exe'
    if (-not (Test-Path $initdb)) { throw 'PostgreSQL 18 is not installed. Install PostgreSQL locally or configure SQLite with ADC_DB_PATH.' }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $pgData) | Out-Null
    $dbPassword = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $passwordFile = Join-Path (Split-Path -Parent $pgData) 'postgres-password.tmp'
    Set-Content -LiteralPath $passwordFile -Value $dbPassword -Encoding ascii -NoNewline
    & $initdb -D $pgData -U adc_local --encoding=UTF8 --locale=C --auth-local=trust --auth-host=scram-sha-256 --pwfile=$passwordFile
    if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the project-local PostgreSQL database.' }
    Remove-Item -LiteralPath $passwordFile -Force
    Set-Content -LiteralPath $pgEnv -Value "ADC_DATABASE_URL=postgresql+psycopg://adc_local:$dbPassword@127.0.0.1:55432/adc_local" -Encoding ascii
}
if (Test-Path $pgData) {
    $portOpen = Test-NetConnection 127.0.0.1 -Port 55432 -InformationLevel Quiet
    if (-not $portOpen) {
        $server = Join-Path $pgBin 'postgres.exe'
        if (-not (Test-Path $server)) { throw 'Project PostgreSQL data exists, but PostgreSQL 18 is missing.' }
        $pg = Start-Process -FilePath $server -ArgumentList @('-D',$pgData,'-h','127.0.0.1','-p','55432') -WindowStyle Hidden -PassThru
        for ($i=0; $i -lt 15; $i++) { Start-Sleep -Seconds 1; if (Test-NetConnection 127.0.0.1 -Port 55432 -InformationLevel Quiet) { break }; if ($pg.HasExited) { throw 'The local PostgreSQL server exited during startup.' } }
        if (-not (Test-NetConnection 127.0.0.1 -Port 55432 -InformationLevel Quiet)) { throw 'Timed out waiting for local PostgreSQL.' }
    }
    if (Test-Path $pgEnv) {
        foreach ($line in Get-Content $pgEnv) { if ($line -match '^([^#=]+)=(.*)$') { Set-Item -Path "Env:$($Matches[1])" -Value $Matches[2] } }
        & $python (Join-Path $project 'scripts\prepare-postgres.py')
        if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the local PostgreSQL database.' }
        Push-Location (Join-Path $project 'backend')
        try { & (Join-Path $project '.venv\Scripts\alembic.exe') upgrade head; if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL migration failed.' } } finally { Pop-Location }
    }
}
$api = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8011') -WorkingDirectory (Join-Path $project 'backend') -WindowStyle Hidden -PassThru
$npm = Join-Path $env:ProgramFiles 'nodejs\npm.cmd'
$web = Start-Process -FilePath $npm -ArgumentList @('run','dev') -WorkingDirectory (Join-Path $project 'web') -WindowStyle Hidden -PassThru
$adb = Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
if (Test-Path $adb) {
    $deviceIds = @(& $adb devices | ForEach-Object { if ($_ -match '^([^\s]+)\s+device$') { $Matches[1] } })
    foreach ($deviceId in $deviceIds) { & $adb -s $deviceId reverse tcp:8011 tcp:8011 | Out-Null }
}
Start-Sleep -Seconds 2
Write-Output "API PID: $($api.Id) | http://127.0.0.1:8011/docs"
Write-Output "Web PID: $($web.Id) | http://127.0.0.1:5173"
