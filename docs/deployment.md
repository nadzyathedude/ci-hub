# Deployment Guide

## Local Development

```bash
# Start infrastructure
docker compose up -d redis qdrant temporal temporal-ui prometheus

# Install in dev mode
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run API
uvicorn ci_hub.api.app:create_app --factory --reload --port 8000

# Access services
# API:         http://localhost:8000
# Temporal UI: http://localhost:8233
# Qdrant:      http://localhost:6333/dashboard
# Prometheus:  http://localhost:9090
```

## Docker Compose (Full Stack)

```bash
cp .env.example .env
# Edit .env with API keys

docker compose up -d
```

## Kubernetes

```bash
# Create namespace
kubectl create namespace ci-hub

# Apply configs
kubectl apply -f infra/k8s/configmap.yaml -n ci-hub
kubectl apply -f infra/k8s/deployment.yaml -n ci-hub
kubectl apply -f infra/k8s/service.yaml -n ci-hub
kubectl apply -f infra/k8s/hpa.yaml -n ci-hub
kubectl apply -f infra/k8s/cronjob.yaml -n ci-hub
```

## Environment Variables

All settings use the `CI_HUB_` prefix. Nested settings use `__` separator.

| Variable | Required | Description |
|---|---|---|
| `CI_HUB_LLM__API_KEY` | Yes | OpenAI/LiteLLM API key |
| `CI_HUB_LLM__MODEL` | No | Model name (default: gpt-4o-mini) |
| `CI_HUB_QDRANT__URL` | No | Qdrant URL (default: http://localhost:6333) |
| `CI_HUB_REDIS__URL` | No | Redis URL (default: redis://localhost:6379/0) |
| `CI_HUB_TEMPORAL__HOST` | No | Temporal host (default: localhost:7233) |
| `CI_HUB_SLACK_WEBHOOK_URL` | No | Slack incoming webhook URL |
| `CI_HUB_TELEGRAM_BOT_TOKEN` | No | Telegram bot token |
| `CI_HUB_TELEGRAM_CHAT_ID` | No | Telegram chat ID for alerts |

## Monitoring

Prometheus scrapes `/metrics` from the API. Key metrics:

- `ci_hub_agent_runs_total` — agent executions by name and status
- `ci_hub_sub_agent_runs_total` — sub-agent executions
- `ci_hub_agent_duration_seconds` — agent latency histogram
- `ci_hub_llm_calls_total` — LLM API call counts
- `ci_hub_llm_latency_seconds` — LLM latency histogram

Import `infra/monitoring/grafana-dashboard.json` into Grafana for pre-built visualizations.
