# Starts a local Redis server for the test environment (Windows, no Docker).
# Expects Redis extracted to $env:USERPROFILE\redis (redis-server.exe, redis-cli.exe).
#
# Usage:
#   .\scripts\start_redis.ps1          # start (no-op if already running)
#   .\scripts\start_redis.ps1 -Stop    # stop the Redis started by this script

param(
    [switch]$Stop,
    [int]$Port = 6379
)

$ErrorActionPreference = 'Stop'

$redisDir    = Join-Path $env:USERPROFILE 'redis'
$serverExe   = Join-Path $redisDir 'redis-server.exe'
$cliExe      = Join-Path $redisDir 'redis-cli.exe'

function Test-RedisPort {
    param([int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        $ok = $async.AsyncWaitHandle.WaitOne(500)
        return ($ok -and $client.Connected)
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

if ($Stop) {
    $procs = Get-Process -Name 'redis-server' -ErrorAction SilentlyContinue
    if (-not $procs) {
        Write-Host 'No redis-server process running.'
        exit 0
    }
    $procs | Stop-Process -Force
    Write-Host "Stopped redis-server (PID: $($procs.Id -join ', '))."
    exit 0
}

if (-not (Test-Path $serverExe)) {
    Write-Host "redis-server.exe not found at: $serverExe" -ForegroundColor Red
    Write-Host 'Extract Redis to that folder first, e.g.:'
    Write-Host '  $dest = "$env:USERPROFILE\redis"; New-Item -ItemType Directory -Force -Path $dest | Out-Null'
    Write-Host '  Expand-Archive -Path <path-to>\Redis-x64-3.0.504.zip -DestinationPath $dest -Force'
    exit 1
}

if (Test-RedisPort -Port $Port) {
    Write-Host "Something is already listening on port $Port. Redis is probably running."
    exit 0
}

Write-Host "Starting Redis on port $Port..."
$proc = Start-Process -FilePath $serverExe `
    -ArgumentList "--port $Port" `
    -WorkingDirectory $redisDir `
    -WindowStyle Minimized `
    -PassThru

Start-Sleep -Milliseconds 800

if ($proc.HasExited) {
    Write-Host "redis-server exited immediately (exit code $($proc.ExitCode))." -ForegroundColor Red
    exit 1
}

if (Test-Path $cliExe) {
    $pong = & $cliExe -p $Port ping
    Write-Host "redis-cli ping -> $pong"
} else {
    Write-Host "redis-cli.exe not found; port check only."
    if (-not (Test-RedisPort -Port $Port)) {
        Write-Host "Port $Port is not reachable yet." -ForegroundColor Yellow
        exit 1
    }
}

Write-Host "Redis is running (PID $($proc.Id)). Stop it with: .\scripts\start_redis.ps1 -Stop"
