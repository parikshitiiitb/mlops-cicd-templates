# Runbook: Data Pipeline Failure

**Trigger:** ETL job fails, data quality check fails, or feature store write errors

## Immediate steps (< 5 min)

1. Identify which pipeline stage failed (extract / transform / load)
2. Check if model inference is blocked — if so, serve stale features from cache
3. Estimate data freshness: how old are the current features?

## Triage

```bash
# Check data quality report
python scripts/validate_model.py --thresholds config/validation_thresholds.yaml

# Inspect recent feature store writes
redis-cli KEYS "fs:v1:*" | wc -l
```

## Common failure modes

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| Null values in features | Source schema changed | Update ETL schema mapping |
| Row count drop > 20% | Upstream source issue | Check source system logs |
| Feature store empty | Redis memory exhausted | Increase maxmemory or flush stale keys |
| DynamoDB throttling | Burst write limit hit | Implement exponential backoff in writer |

## Recovery

1. Fix the root cause in the ETL code
2. Backfill the affected time window: re-run the pipeline for the failed period
3. Verify data quality checks pass on backfilled data
4. Unblock model inference

## Prevention

Add the failing data source to the `DataQualityValidator` expectations in `monitor/data_quality.py`.
