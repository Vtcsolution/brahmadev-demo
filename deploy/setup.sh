#!/usr/bin/env bash
# First install on the server, run once as root:  bash /var/www/brahmadev-demo/deploy/setup.sh
# It makes the database, the .env file, the service and the nginx site. It can be run again safely.
set -euo pipefail
APP=/var/www/brahmadev-demo
PORT=8420
cd "$APP"

if ! systemctl is-active --quiet brahmadev-demo && ss -ltn | grep -q ":$PORT "; then
  echo "Port $PORT is already used by something else. Stop here and tell Claude."; exit 1
fi

python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

if [ ! -f .env ]; then
  PASS=$(python3 -c "import secrets; print(secrets.token_hex(24))")
  sudo -u postgres psql -v ON_ERROR_STOP=1 -q -c "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'brahmadev_demo') THEN CREATE ROLE brahmadev_demo LOGIN; END IF; END \$\$;"
  sudo -u postgres psql -v ON_ERROR_STOP=1 -q -c "ALTER ROLE brahmadev_demo WITH PASSWORD '$PASS';"
  sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname = 'brahmadev_demo'" | grep -q 1 || sudo -u postgres createdb -O brahmadev_demo brahmadev_demo
  cp .env.example .env
  sed -i "s|^DATABASE_URL=.*|DATABASE_URL=postgresql://brahmadev_demo:$PASS@127.0.0.1:5432/brahmadev_demo|" .env
  echo "Made .env with a new database password."
fi
chown www-data:www-data .env && chmod 600 .env

.venv/bin/python -m pytest -q -p no:cacheprovider

cp deploy/brahmadev-demo.service /etc/systemd/system/brahmadev-demo.service
systemctl daemon-reload
systemctl enable -q brahmadev-demo
systemctl restart brahmadev-demo

cp deploy/nginx.conf /etc/nginx/sites-available/brahmadev-demo.conf
ln -sf /etc/nginx/sites-available/brahmadev-demo.conf /etc/nginx/sites-enabled/brahmadev-demo.conf
nginx -t && systemctl reload nginx

sleep 3
curl -fsS "http://127.0.0.1:$PORT/health" && echo " - running"
