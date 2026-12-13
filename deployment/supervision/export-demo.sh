#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
DASH="$HOME/oro-supervision/dashboard"
[[ -d "$DASH/state" ]] || { echo "Dashboard non installé" >&2; exit 1; }
cd "$HOME/oro-predict-demo"
# Read ONLY the isolated demo PostgreSQL. No secrets, citizen IDs, or real MongoDB data.
TMP="$(mktemp "$DASH/state/demo-predictions.XXXXXX")"
trap 'rm -f "$TMP"' EXIT
sudo docker compose -p oro-predict-demo exec -T db psql -X -U oro -d oro -At -v ON_ERROR_STOP=1 -c "
SELECT json_build_object(
 'exported_at',now(),
 'predictions',COALESCE((SELECT json_agg(p.payload::jsonb ORDER BY p.horizon,p.priority DESC,p.zone_id)
 FROM predictions p JOIN active_model a ON p.version=a.version
 WHERE p.zone_id ~ '^demo-zone-[1-5]$'
 AND p.as_of=(SELECT max(q.as_of) FROM predictions q WHERE q.version=p.version AND q.horizon=p.horizon AND q.zone_id ~ '^demo-zone-[1-5]$')),'[]'::json));" > "$TMP"
python3 - "$TMP" <<'PY'
import json,sys
data=json.load(open(sys.argv[1]))
p=data["predictions"]
if not p: raise SystemExit("Aucune prevision demo du modele actif : executer d'abord predict.")
assert all(x["zone_id"] in [f"demo-zone-{i}" for i in range(1,6)] and x["horizon_h"] in (24,72) for x in p)
print("Export de",len(p),"previsions experimentales.")
PY
mv "$TMP" "$DASH/state/demo-predictions.json"
echo "Export disponible dans le dashboard, sans modification des données réelles."
