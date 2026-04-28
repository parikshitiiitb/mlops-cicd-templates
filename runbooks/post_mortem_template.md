# Post-Mortem Template

**Model:** `{model_name}`
**Incident Date:** `{date}`
**Severity:** `{severity}`  — P1 / P2 / P3
**Duration:** `{start_time}` → `{resolution_time}` (`{total_minutes}` minutes)
**Author(s):** `{names}`

---

## Summary

One sentence: what went wrong and what was the user/business impact.

---

## Timeline

| Time (UTC) | Event |
|------------|-------|
| HH:MM | Alert fired: `{alert_name}` |
| HH:MM | On-call acknowledged |
| HH:MM | Root cause identified |
| HH:MM | Rollback initiated |
| HH:MM | Traffic fully restored to stable |
| HH:MM | Incident resolved |

---

## Root Cause

Describe the primary cause. Be specific — avoid vague terms like "human error."

- **What failed:** (e.g., precision dropped 8% on new customer segment)
- **Why it failed:** (e.g., training data did not include Q4 seasonal patterns)
- **Why it wasn't caught earlier:** (e.g., eval set was drawn from same distribution as training)

---

## Contributing Factors

List secondary causes that amplified impact:

1. ...
2. ...

---

## Impact

| Metric | Value |
|--------|-------|
| Affected predictions | `{N}` |
| Estimated revenue impact | `${amount}` |
| User-facing errors | `{N}` |
| MTTR | `{N}` minutes |

---

## Detection

How was the incident detected?

- [ ] Automated alert (Prometheus / Grafana)
- [ ] Canary validation gate
- [ ] Customer complaint
- [ ] Manual observation

Time from deployment to detection: `{N}` minutes

---

## Resolution

Steps taken to resolve:

1. Identified metric regression in Grafana dashboard
2. Ran `auto_rollback.sh` to restore stable model
3. Confirmed error rate returned to baseline
4. Disabled canary deployment

---

## Lessons Learned

### What went well
- ...

### What went poorly
- ...

### Where we got lucky
- ...

---

## Action Items

| Action | Owner | Due Date | Priority |
|--------|-------|----------|----------|
| Add Q4 seasonal data to training set | ML Team | {date} | P1 |
| Expand eval set to cover edge segments | ML Team | {date} | P1 |
| Reduce canary observation window from 15 → 30 min | MLOps | {date} | P2 |
| Add business KPI proxy to validation gate | MLOps | {date} | P2 |

---

## Appendix

Link to:
- Grafana dashboard snapshot
- Model evaluation report
- Rollback logs
- Slack thread
