# WSL 网络修复说明
#
# 问题：Docker 在 WSL 里运行正常，但 Windows 浏览器访问 localhost:8000 失败
# 原因：WSL2 端口未转发到 Windows（尤其 .wslconfig 里 firewall=true 时）
#
# 方案 A（推荐）：修改 C:\Users\<你的用户名>\.wslconfig
#
# [experimental]
# autoMemoryReclaim=gradual
# networkingMode=mirrored
# hostAddressLoopback=true
# dnsTunneling=true
# firewall=false
# autoProxy=true
#
# 保存后在 PowerShell（管理员）执行：
#   wsl --shutdown
# 然后重新打开 WSL，再启动服务：
#   wsl -e bash -lc "cd /mnt/d/30323/Desktop/python-tool && docker compose up -d"
#
# 之后浏览器访问：http://localhost:8000/docs
#
# 方案 B：用 WSL 局域网 IP 访问（临时）
#   wsl hostname -I
#   浏览器打开 http://<第一个IP>:8000/docs
#   例如：http://192.168.1.191:8000/docs
#
# 方案 C：安装 Docker Desktop for Windows（自动处理端口转发）
