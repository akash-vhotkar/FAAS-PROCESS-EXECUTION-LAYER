from prometheus_client import Histogram, Counter, Info, Gauge
import time
from starlette.middleware.base import BaseHTTPMiddleware


http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint', 'status'],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0)
)

http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

http_request_size_bytes = Histogram(
    'http_request_size_bytes',
    'HTTP request size in bytes',
    ['method', 'endpoint'],
    buckets=(100, 1000, 10000, 100000, 1000000, 10000000)
)

http_response_size_bytes = Histogram(
    'http_response_size_bytes',
    'HTTP response size in bytes',
    ['method', 'endpoint', 'status'],
    buckets=(100, 1000, 10000, 100000, 1000000, 10000000)
)

http_requests_in_progress = Gauge(
    'http_requests_in_progress',
    'Number of HTTP requests in progress',
    ['method', 'endpoint']
)

http_exceptions_total = Counter(
    'http_exceptions_total',
    'Total HTTP exceptions',
    ['method', 'endpoint', 'exception']
)

app_info = Info('app', 'Application information')
app_info.info({
    'name': 'faas-gateway',
    'version': '1.0.0'
})


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        method = request.method
        endpoint = request.url.path

        http_requests_in_progress.labels(method=method, endpoint=endpoint).inc()

        request_size = int(request.headers.get('content-length', 0))
        if request_size > 0:
            http_request_size_bytes.labels(method=method, endpoint=endpoint).observe(request_size)

        start_time = time.time()

        try:
            response = await call_next(request)
            duration = time.time() - start_time
            status = response.status_code

            http_request_duration_seconds.labels(
                method=method,
                endpoint=endpoint,
                status=status
            ).observe(duration)

            http_requests_total.labels(
                method=method,
                endpoint=endpoint,
                status=status
            ).inc()

            response_size = int(response.headers.get('content-length', 0))
            if response_size > 0:
                http_response_size_bytes.labels(
                    method=method,
                    endpoint=endpoint,
                    status=status
                ).observe(response_size)

            return response

        except Exception as e:
            duration = time.time() - start_time

            http_exceptions_total.labels(
                method=method,
                endpoint=endpoint,
                exception=type(e).__name__
            ).inc()

            http_requests_total.labels(
                method=method,
                endpoint=endpoint,
                status=500
            ).inc()

            http_request_duration_seconds.labels(
                method=method,
                endpoint=endpoint,
                status=500
            ).observe(duration)

            raise

        finally:
            http_requests_in_progress.labels(method=method, endpoint=endpoint).dec()


class PrometheusMetrics:
    def __getattr__(self, name):
        return lambda *args, **kwargs: None


prometheus_metrics = PrometheusMetrics()


def setup_metrics(app):
    app.add_middleware(PrometheusMiddleware)
