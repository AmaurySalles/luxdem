#!/usr/bin/env bash
# One-off setup of a fresh Ubuntu 24.04 beta server (#107). Run as root:
#   BETA_HOST=beta.example.lu ACME_EMAIL=you@example.com DEPLOY_KEY="ssh-ed25519 AAAA…" \
#     bash provision.sh
# Creates the `deploy` user (SSH key only), firewall, Docker, swap, /srv/luxdem with generated
# secrets, the app and infra checkouts, Traefik, and a nightly DB backup. Idempotent.
set -euo pipefail

: "${BETA_HOST:?domain name pointing at this server}"
: "${ACME_EMAIL:?email for Let's Encrypt}"
: "${DEPLOY_KEY:?public SSH key of the laptop that publishes}"
ROOT=/srv/luxdem
APP_REPO=${APP_REPO:-https://github.com/AmaurySalles/luxdem.git}
INFRA_REPO=${INFRA_REPO:-https://github.com/AmaurySalles/luxdem-infra.git}
APP_REF=${APP_REF:-main}

echo "== packages, firewall, unattended upgrades"
apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg git make rsync ufw unattended-upgrades \
  apache2-utils
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw --force enable
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi

echo "== 4 GB swap (8 GB RAM: site 2 workers + Ollama arctic + Postgres)"
if [[ ! -f /swapfile ]]; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "== deploy user, key-only SSH"
id deploy >/dev/null 2>&1 || adduser --disabled-password --gecos '' deploy
usermod -aG docker deploy
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
grep -qF "$DEPLOY_KEY" /home/deploy/.ssh/authorized_keys 2>/dev/null \
  || echo "$DEPLOY_KEY" >> /home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys && chmod 600 /home/deploy/.ssh/authorized_keys
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin prohibit-password/' /etc/ssh/sshd_config
systemctl reload ssh

echo "== $ROOT"
install -d -o deploy -g deploy "$ROOT" "$ROOT"/{releases,backups,secrets,ollama_data,traefik}
[[ -d $ROOT/app ]] || sudo -u deploy git clone -q "$APP_REPO" "$ROOT/app"
sudo -u deploy git -C "$ROOT/app" fetch -q && sudo -u deploy git -C "$ROOT/app" checkout -q "$APP_REF"
[[ -d $ROOT/infra ]] || sudo -u deploy git clone -q "$INFRA_REPO" "$ROOT/infra"

if [[ ! -f $ROOT/.env ]]; then
  echo "== generated secrets"
  db_password=$(openssl rand -hex 24)
  cat > "$ROOT/.env" <<ENV
LUXDEM_ROOT=$ROOT
BETA_HOST=$BETA_HOST
POSTGRES_DB=luxdem_beta
POSTGRES_USER=luxdem_beta
POSTGRES_PASSWORD=$db_password
BACKUP_REMOTE=
ENV
  cat > "$ROOT/secrets/prod.yaml" <<YAML
authentication:
  secret_key: $(openssl rand -hex 32)
database:
  db_host: db
  db_port: 5432
  db_name: luxdem_beta
  db_username: luxdem_beta
  db_password: $db_password
ollama:
  base_url: http://ollama:11434
chroma:
  directory: chroma  # the bundle's copy, mounted at /app/data
YAML
  chown deploy:deploy "$ROOT/.env" "$ROOT/secrets/prod.yaml"
  chmod 600 "$ROOT/.env" "$ROOT/secrets/prod.yaml"
fi

if [[ ! -f $ROOT/infra/.env ]]; then
  echo "== Traefik (luxdem-infra template)"
  dash_password=$(openssl rand -hex 12)
  cat > "$ROOT/infra/.env" <<ENV
acme_email=$ACME_EMAIL
traefik_volume=$ROOT/traefik
traefik_dashboard_url=traefik.$BETA_HOST
traefik_username=admin
traefik_hashed_password=$(htpasswd -nbB admin "$dash_password" | cut -d: -f2 | sed 's/\$/$$/g')
ENV
  chmod 600 "$ROOT/infra/.env"
  echo "Traefik dashboard: admin / $dash_password (shown once)"
fi
(cd "$ROOT/infra" && docker compose -f docker-compose.traefik.yml up -d)

echo "== nightly DB backup"
echo "30 3 * * * deploy $ROOT/app/deploy/beta/backup.sh nightly >> $ROOT/backups/cron.log 2>&1" \
  > /etc/cron.d/luxdem-backup

echo "PROVISIONED. Next: install_arctic.sh, then a first publish from the laptop."
