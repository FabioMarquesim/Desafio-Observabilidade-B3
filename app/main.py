import json
import logging
import random
import time
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST

from opentelemetry import trace, metrics
from opentelemetry.trace import Status, StatusCode
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry._logs import set_logger_provider
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

# 1. Identificação do Serviço no OpenTelemetry
resource = Resource.create({"service.name": "premiere-rush-api"})

# 2. Configuração de Traces (Tempo)
trace_provider = TracerProvider(resource=resource)
trace_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
trace.set_tracer_provider(trace_provider)
tracer = trace.get_tracer(__name__)

# 3. Configuração de Métricas OTLP (Prometheus via OTel Collector)
metric_reader = PeriodicExportingMetricReader(OTLPMetricExporter(), export_interval_millis=5000)
meter_provider = MeterProvider(
    resource=resource,
    metric_readers=[metric_reader],
    views=[
        View(
            instrument_name="api_http_request_duration_seconds",
            aggregation=ExplicitBucketHistogramAggregation(
                boundaries=[0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10]
            ),
        )
    ],
)
metrics.set_meter_provider(meter_provider)
meter = metrics.get_meter(__name__)

otel_req_counter = meter.create_counter("api_http_requests_total", description="Total de requisições HTTP")
otel_req_duration = meter.create_histogram(
    "api_http_request_duration_seconds",
    unit="s",
    description="Duração das requisições HTTP",
)
otel_error_counter = meter.create_counter(
    "api_http_errors_total",
    description="Total de respostas HTTP 5xx",
)
otel_requests_in_progress = meter.create_up_down_counter(
    "api_http_requests_in_progress",
    unit="{request}",
    description="Requisições HTTP atualmente em processamento",
)

# 4. Configuração de Logs Estruturados em JSON com trace_id (Console + Loki)
logger_provider = LoggerProvider(resource=resource)
logger_provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
set_logger_provider(logger_provider)

class JsonFormatter(logging.Formatter):
    def format(self, record):
        span = trace.get_current_span()
        span_context = span.get_span_context()
        trace_id = format(span_context.trace_id, "032x") if span_context.is_valid else "00000000000000000000000000000000"
        span_id = format(span_context.span_id, "016x") if span_context.is_valid else "0000000000000000"

        log_obj = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "message": record.getMessage(),
            "service": "premiere-rush-api",
            "trace_id": trace_id,
            "span_id": span_id,
        }
        return json.dumps(log_obj)

logger = logging.getLogger("api_logger")
logger.setLevel(logging.INFO)

console_handler = logging.StreamHandler()
console_handler.setFormatter(JsonFormatter())
logger.addHandler(console_handler)

otel_log_handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
logger.addHandler(otel_log_handler)

# 5. Métricas RED expostas também na rota /metrics (padrão Prometheus)
PROM_REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total de requisições HTTP",
    ["method", "endpoint", "status_code"]
)
PROM_REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "Duração das requisições HTTP em segundos",
    ["method", "endpoint"]
)
PROM_HTTP_ERRORS = Counter(
    "http_errors",
    "Total de respostas HTTP 5xx",
    ["method", "endpoint", "status_code"]
)
PROM_REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Requisições HTTP atualmente em processamento",
    ["method", "endpoint"]
)

@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    meter_provider.shutdown()
    logger_provider.shutdown()
    trace_provider.shutdown()


app = FastAPI(title="Blockbuster Premiere Rush API", lifespan=lifespan)
FastAPIInstrumentor.instrument_app(app)

@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)

    start_time = time.perf_counter()
    status_code = 500
    request_attributes = {
        "method": request.method,
        "endpoint": request.url.path,
    }
    PROM_REQUESTS_IN_PROGRESS.labels(**request_attributes).inc()
    otel_requests_in_progress.add(1, request_attributes)
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    except Exception:
        raise
    finally:
        duration = time.perf_counter() - start_time
        labels = {**request_attributes, "status_code": str(status_code)}
        PROM_REQUEST_COUNT.labels(**labels).inc()
        PROM_REQUEST_LATENCY.labels(method=request.method, endpoint=request.url.path).observe(duration)

        otel_req_counter.add(1, labels)
        otel_req_duration.record(duration, labels)
        if status_code >= 500:
            PROM_HTTP_ERRORS.labels(**labels).inc()
            otel_error_counter.add(1, labels)

        PROM_REQUESTS_IN_PROGRESS.labels(**request_attributes).dec()
        otel_requests_in_progress.add(-1, request_attributes)

@app.get("/metrics")
def get_metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/stream/authorize")
def authorize_stream(user_id: str = "usr_99823", movie_id: str = "mov_dune_part2"):
    with tracer.start_as_current_span("validate_user_and_bandwidth") as span:
        span.set_attribute("user.id", user_id)
        span.set_attribute("movie.id", movie_id)

        # Simula latência de validação externa (10ms a 400ms)
        simulated_latency = random.uniform(0.01, 0.4)
        time.sleep(simulated_latency)

        # Simula 10% de falha na API externa (Resiliência: HTTP 503 sem crash)
        if random.random() < 0.10:
            logger.error(f"Falha ao consultar serviço externo de DRM para user_id={user_id}")
            error = HTTPException(
                status_code=503,
                detail="Serviço de validação temporariamente indisponível."
            )
            span.record_exception(error)
            span.set_status(Status(StatusCode.ERROR, description=error.detail))
            raise error

        # Degradação graciosa conforme carga/latência
        if simulated_latency < 0.15:
            resolution = "4K"
        elif simulated_latency < 0.30:
            resolution = "1080p"
        else:
            resolution = "720p"

        span.set_attribute("stream.resolution", resolution)
        logger.info(
            f"Stream autorizado: user_id={user_id}, movie_id={movie_id}, "
            f"resolution={resolution}, latency={simulated_latency:.3f}s"
        )

        return {
            "user_id": user_id,
            "movie_id": movie_id,
            "authorized": True,
            "resolution": resolution,
            "drm_token": f"eyJhbGciOiJIUzI1NiIsInR5c.{uuid.uuid4().hex}",
            "server_region": "sa-east-1"
        }
