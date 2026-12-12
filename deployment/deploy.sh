#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
trap 'echo "Echec ligne $LINENO" >&2' ERR
MODE=all
if (( $# )); then MODE="$1"; fi
case "$MODE" in all|server|build) ;; *) echo "Usage: bash deploy.sh [all|server|build]"; exit 2;; esac
[[ $EUID -ne 0 ]] || { echo "Executer comme utilisateur normal avec sudo."; exit 1; }
DOMAIN=master-1.southafricanorth.cloudapp.azure.com
IP=102.37.218.212
API="https://$DOMAIN"
WORK="$HOME/oro-integration-test"
REPO=https://github.com/LEPR0-git/ORO-WORKSHOP-INF4027.git
MOBILE=https://github.com/LEPR0-git/oro-mobile.git
MOBILE_SHA=a565eb753b6d3e0e7604998a63924c0c89825458
mkdir -p "$WORK"
sudo -v
sudo apt-get update
sudo apt-get install -y git curl ca-certificates python3 python3-venv openssl
if [[ ! -d "$WORK/backend/.git" ]]; then
  git clone --single-branch -b integration-deploiement-test "$REPO" "$WORK/backend"
else
  git -C "$WORK/backend" pull --ff-only origin integration-deploiement-test
fi
if [[ "$MODE" != build ]]; then
  getent ahostsv4 "$DOMAIN" | awk '{print $1}' | grep -Fx "$IP" >/dev/null || { echo "DNS non conforme"; exit 1; }
  sudo apt-get install -y nginx certbot
  if ! id oro-test >/dev/null 2>&1; then sudo useradd --system --user-group --home /var/lib/oro-test --shell /usr/sbin/nologin oro-test; fi
  sudo install -d -m 0755 /opt/oro-test
  sudo install -d -m 0750 -o oro-test -g oro-test /var/lib/oro-test
  sudo install -d -m 0750 -o root -g oro-test /etc/oro-test
  sudo install -m 0644 "$WORK/backend/deployment/test_api.py" /opt/oro-test/app.py
  sudo python3 -m venv /opt/oro-test/venv
  sudo /opt/oro-test/venv/bin/pip install 'fastapi>=0.115,<1' 'uvicorn>=0.34,<1' 'PyJWT[crypto]>=2.10,<3' 'python-multipart>=0.0.20,<1' 'Pillow>=11.3,<13'
  sudo /opt/oro-test/venv/bin/python -m py_compile /opt/oro-test/app.py
  if ! sudo test -f /etc/oro-test/jwt-private.pem; then
    sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out /etc/oro-test/jwt-private.pem
  fi
  sudo openssl pkey -in /etc/oro-test/jwt-private.pem -pubout -out /etc/oro-test/jwt-public.pem
  sudo chown root:oro-test /etc/oro-test/jwt-{private,public}.pem
  sudo chmod 640 /etc/oro-test/jwt-{private,public}.pem
  if ! sudo test -f /etc/oro-test/service.env; then
    PW="$(openssl rand -hex 24)"
    printf '%s\n' 'ORO_TEST_EMAIL=test@oro.test' "ORO_TEST_PASSWORD=$PW" 'ORO_DATA_DIR=/var/lib/oro-test' 'ORO_JWT_PRIVATE=/etc/oro-test/jwt-private.pem' 'ORO_JWT_PUBLIC=/etc/oro-test/jwt-public.pem' | sudo sh -c 'umask 077; cat > /etc/oro-test/service.env'
    unset PW
  fi
  sudo chmod 600 /etc/oro-test/service.env
  sudo tee /etc/systemd/system/oro-test.service >/dev/null <<'UNIT'
[Unit]
Description=ORO authenticated test API
After=network.target
[Service]
User=oro-test
Group=oro-test
WorkingDirectory=/opt/oro-test
EnvironmentFile=/etc/oro-test/service.env
ExecStart=/opt/oro-test/venv/bin/uvicorn app:app --host 127.0.0.1 --port 18000 --limit-concurrency 20 --no-access-log
Restart=on-failure
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/oro-test
[Install]
WantedBy=multi-user.target
UNIT
  sudo systemctl daemon-reload
  sudo systemctl enable --now oro-test
  sudo systemctl restart oro-test
  curl --fail --retry 10 --retry-connrefused --retry-delay 1 http://127.0.0.1:18000/api/v1/health
  sudo install -d -m 0755 /var/www/oro-acme
  SITE=/etc/nginx/sites-available/oro-test
  LINK=/etc/nginx/sites-enabled/oro-test
  if ! sudo test -e "$SITE"; then
    if sudo nginx -T 2>/dev/null | grep -E "server_name[[:space:]].*master-1\.southafricanorth\.cloudapp\.azure\.com" >/dev/null; then
      echo "DNS deja utilise par un autre vhost. Arret."; exit 1
    fi
  fi
  if ! sudo test -s "/etc/letsencrypt/live/$DOMAIN/fullchain.pem"; then
    sudo tee "$SITE" >/dev/null <<NGINX
server {
    listen 80;
    server_name $DOMAIN;
    location ^~ /.well-known/acme-challenge/ { root /var/www/oro-acme; }
    location / { return 503; }
}
NGINX
    sudo ln -sfn "$SITE" "$LINK"
    sudo nginx -t
    sudo systemctl enable --now nginx
    sudo systemctl reload nginx
    if [[ -v LE_EMAIL && -n "$LE_EMAIL" ]]; then
      sudo certbot certonly --webroot -w /var/www/oro-acme -d "$DOMAIN" --non-interactive --agree-tos -m "$LE_EMAIL"
    else
      sudo certbot certonly --webroot -w /var/www/oro-acme -d "$DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email
    fi
  fi
  sudo tee "$SITE" >/dev/null <<NGINX
limit_req_zone \$binary_remote_addr zone=oro_test_login:10m rate=5r/m;
limit_req_zone \$binary_remote_addr zone=oro_test_api:10m rate=60r/m;
server {
    listen 80;
    server_name $DOMAIN;
    location ^~ /.well-known/acme-challenge/ { root /var/www/oro-acme; }
    location / { return 301 https://$DOMAIN\$request_uri; }
}
server {
    listen 443 ssl;
    server_name $DOMAIN;
    ssl_certificate /etc/letsencrypt/live/$DOMAIN/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$DOMAIN/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    client_max_body_size 6m;
    client_body_timeout 20s;
    limit_req_status 429;
    add_header X-Content-Type-Options nosniff always;
    add_header Cache-Control "no-store" always;
    location = /api/v1/auth/login {
        limit_req zone=oro_test_login burst=5 nodelay;
        proxy_pass http://127.0.0.1:18000;
    }
    location = /api/v1/health { proxy_pass http://127.0.0.1:18000; }
    location = /api/v1/signalements {
        limit_req zone=oro_test_api burst=15 nodelay;
        proxy_pass http://127.0.0.1:18000;
    }
    location / { return 404; }
}
NGINX
  sudo ln -sfn "$SITE" "$LINK"
  sudo nginx -t
  sudo systemctl enable --now nginx
  sudo systemctl reload nginx
  sudo install -d /etc/letsencrypt/renewal-hooks/deploy
  printf '#!/bin/sh\nsystemctl reload nginx\n' | sudo tee /etc/letsencrypt/renewal-hooks/deploy/oro-reload-nginx >/dev/null
  sudo chmod 755 /etc/letsencrypt/renewal-hooks/deploy/oro-reload-nginx
  sudo systemctl enable --now certbot.timer
  curl --fail --retry 5 "$API/api/v1/health"
  sudo python3 - "$API" <<'PY'
import json, sys, urllib.request, urllib.error
base=sys.argv[1]
env=dict(line.strip().split("=",1) for line in open("/etc/oro-test/service.env") if "=" in line)
def request(path, data=None, token=None):
    h={"Accept":"application/json"}
    if data is not None: h["Content-Type"]="application/json"
    if token: h["Authorization"]="Bearer "+token
    return urllib.request.urlopen(urllib.request.Request(base+path, data=None if data is None else json.dumps(data).encode(), headers=h), timeout=25)
try:
    request("/api/v1/signalements?utilisateur_id=oro-test")
    raise SystemExit("ERREUR: API non protegee")
except urllib.error.HTTPError as e:
    if e.code != 401: raise
with request("/api/v1/auth/login", {"email":env["ORO_TEST_EMAIL"],"password":env["ORO_TEST_PASSWORD"]}) as r:
    token=json.load(r)["access_token"]
with request("/api/v1/signalements?utilisateur_id=oro-test", token=token) as r:
    assert isinstance(json.load(r),list)
print("HTTPS, login JWT, refus anonyme et historique: OK")
PY
  echo "Compte test: test@oro.test"
  echo "Mot de passe: sudo grep '^ORO_TEST_PASSWORD=' /etc/oro-test/service.env"
fi
if [[ "$MODE" != server ]]; then
  [[ "$(uname -m)" == x86_64 ]] || { echo "Build Android: Linux x86_64 requis."; exit 1; }
  sudo apt-get install -y unzip xz-utils zip libglu1-mesa openjdk-17-jdk
  export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
  export ANDROID_HOME="$WORK/android-sdk"
  export ANDROID_SDK_ROOT="$ANDROID_HOME"
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  if [[ ! -x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" ]]; then
    TMP="$(mktemp -d)"
    curl --fail --location --retry 3 https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip -o "$TMP/tools.zip"
    unzip -q "$TMP/tools.zip" -d "$TMP"
    mv "$TMP/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest"
    rm -rf "$TMP"
  fi
  SDK="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
  # Ce lancement accepte les licences Android SDK.
  set +o pipefail
  yes | "$SDK" --sdk_root="$ANDROID_HOME" --licenses
  set -o pipefail
  "$SDK" --sdk_root="$ANDROID_HOME" 'platform-tools' 'platforms;android-36' 'build-tools;36.0.0' 'ndk;27.0.12077973'
  if [[ ! -d "$WORK/flutter/.git" ]]; then
    git clone --depth 1 --branch 3.32.8 https://github.com/flutter/flutter.git "$WORK/flutter"
  fi
  export PATH="$WORK/flutter/bin:$ANDROID_HOME/platform-tools:$PATH"
  flutter config --no-analytics
  flutter config --android-sdk "$ANDROID_HOME"
  flutter precache --android
  if [[ ! -d "$WORK/mobile/.git" ]]; then git clone "$MOBILE" "$WORK/mobile"; fi
  git -C "$WORK/mobile" fetch origin main
  git -C "$WORK/mobile" checkout --detach "$MOBILE_SHA"
  cd "$WORK/mobile"
  python3 scripts/preparer_modele.py
  flutter pub get
  flutter analyze
  flutter test
  flutter build apk --release --target-platform android-arm64 --dart-define="ORO_API_URL=$API"
  mkdir -p "$WORK/artifacts"
  cp build/app/outputs/flutter-apk/app-release.apk "$WORK/artifacts/ORO-test-arm64.apk"
  sha256sum "$WORK/artifacts/ORO-test-arm64.apk" | tee "$WORK/artifacts/ORO-test-arm64.apk.sha256"
  ls -lh "$WORK/artifacts/ORO-test-arm64.apk"
  echo "APK de test: $WORK/artifacts/ORO-test-arm64.apk (signature debug du projet source)"
fi
echo "Termine: $MODE. API de TEST uniquement; validation metier definitive non integree."
