# 本地启动用，PowerShell 里： .\scripts\start.ps1

$ProjectRoot = Split-Path $PSScriptRoot -Parent
$WslPath = (wsl wslpath -a $ProjectRoot).Trim()

Write-Host ">>> 启动 Docker..." -ForegroundColor Cyan
wsl -e bash -lc "cd '$WslPath' && docker compose up -d"

Start-Sleep -Seconds 6

Write-Host ">>> 容器状态" -ForegroundColor Cyan
wsl -e bash -lc "cd '$WslPath' && docker compose ps"

$health = wsl -e bash -lc "curl -s -m 5 http://127.0.0.1:8000/health"
Write-Host $health

if ($health -match '"status":"ok"') {
    Write-Host ""
    Write-Host "OK，浏览器打开 http://localhost:8000" -ForegroundColor Green
    Write-Host "localhost 不通就跑 .\scripts\tunnel.ps1" -ForegroundColor Yellow
    Start-Process "http://localhost:8000"
} else {
    Write-Host "没起来，看日志：" -ForegroundColor Red
    Write-Host "  wsl -e bash -lc `"cd '$WslPath' && docker compose logs --tail=30 api`""
}
