# 修复 localhost 访问（必须以管理员身份运行 PowerShell）
# 用法：右键 PowerShell -> 以管理员身份运行 -> .\scripts\fix-network-admin.ps1

$ErrorActionPreference = "Stop"

Write-Host ">>> 关闭 WSL 使网络配置生效..." -ForegroundColor Cyan
wsl --shutdown
Start-Sleep -Seconds 5

$ProjectPath = "/mnt/d/30323/Desktop/python-tool"
Write-Host ">>> 启动 Docker 服务..." -ForegroundColor Cyan
wsl -e bash -lc "cd $ProjectPath && docker compose up -d"
Start-Sleep -Seconds 8

$wslIp = (wsl hostname -I).Trim().Split()[0]
Write-Host ">>> WSL IP: $wslIp" -ForegroundColor Cyan

Write-Host ">>> 配置端口转发 127.0.0.1:8000 -> ${wslIp}:8000 ..." -ForegroundColor Cyan
netsh interface portproxy delete v4tov4 listenaddress=127.0.0.1 listenport=8000 2>$null
netsh interface portproxy add v4tov4 listenaddress=127.0.0.1 listenport=8000 connectaddress=$wslIp connectport=8000
netsh interface portproxy show all

Write-Host ""
Write-Host ">>> 测试访问..." -ForegroundColor Cyan
try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 5
    Write-Host "成功！ $($r.Content)" -ForegroundColor Green
    Start-Process "http://127.0.0.1:8000/docs"
} catch {
    Write-Host "localhost 仍失败，请改用隧道方案: .\scripts\tunnel.ps1" -ForegroundColor Yellow
}
