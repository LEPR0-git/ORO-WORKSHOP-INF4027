#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $EUID -ne 0 ]] || { echo "Lancer comme utilisateur lepro." >&2; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$HOME/oro-supervision"
PRED="$WORK/predict"
DASH="$WORK/dashboard"
HOST=master-1.southafricanorth.cloudapp.azure.com
SITE=/etc/nginx/sites-available/oro-test
mkdir -p "$WORK" "$DASH/keys" "$DASH/state"
sudo -v
sudo docker compose version
sudo docker network inspect oro-full_data >/dev/null
sudo docker volume inspect oro-full_uploads >/dev/null
curl -fsS http://127.0.0.1:18002/health >/dev/null
# Refuse to silently take over an existing prediction stack in a different directory.
for container in $(sudo docker ps -aq --filter label=com.docker.compose.project=oro-predict); do
    previous="$(sudo docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' "$container")"
    [[ "$previous" == "$PRED" ]] || { echo "Stack oro-predict existant dans $previous : arret sans modification." >&2; exit 1; }
done
if [[ ! -d "$PRED/.git" ]]; then
  git clone https://github.com/christ-ph/ORO_Predict.git "$PRED"
fi
git -C "$PRED" fetch origin
git -C "$PRED" checkout --detach 495b54e0844e8710f1959506e0bb84f5d4cf52e0
cd "$PRED"
bash scripts/init_env.sh
chmod 600 .env
# Christ's native service stack, no synthetic data or fabricated coverage.
sudo docker compose -p oro-predict up -d --build
# The gateway may accept TCP before its HTTP worker is ready.
# Retry resets as well as refused connections, with a bounded wait.
predict_ready=0
for attempt in $(seq 1 30); do
    if curl -fsS --connect-timeout 3 --max-time 5 http://127.0.0.1:8082/api/v1/health/live; then
        predict_ready=1
        echo
        break
    fi
    echo "Passerelle Predict pas encore accessible (essai $attempt/30)." >&2
    sleep 3
done
if [[ "$predict_ready" != 1 ]]; then
    sudo docker compose -p oro-predict ps
    sudo docker compose -p oro-predict logs --tail=60 gateway api
    echo "Echec de la verification Predict; aucun changement du vhost public." >&2
    exit 1
fi
for f in main.py index.html style.css app.js demo.html demo.css demo.js Dockerfile compose.yml .dockerignore; do cp "$HERE/$f" "$DASH/$f"; done
cd "$DASH"
printf 'DASH_UID=%s\nDASH_GID=%s\n' "$(id -u)" "$(id -g)" > .env
python3 - "$PRED/.env" "$DASH" <<'PY'
import pathlib,sys,secrets,hashlib,json
source=pathlib.Path(sys.argv[1]); dash=pathlib.Path(sys.argv[2])
config={}
for line in source.read_text().splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k,v=line.split("=",1)
        config[k.strip()]=v.strip().strip('"').strip("'")
secret=config["JWT_SECRET"]
if len(secret)<32: raise SystemExit("JWT Predict invalide")
(dash/"keys/predict.json").write_text(json.dumps({"secret":secret,"issuer":config.get("JWT_ISSUER","oro"),"audience":config.get("JWT_AUDIENCE","oro-prediction")}))
password=dash/"admin-password.txt"
key=dash/"keys/admin.json"
if password.exists()!=key.exists(): raise SystemExit("Identifiants supervision incomplets, conserver les fichiers et corriger manuellement")
if not password.exists():
    p=secrets.token_urlsafe(18)
    salt=secrets.token_bytes(16)
    password.write_text(p+"\n")
    key.write_text(json.dumps({"salt":salt.hex(),"hash":hashlib.pbkdf2_hmac("sha256",p.encode(),salt,600000).hex()}))
for f in (password,key,dash/"keys/predict.json"):
    f.chmod(0o600)
PY
sudo docker compose -p oro-dashboard up -d --build
# Smoke test: unauthenticated access refused and real authenticated DB state available.
python3 - "$DASH/admin-password.txt" <<'PY'
import base64,json,pathlib,sys,time,urllib.request,urllib.error
url="http://127.0.0.1:18003/dashboard/api/state"
p=pathlib.Path(sys.argv[1]).read_text().strip()
auth="Basic "+base64.b64encode(("admin:"+p).encode()).decode()
for attempt in range(40):
    try:
        try:
            urllib.request.urlopen(url,timeout=5)
            raise SystemExit("ERREUR : acces anonyme autorise")
        except urllib.error.HTTPError as e:
            if e.code!=401: raise
        with urllib.request.urlopen(urllib.request.Request(url,headers={"Authorization":auth}),timeout=65) as response:
            s=json.load(response)
            assert isinstance(s["reports"],list) and isinstance(s["zones"],list) and s["prediction"]["http"]==200,s.get("prediction")
            print("Supervision : donnees MongoDB et service Predict accessibles.")
            break
    except (OSError,AssertionError):
        if attempt==39: raise
        time.sleep(3)
PY
sudo test -f "$SITE"
BACKUP="$SITE.before-dashboard.$(date +%s)"
sudo cp -a "$SITE" "$BACKUP"
sudo python3 - "$SITE" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]); s=p.read_text()
if "location ^~ /dashboard/" in s:
    if "proxy_pass http://127.0.0.1:18003;" not in s: raise SystemExit("Route dashboard existante inattendue")
    raise SystemExit(0)
marker="    location / { return 404; }"
if s.count(marker)!=1 or "18002" not in s: raise SystemExit("Vhost ORO inattendu; aucun changement")
block="""    location = /dashboard { return 308 /dashboard/; }
    location ^~ /dashboard/ {
        limit_req zone=oro_test_api burst=30 nodelay;
        client_max_body_size 64k;
        proxy_pass http://127.0.0.1:18003;
        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Forwarded-Proto https;
        proxy_read_timeout 90s;
    }
"""
p.write_text(s.replace(marker,block+marker))
PY
if ! sudo nginx -t || ! sudo systemctl reload nginx || ! curl -fsS "https://$HOST/api/v1/health" >/dev/null || [[ "$(curl -sS -o /dev/null -w '%{http_code}' "https://$HOST/dashboard/")" != 401 ]]; then
  sudo cp -a "$BACKUP" "$SITE"
  sudo nginx -t && sudo systemctl reload nginx
  echo "Basculement annule; configuration Nginx restauree." >&2
  exit 1
fi
echo "Plateforme : https://$HOST/dashboard/"
echo "Identifiant : admin"
echo "Mot de passe : cat $DASH/admin-password.txt (ne pas partager publiquement)"
echo "Previsions : donnees insuffisantes tant que le contrat amont et la couverture ne sont pas satisfaits."
echo "Retour arriere Nginx : sudo cp '$BACKUP' '$SITE' && sudo nginx -t && sudo systemctl reload nginx"
