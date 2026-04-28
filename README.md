# mlops-cicd-templates

> Drop-in CI/CD templates for ML deployments.
> Blue-green rollout · ML validation gates · Automated rollback

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)]()

## The 3-stage deployment gate

```
Stage 1: Software validation
         Unit tests (80% coverage) + linting + type checks
           │
Stage 2: ML validation
         Accuracy vs baseline + adversarial eval + input distribution check
           │
Stage 3: Canary deployment
         5% traffic → 15-min observation → auto-rollback or promote
```

## Usage

```bash
cp -r .github/  your-ml-repo/.github/
cp -r scripts/  your-ml-repo/scripts/
cp -r runbooks/ your-ml-repo/runbooks/
# Set secrets: MODEL_REGISTRY_URL, PROD_KUBECONFIG, SLACK_WEBHOOK_URL
```

---
Parikshit Sharma — [LinkedIn](https://linkedin.com/in/parikshitlitb)
