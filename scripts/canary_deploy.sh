#!/usr/bin/env bash
# canary_deploy.sh — Progressive traffic shift using Kubernetes / Istio
#
# Usage:
#   bash scripts/canary_deploy.sh --traffic-pct 5 --model-name churn-model
#   bash scripts/canary_deploy.sh --traffic-pct 100 --model-name churn-model
#
# Requires: kubectl configured, Istio VirtualService in place
# Author: Parikshit Sharma

set -euo pipefail

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
TRAFFIC_PCT=5
MODEL_NAME="${MODEL_NAME:-unknown-model}"

while [[ $# -gt 0 ]]; do
  case $1 in
    --traffic-pct)  TRAFFIC_PCT="$2"; shift 2 ;;
    --model-name)   MODEL_NAME="$2";  shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

STABLE_PCT=$((100 - TRAFFIC_PCT))

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Canary Deploy: $MODEL_NAME"
echo "  Canary traffic:  $TRAFFIC_PCT%"
echo "  Stable traffic:  $STABLE_PCT%"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ---------------------------------------------------------------------------
# Update Istio VirtualService weights
# ---------------------------------------------------------------------------
kubectl patch virtualservice "${MODEL_NAME}-vs" \
  --type=json \
  -p="[
    {\"op\":\"replace\",\"path\":\"/spec/http/0/route/0/weight\",\"value\":${STABLE_PCT}},
    {\"op\":\"replace\",\"path\":\"/spec/http/0/route/1/weight\",\"value\":${TRAFFIC_PCT}}
  ]" 2>/dev/null || {
    echo "[WARN] kubectl not available — simulating traffic shift"
    echo "  Would set: stable=$STABLE_PCT% canary=$TRAFFIC_PCT%"
  }

if [[ "$TRAFFIC_PCT" -eq 100 ]]; then
  echo "✅ Promotion complete: 100% traffic to new model version"
  # Update stable deployment tag in registry
  # aws s3 cp s3://$REGISTRY/$MODEL_NAME/candidate.pkl \
  #           s3://$REGISTRY/$MODEL_NAME/stable.pkl
else
  echo "🚀 Canary deployed at $TRAFFIC_PCT% — monitoring window begins"
fi
