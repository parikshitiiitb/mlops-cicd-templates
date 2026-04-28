# Runbook: Precision Drop Response

**Trigger:** Precision drops > 5% vs 7-day rolling average in production

## Immediate steps (< 5 min)

1. **Is this a real drop?** Check sample count — alert is unreliable if N < 200.
2. **When did it start?** Check the Grafana precision timeline for exact timestamp.
3. **Was a model deployed recently?** Check GitHub Actions for recent `ml-deploy` runs.

## If a new model was deployed (< 2 hours ago)

```bash
# Rollback immediately
bash scripts/auto_rollback.sh --model-name <model> --rollback-reason "precision_drop_post_deploy"
```

Confirm precision recovers within 10 minutes of rollback. If not, escalate.

## If no recent deployment

1. Check feature drift: `python -m monitor.start --config config/model_config.yaml --once`
2. Check data pipeline: were any upstream tables updated in the last 24h?
3. Check label quality: are ground truth labels arriving on schedule?

## Investigation queries (Prometheus)

```promql
# Precision over last 48h
avg_over_time(ml_model_precision[48h])

# Prediction score distribution shift
histogram_quantile(0.50, rate(ml_prediction_score_bucket[1h]))

# Feature drift PSI
feature_psi_score{model_id="your-model"}
```

## Resolution options

| Cause | Action |
|-------|--------|
| New model regression | Rollback + re-evaluate candidate |
| Feature drift | Fix data pipeline + schedule retrain |
| Label quality | Audit labelling pipeline + retrain |
| Concept drift | Collect recent data + retrain |

## Post-incident

File a post-mortem using `runbooks/post_mortem_template.md` within 24 hours.
