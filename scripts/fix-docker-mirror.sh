#!/bin/bash
set -e

sudo tee /etc/docker/daemon.json > /dev/null <<'EOF'
{
  "registry-mirrors": [
    "https://docker.1ms.run",
    "https://docker.m.daocloud.io"
  ]
}
EOF

sudo systemctl restart docker 2>/dev/null || sudo service docker restart
sleep 2
echo "Updated registry mirrors:"
docker info | grep -A5 "Registry Mirrors"
