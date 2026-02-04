# Prometheus Monitoring - Quick Start Guide for All Teams

This is a template for Teams 1, 3, and 4 to add Prometheus monitoring to their services.

## Step 1: Add prometheus-client dependency

**Update `requirements.txt` (or `package.json`, `go.mod`, etc.)**

```
prometheus-client
```

Install:
```bash
pip install prometheus-client  # Python
npm install prom-client         # Node.js
go get github.com/prometheus/client_golang/prometheus  # Go
```

---

## Step 2: Create metrics.py (Python example)

Copy the structure from Order Service: [app/metrics.py](../app/metrics.py)

Adapt the metrics to your service:

```python
from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry

registry = CollectorRegistry()

# Your service-specific metrics
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status'],
    registry=registry
)

# Add 5-7 metrics relevant to your service
```

---

## Step 3: Integrate with Framework

### FastAPI (Python)
Add to your `main.py`:

```python
from fastapi import FastAPI, Request
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response
from .metrics import registry, record_http_request
import time

app = FastAPI()

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    
    record_http_request(
        method=request.method,
        endpoint=request.url.path,
        status=response.status_code,
        duration=duration
    )
    return response
```

### Express (Node.js)
```javascript
const promClient = require('prom-client');

app.get('/metrics', (req, res) => {
  res.set('Content-Type', promClient.register.contentType);
  res.end(promClient.register.metrics());
});
```

### Spring Boot (Java)
```java
@Bean
public MeterRegistry meterRegistry() {
    return new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
}
```

---

## Step 4: Create ServiceMonitor for Kubernetes

**Create `charts/your-service/templates/servicemonitor.yaml`**:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: user-service  # Change to your service name
  namespace: default  # Your namespace
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: user-service
  endpoints:
  - port: http
    path: /metrics
    interval: 30s
```

---

## Step 5: Document Your Metrics

Create `METRICS.md` in your service directory with:

1. Metric name and description
2. Labels (what they represent)
3. Type (Counter, Gauge, Histogram)
4. Threshold guidelines
5. Example PromQL queries
6. Alert rules

Reference: [METRICS.md](../METRICS.md)

---

## Step 6: Create Grafana Dashboard

Option A: **Auto-create from Prometheus**
1. Go to Prometheus UI
2. Query your metrics
3. Click "Create" → "Dashboard"

Option B: **Use provided template**
1. Copy structure from [grafana-dashboard.json](../grafana-dashboard.json)
2. Adapt panel queries to your metrics
3. Import into Grafana

---

## Testing Locally

### View metrics endpoint
```bash
curl http://localhost:8000/metrics
```

### Add to Prometheus
```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'user-service'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/metrics'
    scrape_interval: 30s
```

### Run Prometheus
```bash
docker run -p 9090:9090 -v $(pwd)/prometheus.yml:/etc/prometheus/prometheus.yml prom/prometheus
```

---

## Minimal Metrics (Essential 5)

If time is limited, implement these core metrics:

1. **http_requests_total** - Request counter (method, endpoint, status)
2. **http_request_duration_seconds** - Request latency histogram
3. **{service}_errors_total** - Error counter for your domain
4. **{service}_{operation}_duration_seconds** - Operation timing histogram
5. **{service}_{business_metric}** - One gauge for your key business metric

Example for User Service:
- Users created counter
- Login latency histogram
- User errors counter

Example for Notification Service:
- Notifications sent counter
- Notification delivery latency histogram
- Failed notifications counter

---

## Integration Checklist

- [ ] Prometheus client library added
- [ ] Metrics module created (5-7 metrics)
- [ ] /metrics endpoint exposed and tested
- [ ] ServiceMonitor created (Kubernetes)
- [ ] Prometheus scrape config updated
- [ ] Grafana dashboard created
- [ ] METRICS.md documentation written
- [ ] Sample queries documented
- [ ] Alert rules defined

---

## Prometheus + Grafana Full Stack

For the first time setup:

```bash
# 1. Start Prometheus
docker run -d \
  --name prometheus \
  -p 9090:9090 \
  -v $(pwd)/prometheus.yml:/etc/prometheus/prometheus.yml \
  prom/prometheus

# 2. Start Grafana
docker run -d \
  --name grafana \
  -p 3000:3000 \
  -e GF_SECURITY_ADMIN_PASSWORD=admin \
  grafana/grafana

# 3. Access
# Prometheus: http://localhost:9090
# Grafana: http://localhost:3000 (admin/admin)
```

---

## Common PromQL Queries for Dashboards

```promql
# Request rate
sum(rate(http_requests_total[5m])) by (endpoint)

# Error rate
sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))

# Latency p95
histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))

# Service-specific errors
sum(rate(user_service_errors_total[5m])) by (error_type)
```

---

## Support & Resources

- [Prometheus Docs](https://prometheus.io/docs/)
- [Grafana Docs](https://grafana.com/docs/)
- [Python Prometheus Client](https://github.com/prometheus/client_python)
- [Node.js Prometheus Client](https://github.com/siimon/prom-client)
- [Java Micrometer](https://micrometer.io/)

---

## Questions?

Refer to:
1. Order Service implementation: `/develop/orderService/`
2. METRICS.md documentation
3. MONITORING_SETUP.md for complete details
