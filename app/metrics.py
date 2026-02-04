"""
Prometheus metrics for Order Service
"""
from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry
import time
from contextlib import contextmanager

# Create a custom registry for this app
registry = CollectorRegistry()

# 1. Request Counter: track HTTP requests by method, endpoint, and status
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status'],
    registry=registry
)

# 2. Request Latency Histogram: track response time per endpoint
http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency in seconds',
    ['method', 'endpoint'],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=registry
)

# 3. Database Query Timing: track DB operations
db_query_duration_seconds = Histogram(
    'db_query_duration_seconds',
    'Database query execution time in seconds',
    ['operation', 'table'],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5),
    registry=registry
)

# 4. Database Errors Counter
db_errors_total = Counter(
    'db_errors_total',
    'Total database errors',
    ['operation', 'error_type'],
    registry=registry
)

# 5. Cache Operations: track cache hits/misses and timing
cache_operations_total = Counter(
    'cache_operations_total',
    'Total cache operations',
    ['operation', 'result'],  # operation: get/set/delete, result: hit/miss/success
    registry=registry
)

cache_operation_duration_seconds = Histogram(
    'cache_operation_duration_seconds',
    'Cache operation execution time in seconds',
    ['operation'],
    buckets=(0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1),
    registry=registry
)

# 6. Events Published/Consumed Counters
events_published_total = Counter(
    'events_published_total',
    'Total events published to Kafka',
    ['event_type'],
    registry=registry
)

events_consumed_total = Counter(
    'events_consumed_total',
    'Total events consumed from Kafka',
    ['event_type', 'status'],  # status: success/error
    registry=registry
)

# 7. Business Metrics: Orders
orders_created_total = Counter(
    'orders_created_total',
    'Total orders created',
    ['status'],  # status: pending/confirmed/failed
    registry=registry
)

orders_processed_total = Counter(
    'orders_processed_total',
    'Total orders processed',
    ['result'],  # result: success/error
    registry=registry
)

active_orders = Gauge(
    'active_orders',
    'Number of active orders',
    registry=registry
)


# Context managers for easy metric recording
@contextmanager
def track_db_operation(operation: str, table: str):
    """Context manager to track database operation timing"""
    start_time = time.time()
    try:
        yield
        duration = time.time() - start_time
        db_query_duration_seconds.labels(operation=operation, table=table).observe(duration)
    except Exception as e:
        db_errors_total.labels(operation=operation, error_type=type(e).__name__).inc()
        raise


@contextmanager
def track_cache_operation(operation: str):
    """Context manager to track cache operation timing"""
    start_time = time.time()
    try:
        yield
        duration = time.time() - start_time
        cache_operation_duration_seconds.labels(operation=operation).observe(duration)
    except Exception as e:
        cache_operations_total.labels(operation=operation, result='error').inc()
        raise


def record_http_request(method: str, endpoint: str, status: int, duration: float):
    """Record HTTP request metrics"""
    http_requests_total.labels(method=method, endpoint=endpoint, status=status).inc()
    http_request_duration_seconds.labels(method=method, endpoint=endpoint).observe(duration)


def record_event_published(event_type: str):
    """Record event published to Kafka"""
    events_published_total.labels(event_type=event_type).inc()


def record_event_consumed(event_type: str, status: str = 'success'):
    """Record event consumed from Kafka"""
    events_consumed_total.labels(event_type=event_type, status=status).inc()


def record_order_created(status: str = 'pending'):
    """Record order creation"""
    orders_created_total.labels(status=status).inc()


def record_order_processed(result: str = 'success'):
    """Record order processing"""
    orders_processed_total.labels(result=result).inc()


def update_active_orders(count: int):
    """Update active orders gauge"""
    active_orders.set(count)
