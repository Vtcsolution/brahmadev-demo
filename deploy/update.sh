#!/usr/bin/env bash
# Update the demo on the server:  bash /var/www/brahmadev-demo/deploy/update.sh
# Tests run first; if they fail, the running demo is left as it was.
set -euo pipefail
cd /var/www/brahmadev-demo
git pull --ff-only
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m pytest -q -p no:cacheprovider
systemctl restart brahmadev-demo
sleep 3
curl -fsS http://127.0.0.1:8420/health && echo " - running"
