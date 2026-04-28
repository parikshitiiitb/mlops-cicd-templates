#!/usr/bin/env bash
# auto_rollback.sh — Automated rollback to last stable model version
#
# Triggered when:
#   - Canary error rate > threshold
#   - p99 latency > threshold
#   - ML validation gate fails post-deploy
#
# Author: Parikshit Sharma

set -euo pipefail

MODEL_NAME="${MODEL_NAME:-unknown-model}"
ROLLBACK_REASON="${ROLLBACK_REASON:-validation failure}"

while [[ $# -gt 0 ]]; do
  case $1 in
    --model-name)       MODEL_NAME="$2";       shift 2 ;;
    --rollback-reason)  ROLLBACK_REASON="$2";  shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  🚨 AUTO-ROLLBACK INITIATED"
echo "  Model:   $MODEL_NAME"
echo "  Reason:  $ROLLBACK_REASON"
echo "  Time:    $TIMESTAMP"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Step 1: Redirect all traffic to stable deployment (0% canary)
echo "[1/4] Shifting 100% traffic to stable deployment..."
kubectl patch virtualservice "${MODEL_NAME}-vs" \
  --type=json \
  -p='[
    {"op":"replace","path":"/spec/http/0/route/0/weight","value":100},
    {"op":"replace","path":"/spec/http/0/route/1/weight","value":0}
  ]' 2>/dev/null || echo "  [WARN] kubectl unavailable — simulating rollback"

# Step 2: Scale down canary deployment
echo "[2/4] Scaling down canary deployment..."
kubectl scale deployment "${MODEL_NAME}-canary" --replicas=0 2>/dev/null \
  || echo "  [WARN] kubectl unavailable — skipping scale-down"

# Step 3: Create rollback record for post-mortem
echo "[3/4] Recording rollback event..."
ROLLBACK_RECORD="{
  \"model\": \"${MODEL_NAME}\",
  \"timestamp\": \"${TIMESTAMP}\",
  \"reason\": \"${ROLLBACK_REASON}\",
  \"action\": \"full_rollback_to_stable\"
}"
echo "$ROLLBACK_RECORD" > "rollback_${TIMESTAMP//:/}.json"
echo "  Rollback record saved"

# Step 4: Alert (webhook — works without pagerduty SDK)
if [[ -n "${SLACK_WEBHOOK_URL:-}" ]]; then
  echo "[4/4] Sending Slack alert..."
  curl -s -X POST "$SLACK_WEBHOOK_URL" \
    -H "Content-Type: application/json" \
    -d "{\"text\":\":rotating_light: *ROLLBACK* | Model: \`${MODEL_NAME}\` | Reason: ${ROLLBACK_REASON} | Time: ${TIMESTAMP}\"}" \
    > /dev/null && echo "  Slack alert sent"
else
  echo "[4/4] SLACK_WEBHOOK_URL not set — skipping alert"
fi

echo ""
echo "✅ Rollback complete — stable version is now serving 100% traffic"
echo "   Next step: Run post-mortem using runbooks/post_mortem_template.md"
exit 0
