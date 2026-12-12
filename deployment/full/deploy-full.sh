#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $EUID -ne 0 ]] || { echo "Executer comme lepro, sans sudo devant bash."; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$HOME/oro-full"
mkdir -p "$WORK/sources" "$WORK/keys"
sudo -v
if ! sudo docker compose version >/dev/null 2>&1; then
  sudo apt-get -o DPkg::Lock::Timeout=600 update
  sudo apt-get -o DPkg::Lock::Timeout=600 install -y docker.io docker-compose-v2
  sudo systemctl enable --now docker
fi
clone() {
  local url="$1" dir="$2" sha="$3"
  if [[ ! -d "$dir/.git" ]]; then git clone "$url" "$dir"; fi
  git -C "$dir" fetch origin
  git -C "$dir" checkout --detach "$sha"
}
clone https://github.com/Stevesorel/oro-auth-service.git "$WORK/sources/auth" 6952ea695f97703dca0ccbb5994b50be574dbf1f
clone https://github.com/madariyatigue-source/Micro-service-de-mod-les-de-traitement-de-signalement-photo-localisation.git "$WORK/sources/validation" a2f5545ce4fdd190abfe827fc36b3afcf3f30315
clone https://github.com/christ-ph/ORO_Predict.git "$WORK/sources/predict" 495b54e0844e8710f1959506e0bb84f5d4cf52e0
cp "$HERE/compose.yml" "$HERE/token_bridge.py" "$WORK/"
cd "$WORK"
if [[ ! -s keys/private.pem ]]; then openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out keys/private.pem; fi
openssl pkey -in keys/private.pem -pubout -out keys/public.pem
chmod 600 keys/private.pem keys/public.pem
if [[ ! -f .env ]]; then printf 'INTERNAL_KEY=%s\n' "$(openssl rand -hex 32)" > .env; fi
MODEL="$WORK/sources/validation/models/waste_mobilenetv2_v4.pt"
EXPECTED=5a4e8c3861bdff1723824adbe6f1fdb6de11763dc83cca246188f62d9c85c0bd
if [[ ! -s "$MODEL" ]]; then
  while IFS= read -r -d '' candidate; do
    if printf '%s  %s\n' "$EXPECTED" "$candidate" | sha256sum -c --status; then
      cp "$candidate" "$MODEL"; break
    fi
  done < <(find "$HOME" -type f -name waste_mobilenetv2_v4.pt -print0 2>/dev/null)
fi
export INSTALL_ML=false MODEL_BACKEND=mock VALIDATION_ENABLED=false
if [[ -f "$MODEL" ]] && printf '%s  %s\n' "$EXPECTED" "$MODEL" | sha256sum -c --status; then
  export INSTALL_ML=true MODEL_BACKEND=mobilenet VALIDATION_ENABLED=true
else
  echo "V4 absent ou invalide: reception seule, workers IA/metier et credits desactives."
fi
sudo --preserve-env=INSTALL_ML,MODEL_BACKEND,VALIDATION_ENABLED docker compose -p oro-full up -d --build
for port in 18001 18002; do
  curl --fail --retry 30 --retry-connrefused --retry-delay 2 "http://127.0.0.1:$port/health" > "$WORK/health-$port.json"
done
python3 - "$WORK" <<'PY'
import json, pathlib, sys
p=pathlib.Path(sys.argv[1])
a=json.loads((p/"health-18001.json").read_text())
v=json.loads((p/"health-18002.json").read_text())
assert a["mongodb"] and a["jwt_configured"] and v["mongodb"], (a,v)
print("Auth et Validation: MongoDB disponible et JWT configure.")
PY

# Prediction: native separate stack; private loopback gateway only.
cd "$WORK/sources/predict"
bash scripts/init_env.sh
sudo docker compose -p oro-predict up -d --build
curl --fail --retry 30 --retry-connrefused --retry-delay 3 http://127.0.0.1:8082/api/v1/health/live
echo
# Register the old test email on the real service, using its existing password.
# Keep the former test DB intact; do not claim to migrate its reports.
sudo python3 - <<'PY'
import json, urllib.request, urllib.error, pathlib
p=pathlib.Path("/etc/oro-test/service.env")
if not p.exists():
    raise SystemExit("Ancien compte test introuvable; aucun basculement.")
e=dict(line.strip().split("=",1) for line in p.read_text().splitlines() if "=" in line)
base="http://127.0.0.1:"
def call(port,path,data=None,token=None):
    h={"Content-Type":"application/json"}
    if token: h["Authorization"]="Bearer "+token
    return urllib.request.urlopen(urllib.request.Request(base+str(port)+path, data=None if data is None else json.dumps(data).encode(), headers=h),timeout=20)
cred={"email":e["ORO_TEST_EMAIL"],"password":e["ORO_TEST_PASSWORD"]}
try:
    with call(18001,"/api/v1/auth/register",dict(cred,nom="Test ORO")) as r: pass
except urllib.error.HTTPError as x:
    if x.code != 409: raise
with call(18001,"/api/v1/auth/login",cred) as r:
    u=json.load(r)
with call(18002,"/api/v1/signalements?utilisateur_id="+u["id"],token=u["access_token"]) as r:
    assert isinstance(json.load(r),list)
try:
    call(18002,"/api/v1/signalements?utilisateur_id="+u["id"])
    raise RuntimeError("API non protegee")
except urllib.error.HTTPError as x:
    if x.code not in (401,403): raise
print("Compte de test, JWT interservices et historique: OK")
PY
# Switch only existing known vhost after smoke tests; retain rollback backup.
SITE=/etc/nginx/sites-available/oro-test
sudo test -f "$SITE"
BACKUP="$SITE.before-full.$(date +%s)"
sudo cp -a "$SITE" "$BACKUP"
sudo python3 - "$SITE" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1])
s=p.read_text()
if "location = /api/v1/auth/register" in s and "18002" in s:
    print("Vhost deja integre.")
    raise SystemExit(0)
old="proxy_pass http://127.0.0.1:18000;"
for route,port in [("/api/v1/auth/login",18001),("/api/v1/health",18002),("/api/v1/signalements",18002)]:
    marker="location = "+route+" {"
    start=s.index(marker)
    pos=s.index(old,start)
    end=s.index("}",start)
    if pos>end: raise RuntimeError("Vhost inattendu")
    target="proxy_pass http://127.0.0.1:"+str(port)+(" /health" if False else "")+";"
    if route=="/api/v1/health": target="proxy_pass http://127.0.0.1:18002/health;"
    s=s[:pos]+target+s[pos+len(old):]
extra="""
    location = /api/v1/auth/register {
        limit_req zone=oro_test_login burst=5 nodelay;
        proxy_pass http://127.0.0.1:18001;
    }
    location = /api/v1/auth/me {
        limit_req zone=oro_test_api burst=15 nodelay;
        proxy_pass http://127.0.0.1:18001;
    }
"""
marker="    location / { return 404; }"
if s.count(marker)!=1: raise RuntimeError("Vhost inattendu")
s=s.replace(marker,extra+marker)
s=s.replace("client_max_body_size 6m;","client_max_body_size 11m;")
p.write_text(s)
PY
if ! sudo nginx -t || ! sudo systemctl reload nginx || ! curl -fsS https://master-1.southafricanorth.cloudapp.azure.com/api/v1/health; then
  sudo cp -a "$BACKUP" "$SITE"
  sudo nginx -t && sudo systemctl reload nginx
  echo "Echec du basculement. Ancien vhost restaure." >&2
  exit 1
fi
echo
echo "Basculement effectue. Ancien service/SQLite conserve pour retour arriere."
echo "Validation active: $VALIDATION_ENABLED ; GPS en mode offline."
echo "Prediction demarree en local; flux metier amont pas encore contractuellement raccorde."
echo "Rollback Nginx: sudo cp '$BACKUP' '$SITE' && sudo nginx -t && sudo systemctl reload nginx"
