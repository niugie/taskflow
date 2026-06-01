# Public tunnel to access API from Windows browser
# Usage: .\scripts\tunnel.ps1
# IMPORTANT: Keep the opened window running. Closing it kills the link.

$ProjectRoot = Split-Path $PSScriptRoot -Parent
$WslPath = (wsl wslpath -a $ProjectRoot).Trim()
Set-Location $ProjectRoot

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host ""
Write-Host "Starting Docker in WSL..." -ForegroundColor Cyan
wsl -e bash -lc "cd '$WslPath' && docker compose up -d"
Start-Sleep -Seconds 5

$health = wsl -e bash -lc "curl -s -m 5 http://127.0.0.1:8000/health"
if ($health -notmatch '"status":"ok"') {
    Write-Host "API is not ready. Check logs:" -ForegroundColor Red
    Write-Host "  wsl -e bash -lc `"cd '$WslPath' && docker compose logs --tail=20 api`""
    exit 1
}
Write-Host "API is healthy in WSL." -ForegroundColor Green

Write-Host ""
Write-Host "Opening a NEW window for the tunnel..." -ForegroundColor Cyan
Write-Host "Rules:" -ForegroundColor Yellow
Write-Host "  1. Wait until you see: https://xxxxx.lhr.life"
Write-Host "  2. Open in browser:     https://xxxxx.lhr.life/"
Write-Host "     (API docs:            https://xxxxx.lhr.life/docs)"
Write-Host "  3. DO NOT close that window while using the API"
Write-Host "  4. Old URLs stop working after the window is closed"
Write-Host ""

$tunnelCmd = @"
Write-Host '=== TaskFlow Tunnel ===' -ForegroundColor Green
Write-Host 'Waiting for tunnel URL (https://xxxxx.lhr.life)...' -ForegroundColor Yellow
Write-Host 'Then open: https://YOUR-URL/docs' -ForegroundColor Yellow
Write-Host 'Keep this window open!' -ForegroundColor Red
Write-Host ''
wsl ssh -tt -o StrictHostKeyChecking=no -o ServerAliveInterval=15 -o ServerAliveCountMax=10 -o ExitOnForwardFailure=yes -R 80:127.0.0.1:8000 nokey@localhost.run
Write-Host ''
Write-Host 'Tunnel closed. Press Enter to exit.' -ForegroundColor Gray
Read-Host
"@

Start-Process powershell -ArgumentList "-NoExit", "-Command", $tunnelCmd

Write-Host "Done. Check the new PowerShell window for your tunnel URL." -ForegroundColor Green
