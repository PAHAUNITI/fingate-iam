$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")

if (-not (Test-NetConnection -ComputerName 127.0.0.1 -Port 5432 -InformationLevel Quiet -WarningAction SilentlyContinue)) {
    Write-Host "Starting PostgreSQL 17..."
    & "$root\tools\pgsql\bin\pg_ctl.exe" -D "$root\pgdata" -l "$root\reports\postgres.log" -o "-h 127.0.0.1 -p 5432" start
}

& "$root\.venv\Scripts\python.exe" "$root\scripts\bootstrap_db.py"

if (-not (Test-Path "$root\frontend\dist\index.html")) {
    Write-Host "Building React TypeScript frontend..."
    npm.cmd --prefix "$root\frontend" run build
}

Write-Host "Starting FinGate IAM at http://127.0.0.1:8000"
& "$root\.venv\Scripts\uvicorn.exe" app.main:app --app-dir "$root\backend" --host 127.0.0.1 --port 8000
