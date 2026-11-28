#!/bin/bash
# Installation sur le VPS. À lancer en root, depuis /opt/compta-2tic.
set -euo pipefail

apt-get update
apt-get install -y python3 python3-venv python3-pip nginx \
  tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng poppler-utils antiword fonts-dejavu-core

id compta >/dev/null 2>&1 || useradd --system --create-home --home-dir /var/lib/compta-2tic --shell /usr/sbin/nologin compta
install -d -o compta -g compta /var/lib/compta-2tic /opt/compta-2tic

python3 -m venv /opt/compta-2tic/.venv
/opt/compta-2tic/.venv/bin/pip install --upgrade pip
/opt/compta-2tic/.venv/bin/pip install -r /opt/compta-2tic/requirements.txt

if [[ ! -f /etc/compta-2tic.env ]]; then
  password="$(openssl rand -base64 18)"
  cat > /etc/compta-2tic.env <<EOF
COMPTA_DATA=/var/lib/compta-2tic
COMPTA_PASSWORD=${password}
EOF
  chmod 600 /etc/compta-2tic.env
  echo "Mot de passe initial : ${password}"
fi

cp /opt/compta-2tic/deploy/compta-2tic.service /etc/systemd/system/compta-2tic.service
cp /opt/compta-2tic/deploy/nginx.conf /etc/nginx/sites-available/compta-2tic
ln -sfn /etc/nginx/sites-available/compta-2tic /etc/nginx/sites-enabled/compta-2tic
rm -f /etc/nginx/sites-enabled/default

systemctl daemon-reload
systemctl enable --now compta-2tic
nginx -t
systemctl reload nginx
echo "Application disponible sur le port 80."
