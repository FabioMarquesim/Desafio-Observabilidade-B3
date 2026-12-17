from prometheus_client import Counter, Histogram


HTTP_REQUESTS = Counter(
    "mainstage_http_requests_total",
    "Total de requisicoes HTTP da API",
    ["method", "route", "status_code"],
)


HTTP_DURATION = Histogram(
    "mainstage_http_request_duration_seconds",
    "Duracao das requisicoes HTTP em segundos",
    ["method", "route"],
    buckets=(
        0.005,
        0.01,
        0.025,
        0.05,
        0.1,
        0.25,
        0.5,
        0.75,
        1.0,
        2.5,
        5.0,
    ),
)


def record_metrics(
    method: str,
    route: str,
    status_code: int,
    duration_seconds: float,
) -> None:
    HTTP_REQUESTS.labels(
        method=method,
        route=route,
        status_code=str(status_code),
    ).inc()

    HTTP_DURATION.labels(
        method=method,
        route=route,
    ).observe(duration_seconds)