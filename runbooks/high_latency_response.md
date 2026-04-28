# Runbook: High Latency Response

**Trigger:** p99 inference latency > 300ms (canary auto-rollback threshold)

## Immediate steps (< 5 min)

1. Is this affecting all endpoints or just `/predict`?
2. Check GPU/CPU utilisation — is the server saturated?
3. Check batch size — did the batching window break?

## Diagnosis

```promql
# p99 latency breakdown by stage
histogram_quantile(0.99, rate(rag_retrieval_latency_ms_bucket[5m]))
histogram_quantile(0.99, rate(rag_generation_latency_ms_bucket[5m]))

# Inference queue depth
rag_requests_in_flight

# Batch utilisation
inference_avg_batch_size
```

## Common causes

| Cause | Symptom | Fix |
|-------|---------|-----|
| LLM API slowdown | Generation latency spiked | Switch to fallback model |
| Weaviate slow | Retrieval latency spiked | Check Weaviate cluster health |
| Queue saturation | In-flight requests > 50 | Scale up replicas |
| Cold start | Latency after deploy | Warm up model on startup |
| Batch window too long | High p99 but low p50 | Reduce wait_window_ms |

## Emergency mitigation

```bash
# Scale up replicas immediately
kubectl scale deployment inference-server --replicas=8

# If model is the bottleneck, switch to smaller/faster model
export LLM_MODEL=gpt-4o-mini
kubectl rollout restart deployment inference-server
```

## Recovery verification

Confirm p99 < 300ms for 5 consecutive minutes before closing the incident.
