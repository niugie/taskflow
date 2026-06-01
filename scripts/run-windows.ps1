# Windows 本地启动（不依赖 WSL 网络，浏览器可直接访问）
# 用法：.\scripts\run-windows.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path ".venv")) {
    Write-Host ">>> 创建虚拟环境并安装依赖..." -ForegroundColor Cyan
    python -m venv .venv
    .\.venv\Scripts\pip install -r requirements.txt
}

New-Item -ItemType Directory -Force -Path "data" | Out-Null

$env:LOCAL_DEV = "true"
$env:DATABASE_URL = "sqlite:///./data/taskflow.db"
$env:REDIS_URL = "memory://"
$env:SECRET_KEY = "local-dev-secret-key"

Write-Host ""
Write-Host ">>> 启动 API（Windows 本机）..." -ForegroundColor Green
Write-Host ">>> 浏览器打开: http://127.0.0.1:8000/docs" -ForegroundColor Yellow
Write-Host ">>> 按 Ctrl+C 停止" -ForegroundColor Gray
Write-Host ""

Start-Process "http://127.0.0.1:8000/docs"
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
