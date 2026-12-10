#!/usr/bin/env bash
# Перевірка реальних звернень Android-контракту до запущеного OrbitLab API.
# Використання:
#   ORBITLAB_EMAIL=... ORBITLAB_PASSWORD=... ./scripts/verify_api.sh http://127.0.0.1:8000
# Пароль не зберігається у файлі й не друкується; токен у вивід не потрапляє.
set -euo pipefail

BASE_URL="${1:-${ORBITLAB_API_URL:-http://127.0.0.1:8000}}"
EMAIL="${ORBITLAB_EMAIL:?Задайте ORBITLAB_EMAIL}"
PASSWORD="${ORBITLAB_PASSWORD:?Задайте ORBITLAB_PASSWORD}"
EVIDENCE_DIR="$(cd "$(dirname "$0")/.." && pwd)/evidence"
mkdir -p "$EVIDENCE_DIR"
LOG="$EVIDENCE_DIR/api_calls.log"
: > "$LOG"

log() { echo "$@" | tee -a "$LOG"; }
status() { # method path expected body_file [json_data]
  local method="$1" path="$2" expected="$3" body="$4" data="${5:-}"
  local code
  local args=(-sS -o "$body" -w "%{http_code}" -X "$method" -H "Authorization: Bearer $TOKEN")
  if [ -n "$data" ]; then
    args+=(-H "Content-Type: application/json" --data-raw "$data")
  fi
  code=$(curl "${args[@]}" "$BASE_URL$path")
  log "$(printf '%-6s %-52s HTTP %s (очікували %s)' "$method" "$path" "$code" "$expected")"
  if [ "$code" != "$expected" ]; then
    log "  тіло відповіді: $(head -c 300 "$body")"
    exit 1
  fi
}

TOKEN=$(curl -sS -X POST "$BASE_URL/api/auth/token" \
  -d "username=$EMAIL" -d "password=$PASSWORD" \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
log "POST   /api/auth/token                                      HTTP 200 (токен отримано, довжина ${#TOKEN})"

status GET "/api/mockups" 200 /tmp/ol_mockups.json
MOCKUP_ID=$(python3 -c 'import json;print(json.load(open("/tmp/ol_mockups.json"))[0]["id"])')
log "  макетів: $(python3 -c 'import json;print(len(json.load(open("/tmp/ol_mockups.json"))))'), перший id=$MOCKUP_ID"

status GET "/api/mockups/$MOCKUP_ID/channels" 200 /tmp/ol_channels.json
log "  каналів: $(python3 -c 'import json;print(len(json.load(open("/tmp/ol_channels.json"))))')"

status GET "/api/mockups/$MOCKUP_ID/qr.png" 200 /tmp/ol_qr.png
log "  QR PNG: $(wc -c < /tmp/ol_qr.png | tr -d ' ') байт"

status GET "/api/experiments?mockup_id=$MOCKUP_ID" 200 /tmp/ol_experiments.json
EXP_ID=$(python3 -c 'import json;d=json.load(open("/tmp/ol_experiments.json"));print(d[0]["id"] if d else 0)')
log "  серій: $(python3 -c 'import json;print(len(json.load(open("/tmp/ol_experiments.json"))))'), перша id=$EXP_ID"

status GET "/api/analytics/balance?experiment_id=$EXP_ID&period=5min" 200 /tmp/ol_balance.json
log "  точок балансу: $(python3 -c 'import json;print(len(json.load(open("/tmp/ol_balance.json"))["points"]))')"

status GET "/api/analytics/summary?experiment_id=$EXP_ID" 200 /tmp/ol_summary.json
status GET "/api/alerts" 200 /tmp/ol_alerts.json
log "  оповіщень: $(python3 -c 'import json;print(len(json.load(open("/tmp/ol_alerts.json"))))')"

TS=$(python3 -c 'import datetime;print(datetime.datetime.utcnow().isoformat())')
DATA=$(python3 - "$TS" <<'PY'
import json, sys
ts = sys.argv[1]
print(json.dumps({"items": [
    {"current_a": 0.372, "temperature_c": 26.9, "led_load_w": 1.94,
     "measured_at": ts, "is_synthetic": True, "quality_flag": "ok", "source": "android-verify"},
    {"current_a": 0.381, "temperature_c": 27.2, "led_load_w": 2.01,
     "measured_at": ts, "is_synthetic": True, "quality_flag": "ok", "source": "android-verify"},
]}))
PY
)
status POST "/api/experiments/$EXP_ID/measurements/batch" 201 /tmp/ol_batch.json "$DATA"
log "  збережено вимірів: $(python3 -c 'import json;print(len(json.load(open("/tmp/ol_batch.json"))))')"

log "Готово: усі звернення відповіли очікуваними кодами."
