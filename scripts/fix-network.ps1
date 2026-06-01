# 修复 WSL 网络，使 Windows 浏览器能访问 localhost:8000
# 必须以管理员身份运行 PowerShell，然后执行： .\scripts\fix-network.ps1

Write-Host ">>> 关闭 WSL（使 .wslconfig 生效）..." -ForegroundColor Cyan
wsl --shutdown
Start-Sleep -Seconds 3

Write-Host ">>> 重新启动服务..." -ForegroundColor Cyan
wsl -e bash -lc "cd /mnt/d/30323/Desktop/python-tool && docker compose up -d"
Start-Sleep -Seconds 8

Write-Host ">>> 测试 Windows 能否访问 localhost:8000 ..." -ForegroundColor Cyan
try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 5
    Write-Host "成功！ $($r.Content)" -ForegroundColor Green
    Start-Process "http://localhost:8000/docs"
} catch {
    Write-Host "localhost 仍无法访问。" -ForegroundColor Red
    Write-Host "建议安装 Docker Desktop for Windows，或查看 scripts/wsl-network-fix.md" -ForegroundColor Yellow
}
