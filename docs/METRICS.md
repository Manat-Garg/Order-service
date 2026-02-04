# Order Service - Metrics Documentation

## Overview
This document describes all metrics exported by the Order Service for monitoring and observability via Prometheus and Grafana.

---

## 1. HTTP Request Metrics

### `http_requests_total` (Counter)
**Description**: Total number of HTTP requests received by the service.

**Labels**:
- `method`: HTTP method (GET, POST, PUT, DELETE, etc.)
- `endpoint`: Request path (e.g., `/orders`, `/health`, `/metrics`)
- `status`: HTTP status code (200, 404, 500, etc.)

**Type**: Counter (monotonically increasing)

**Example Query**:
```promql
sum(rate(http_requests_total[5m])) by (endpoint)  # Requests per second by endpoint
sum(rate(http_requests_total{status=~"5.."}[5m])) # Error rate (5xx)
```

**Threshold Guidelines**:
- Normal request rate: 100-1000 req/s (depends on traffic)
- Error rate (5xx): Should stay < 0.5%

---

### `http_request_duration_seconds` (Histogram)
**Description**: HTTP request latency distribution in seconds.

**Labels**:
- `method`: HTTP method
- `endpoint`: Request path

**Buckets**: 0.01s, 0.05s, 0.1s, 0.25s, 0.5s, 1.0s, 2.5s, 5.0s, 10.0s

**Type**: Histogram (quantile metrics)

**Example Queries**:
```promql
histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (endpoint, le))
histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (endpoint, le))
```

**Threshold Guidelines**:
- p50 (median): < 50ms
- p95: < 200ms
- p99: < 500ms
- p99.9: < 2s

---

## 2. Database Metrics

### `db_query_duration_seconds` (Histogram)
**Description**: Database query execution time in seconds.

**Labels**:
- `operation`: Type of operation (SELECT, INSERT, UPDATE, DELETE)
- `table`: Table name being queried

**Buckets**: 0.001s, 0.005s, 0.01s, 0.025s, 0.05s, 0.1s, 0.25s, 0.5s

**Type**: Histogram

**Example Query**:
```promql
histogram_quantile(0.95, sum(rate(db_query_duration_seconds_bucket[5m])) by (operation, le))
```

**Threshold Guidelines**:
- p50: < 5ms
- p95: < 50ms
- p99: < 200ms

---

### `db_errors_total` (Counter)
**Description**: Total number of database errors encountered.

**Labels**:
- `operation`: Type of operation that failed
- `error_type`: Python exception type (e.g., `OperationalError`, `IntegrityError`)

**Type**: Counter

**Example Query**:
```promql
sum(rate(db_errors_total[5m])) by (error_type)
```

**Threshold Guidelines**:
- Should be close to 0
- Alert if > 1 error/min

---

## 3. Cache Metrics

### `cache_operations_total` (Counter)
**Description**: Total number of cache operations (get, set, delete).

**Labels**:
- `operation`: Type of operation (get, set, delete)
- `result`: Result of operation (hit, miss, success, error)

**Type**: Counter

**Example Queries**:
```promql
cache_operations_total{operation="get", result="hit"}  # Cache hits
cache_operations_total{operation="get", result="miss"} # Cache misses
sum(rate(cache_operations_total{operation="get", result="hit"}[5m])) / sum(rate(cache_operations_total{operation="get"}[5m]))  # Hit ratio
```

**Threshold Guidelines**:
- Cache hit ratio: Should be > 70% for GET operations
- If hit ratio drops below 50%, investigate cache configuration

---

### `cache_operation_duration_seconds` (Histogram)
**Description**: Cache operation execution time in seconds.

**Labels**:
- `operation`: Type of operation (get, set, delete)

**Buckets**: 0.0001s, 0.0005s, 0.001s, 0.005s, 0.01s, 0.05s, 0.1s

**Type**: Histogram

**Example Query**:
```promql
histogram_quantile(0.95, sum(rate(cache_operation_duration_seconds_bucket[5m])) by (operation, le))
```

**Threshold Guidelines**:
- p95: < 10ms
- p99: < 50ms
- If exceeding thresholds, check Redis health

---

## 4. Event Metrics

### `events_published_total` (Counter)
**Description**: Total number of events published to Kafka/message queue.

**Labels**:
- `event_type`: Type of event (e.g., `order.created`, `order.updated`, `order.cancelled`)

**Type**: Counter

**Example Query**:
```promql
sum(rate(events_published_total[5m])) by (event_type)
```

**Threshold Guidelines**:
- Depends on business load
- Monitor for unexpected drops (possible service issues)

---

### `events_consumed_total` (Counter)
**Description**: Total number of events consumed from Kafka/message queue.

**Labels**:
- `event_type`: Type of event
- `status`: Consumption result (success, error)

**Type**: Counter

**Example Query**:
```promql
sum(rate(events_consumed_total{status="error"}[5m])) by (event_type)
```

**Threshold Guidelines**:
- Error rate should be < 1%
- Alert if error rate > 5%

---

## 5. Business Metrics - Orders

### `orders_created_total` (Counter)
**Description**: Total number of orders created.

**Labels**:
- `status`: Initial order status (pending, confirmed, failed)

**Type**: Counter

**Example Query**:
```promql
sum(rate(orders_created_total[5m])) by (status)  # Orders created per second by status
sum(increase(orders_created_total[1h])) # Total orders in last hour
```

**Threshold Guidelines**:
- Monitor for trends (should correlate with business hours)
- Alert if creation rate drops significantly from baseline

---

### `orders_processed_total` (Counter)
**Description**: Total number of orders processed/completed.

**Labels**:
- `result`: Processing result (success, error)

**Type**: Counter

**Example Query**:
```promql
sum(rate(orders_processed_total{result="success"}[5m]))  # Successful orders per second
sum(rate(orders_processed_total{result="error"}[5m]))    # Failed orders per second
```

**Threshold Guidelines**:
- Success rate should be > 99%
- Alert if error rate > 1%

---

### `active_orders` (Gauge)
**Description**: Current number of active orders in the system (not yet completed/cancelled).

**Labels**: None

**Type**: Gauge (can go up or down)

**Population Logic**: Updated after create/update/delete/ship flows by counting orders whose status is one of `pending`, `confirmed`, or `processing`.

**Example Query**:
```promql
active_orders  # Current active order count
```

**Threshold Guidelines**:
- Depends on business model
- Set thresholds based on expected queue size
- Alert if accumulating orders suggest processing bottleneck

---

## Accessing Metrics

### Local Development
1. Start your service: `uvicorn app.main:app --host 0.0.0.0 --port 8100`
2. View metrics: `curl http://localhost:8100/metrics`

### Kubernetes
1. Port-forward to the service:
   ```bash
   kubectl -n orders port-forward svc/order-service-order-service 8100:8100
   ```
2. View metrics: `curl http://localhost:8100/metrics`

### Prometheus Configuration
Add to your `prometheus.yml`:
```yaml
scrape_configs:
  - job_name: 'order-service'
    static_configs:
      - targets: ['localhost:8100']  # or 'order-service-order-service.orders.svc.cluster.local:8100'
    metrics_path: '/metrics'
    scrape_interval: 30s
```

### ServiceMonitor (Kubernetes with Prometheus Operator)
A ServiceMonitor is automatically created at deployment. Ensure your Prometheus instance is configured to watch for ServiceMonitors in the `orders` namespace.

---

## Alert Rules

### Recommended Alerts

**High Error Rate**:
```promql
sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.01
```
Severity: Critical | Duration: 5 minutes

**High Latency (p99)**:
```promql
histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le)) > 0.5
```
Severity: Warning | Duration: 10 minutes

**Database Errors**:
```promql
sum(rate(db_errors_total[5m])) > 1
```
Severity: Warning | Duration: 5 minutes

**Low Cache Hit Ratio**:
```promql
sum(rate(cache_operations_total{operation="get", result="hit"}[5m])) / sum(rate(cache_operations_total{operation="get"}[5m])) < 0.5
```
Severity: Warning | Duration: 15 minutes

**Orders Processing Stuck**:
```promql
increase(orders_processed_total[5m]) == 0 and active_orders > 100
```
Severity: Critical | Duration: 5 minutes

---

## Metrics Export Format

All metrics follow Prometheus text-based format (OpenMetrics). Example:
```
# HELP http_requests_total Total HTTP requests
# TYPE http_requests_total counter
http_requests_total{method="GET",endpoint="/orders",status="200"} 42150
http_requests_total{method="POST",endpoint="/orders",status="201"} 8934
```

---

## Related Resources

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [OpenMetrics Specification](https://openmetrics.io/)
- [Prometheus Python Client](https://github.com/prometheus/client_python)
