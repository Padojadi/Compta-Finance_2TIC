#!/bin/bash
# Déploie l'application vers le VPS.
# La clé doit être la clé PRIVÉE SSH (pas le fichier .pub).
# Exemple : SSH_KEY=~/.ssh/id_ed25519 ./deploy/deploy.sh root@195.110.35.45
set -euo pipefail

TARGET="${1:-root@195.110.35.45}"
KEY="${SSH_KEY:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if [[ -z "$KEY" || ! -f "$KEY" ]]; then
  echo "Indiquez la clé privée : SSH_KEY=/chemin/id_ed25519 $0 ${TARGET}" >&2
  echo "Le fichier .pub joint à la demande ne permet pas d'ouvrir la session." >&2
  exit 1
fi

ssh_opts=(-i "$KEY" -o BatchMode=yes -o StrictHostKeyChecking=accept-new)
rsync -az --delete \
  --exclude data --exclude .git --exclude .venv --exclude __pycache__ --exclude .pytest_cache \
  -e "ssh ${ssh_opts[*]}" \
  "$ROOT/" "${TARGET}:/opt/compta-2tic/"
ssh "${ssh_opts[@]}" "$TARGET" "bash /opt/compta-2tic/deploy/install.sh"
