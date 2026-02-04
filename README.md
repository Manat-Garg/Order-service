# Order Service (Team 2)

FastAPI service for order management. Provides CRUD endpoints, publishes order events, consumes user events, and caches GET responses using Redis.

Local Rancher Desktop setup (recommended)

Prereqs: `kubectl`, `terraform`, and either `docker` (Rancher Desktop provides docker-compatible CLI) or `nerdctl` available in PATH.

1. Build image and deploy locally (script handles build + terraform):

```bash
chmod +x scripts/run_local.sh
./scripts/run_local.sh
```

The script will:
- Build the `order-service:latest` image locally (docker or nerdctl)
- Run `terraform init` and `terraform apply` in `terraform/` to install Postgres, Redis, Kafka, the order-service Helm chart, Filebeat, kube-prometheus-stack (Prometheus + Grafana), and the Elastic stack (Elasticsearch + Kibana)
- Seed Grafana with the bundled dashboard and wait for the order-service deployment to roll out, then port-forward the service to `http://localhost:8100/health`

Notes:
- The Terraform files assume your Rancher Desktop kubeconfig is at `~/.kube/config`. Adjust `terraform/terraform.tfvars` if needed.
- The Helm charts for Postgres/Redis/Kafka are configured for local/dev use (persistence disabled, small resources).
- If your cluster cannot access the local image, ensure the image built is available to the cluster runtime (Rancher Desktop typically supports the Docker CLI and will make images available).
- Observability components (Prometheus/Grafana/Elasticsearch/Kibana/Filebeat) are provisioned automatically by Terraform with dev-friendly resource profiles. Update `terraform/main.tf` if you need to tune resources or credentials.
- Observability assets live in:
	- Metrics: [app/metrics.py](app/metrics.py), [METRICS.md](METRICS.md), and Grafana dashboard at [grafana-dashboard.json](grafana-dashboard.json)
	- Logging: structured logger setup in [app/logging_utils.py](app/logging_utils.py) with runbook at [LOG_RUNBOOK.md](LOG_RUNBOOK.md)
	- Filebeat/Kibana assets: [logging/filebeat-order-service.yml](logging/filebeat-order-service.yml) and saved searches in [logging/kibana-saved-objects.ndjson](logging/kibana-saved-objects.ndjson)

