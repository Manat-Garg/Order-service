# Order Service Log Runbook

## Overview
Order Service emits JSON-formatted logs to stdout. Each entry contains:
- `timestamp` (UTC ISO8601)
- `level` (INFO/WARNING/ERROR)
- `service` and `environment`
- `message` (event key such as `request.complete` or `order.api.create`)
- `trace_id` (correlation header propagated across services)
- Domain context (`order_id`, `user_id`, `status_code`, `duration_ms`, etc.)

Logs are shipped to an in-cluster Elasticsearch instance (provisioned via Terraform) by Filebeat (`logging/filebeat-order-service.yml`). The recommended index pattern is `logs-order-service-*`.

## How to Find Problems
1. Open Kibana and import `logging/kibana-saved-objects.ndjson` (Stack Management → Saved Objects → Import).
2. Use the saved searches:
   - **Order Service - Errors (Last 1h)** highlights spikes in `level=ERROR` events.
   - **Order Service - Slow Requests** shows latency warnings emitted when requests exceed `SLOW_REQUEST_THRESHOLD_MS`.
   - **Order Service - Trace Lookup** (edit `TRACE_ID_TO_FILTER`) isolates end-to-end activity for a single trace/correlation id.
3. Investigate individual log entries and follow the `trace_id` through downstream services that honor the same header (`X-Request-ID` by default).
4. Pivot to metrics dashboards for latency/error trends when needed (Grafana dashboard packaged with the repo).

## Common Queries
- All logins for specific user: `message: "order.api.create" AND user_id:12345`
- Database failures: `message:"request.exception" OR message:"event.user.consume_failed"`
- Cache hit ratio investigations: `message:"cache.hit"` (add as needed via custom logging if deeper analysis is required).

## Operational Tips
- Ensure pods set `TRACE_HEADER_NAME` environment variable if a non-default correlation header is desired.
- Filebeat config expects container logs under `/var/log/containers/order-service-*.log`; adjust paths if your runtime differs.
- Terraform deploys a single-node Elasticsearch + Kibana stack for local use (no auth/TLS). If you harden the cluster, update the Filebeat helm values (`terraform/main.tf`) and the reference config under `logging/` with the correct credentials and protocol.
- When enabling TLS for Elasticsearch/Kibana, populate `ELASTIC_SSL_VERIFY`, `ELASTIC_HOSTS`, and `KIBANA_HOST` in Filebeat environment.
- For local debugging, run the service and pipe stdout into `jq` for readability: `uvicorn app.main:app --reload | jq '.'`.

## Escalation & Next Steps
- If error rate spikes persist beyond 5 minutes, check related Grafana alerts and coordinate with database/cache owners.
- For cross-service incidents, share the `trace_id` with upstream/downstream teams to correlate their logs and traces.
- Plan to integrate OpenTelemetry exporters once tracing backend is ready; current trace IDs make that migration straightforward.
