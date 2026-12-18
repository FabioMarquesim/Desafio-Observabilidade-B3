import base64
import hashlib
import hmac
import json
import os
import random
#from flask import Flask, jsonify, request
from flask import Flask, Response, jsonify, request # Prometheus
import logging
# Importação das bibliotecas de Trace e Span 
from opentelemetry import trace
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
#importação das bibliotecas de Metricas para Captura do Padrão RED 
import time
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import ConsoleMetricExporter, PeriodicExportingMetricReader
from opentelemetry.exporter.prometheus import PrometheusMetricReader # Prometheus
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest # Prometheus




app = Flask(__name__)

resource = Resource.create({"service.name": "stream-auth-service"}) #Criacao do resource
provider = TracerProvider(resource=resource) # TracerProvider que será registrado em trace.set_tracer_provider(...)
provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter())) # processor do spans
trace.set_tracer_provider(provider)

FlaskInstrumentor().instrument_app(app) #Instrumentado o Flask com FlaskInstrumentor().instrument_app(app) para gerar spans automáticos das requisições HTTP
tracer = trace.get_tracer(__name__)

###########################################
# Estabelecimento de Funções para as métricas
# Antigo metric_reader = PeriodicExportingMetricReader(ConsoleMetricExporter())
metric_reader = PrometheusMetricReader() # Prometheus
meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
metrics.set_meter_provider(meter_provider)

meter = metrics.get_meter(__name__)

# R (Rate) e E (Error): contador de requisições (com atributos de status e resultado)
red_requests_counter = meter.create_counter(
    name="stream_auth_requests_total",
    description="Total de requisicoes de autorizacao (Rate e Errors via atributos)",
    unit="1",
)

# D (Duração): histograma de duração da requisição em segundos
red_duration_histogram = meter.create_histogram(
    name="stream_auth_duration_seconds",
    description="Duracao das requisicoes de autorizacao em segundos",
    unit="s",
)


################################################################


#Abaixo vamos estabelecer o logging formatado em JSON
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for key in ("user_id", "movie_id", "load", "bandwidth_mbps", "resolution"):
            if hasattr(record, key):
                log_data[key] = getattr(record, key)

        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        if ctx and ctx.is_valid:
            log_data["trace_id"] = format(ctx.trace_id, "032x")
            log_data["span_id"] = format(ctx.span_id, "016x")

        return json.dumps(log_data, ensure_ascii=False)


json_formatter = JsonFormatter()

stream_handler = logging.StreamHandler()
stream_handler.setFormatter(json_formatter)

file_handler = logging.FileHandler("activity.log", encoding="utf-8")
file_handler.setFormatter(json_formatter)

logging.basicConfig(
    level=logging.INFO,
    handlers=[stream_handler, file_handler],
)
logger = logging.getLogger(__name__)
########################################################################3


# Chave simulada apenas para gerar um token no formato JWT-like em testes locais
DRM_SECRET = os.getenv("DRM_SECRET", "dev-secret-key")
SERVER_REGION = os.getenv("SERVER_REGION", "sa-east-1")

USERS = {
    "usr_99823": {"active": True, "max_plan": "4K", "default_bandwidth_mbps": 50.0},
    "usr_10001": {"active": True, "max_plan": "1080p", "default_bandwidth_mbps": 20.0},
    "usr_77890": {"active": True, "max_plan": "4K", "default_bandwidth_mbps": 60.0},
    "usr_45012": {"active": True, "max_plan": "1080p", "default_bandwidth_mbps": 60.0},
    "usr_77777": {"active": True, "max_plan": "4K", "default_bandwidth_mbps": 60.0},
    "usr_02112": {"active": True, "max_plan": "4K", "default_bandwidth_mbps": 60.0},
    "usr_56789": {"active": True, "max_plan": "4K", "default_bandwidth_mbps": 60.0},
}

MOVIES = {
    "mov_dune_part2": {"title": "Dune: Part Two", "available": True},
    "mov_interstellar": {"title": "Interstellar", "available": True},
    "mov_matrix": {"title": "Matrix", "available": True},
    "mov_dune_part1": {"title": "Dune: Part One", "available": True}



}

# Mantemos em caixa alta para bater exatamente com "4K"
RESOLUTION_ORDER = ["4K", "1080p", "720p", "480p", "360p"]


def _b64url(data: bytes) -> str:
    """Codifica bytes em Base64 URL-safe sem padding '='."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")


def generate_drm_token(user_id: str, movie_id: str, resolution: str) -> str:
    """Gera um token de autorização de DRM simulado no formato header.payload.signature."""
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url(
        json.dumps(
            {"sub": user_id, "movie": movie_id, "res": resolution, "region": SERVER_REGION},
            separators=(",", ":"),
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode("utf-8")
    signature = _b64url(
        hmac.new(DRM_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    return f"{header}.{payload}.{signature}"


def get_client_bandwidth_mbps() -> float:
    """Obtém a banda simulada via query string ou usa o padrão do usuário."""
    raw = request.args.get("bandwidth_mbps")
    if raw is not None:
        try:
            return max(0.0, float(raw))
        except ValueError:
            return 10.0

    user_id = request.args.get("user_id", "")
    if user_id in USERS:
        return USERS[user_id]["default_bandwidth_mbps"]
    return round(random.uniform(5.0, 60.0), 1)


def get_server_load() -> float:
    """Simula a carga do servidor de 0.0 a 1.0."""
    raw_load = request.args.get("load") or os.getenv("SIMULATED_SERVER_LOAD")
    if raw_load is not None:
        try:
            return min(1.0, max(0.0, float(raw_load)))
        except ValueError:
            pass
    return round(random.uniform(0.1, 0.95), 2)


def validate_user_and_movie(user_id: str, movie_id: str) -> tuple[bool, str | None, dict]:
    """Valida se o usuário existe, está ativo e se o filme está disponível."""
    user = USERS.get(user_id)
    movie = MOVIES.get(movie_id)

    if not user:
        return False, "user_not_found", {}
    if not user["active"]:
        return False, "subscription_inactive", {}
    if not movie or not movie["available"]:
        return False, "movie_unavailable", {}

    return True, None, user


def decide_resolution(max_plan: str, bandwidth_mbps: float, load: float) -> str:
    """Decide a resolução aplicando plano, banda e degradação por carga."""
    if bandwidth_mbps >= 25.0:
        allowed_by_bandwidth = "4K"
    elif bandwidth_mbps >= 8.0:
        allowed_by_bandwidth = "1080p"
    elif bandwidth_mbps >= 5.0:
        allowed_by_bandwidth = "720p"
    else:
        allowed_by_bandwidth = "480p"

    plan_idx = RESOLUTION_ORDER.index(max_plan) if max_plan in RESOLUTION_ORDER else 2
    bw_idx = RESOLUTION_ORDER.index(allowed_by_bandwidth)
    chosen_idx = max(plan_idx, bw_idx)

    # Degradação graciosa sob alta carga do servidor
    if load >= 0.85:
        chosen_idx = max(chosen_idx, RESOLUTION_ORDER.index("720p"))
    elif load >= 0.60:
        chosen_idx = max(chosen_idx, RESOLUTION_ORDER.index("1080p"))

    return RESOLUTION_ORDER[chosen_idx]


def _record_red_metrics(start_time: float, status_code: str, outcome: str, resolution: str | None = None) -> None: # Métricas RED
    duration = time.perf_counter() - start_time # Métricas RED
    attrs = { # Métricas RED
        "method": "GET", # Métricas RED
        "route": "/stream/authorize", # Métricas RED
        "status_code": status_code, #  Métricas RED
        "outcome": outcome, #  Métricas RED
    } #  Métricas RED
    if resolution is not None: #  Métricas RED
        attrs["resolution"] = resolution #  Métricas RED
    red_requests_counter.add(1, attrs) #  Métricas RED
    red_duration_histogram.record(duration, attrs) #  Métricas RED

@app.get("/metrics") # Prometheus
def metrics_endpoint(): # Prometheus
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST) # Prometheus




@app.get("/stream/authorize")
def authorize_stream():
    with tracer.start_as_current_span("authorize_stream") as span:
        start_time = time.perf_counter() # Métricas RED
        user_id = (request.args.get("user_id") or "").strip()
        movie_id = (request.args.get("movie_id") or "").strip()
        span.set_attribute("stream.user_id", user_id or "missing")
        span.set_attribute("stream.movie_id", movie_id or "missing")
        logger.info("Solicitacao de autorizacao recebida user_id=%s movie_id=%s", user_id or None, movie_id or None)

        if not user_id or not movie_id:
            logger.warning(
                "Parametros obrigatorios ausentes",extra={"user_id": user_id or None, "movie_id": movie_id or None},
            )
            _record_red_metrics(start_time, status_code="400", outcome="missing_params") # Métricas RED
            return jsonify({
                "user_id": user_id or None,
                "movie_id": movie_id or None,
                "authorized": False,
                "resolution": None,
                "drm_token": None,
                "server_region": SERVER_REGION,
            }), 400

        is_valid, _, user = validate_user_and_movie(user_id, movie_id)
        if not is_valid:
            logger.warning("Usuario ou filme invalido", extra={"user_id": user_id, "movie_id": movie_id},)
            _record_red_metrics(start_time, status_code="403", outcome="invalid_entity") # Métricas RED
            return jsonify({
                "user_id": user_id,
                "movie_id": movie_id,
                "authorized": False,
                "resolution": None,
                "drm_token": None,
                "server_region": SERVER_REGION,
            }), 403


        load = get_server_load()
        bandwidth_mbps = get_client_bandwidth_mbps()
        resolution = decide_resolution(user["max_plan"], bandwidth_mbps, load)
        drm_token = generate_drm_token(user_id, movie_id, resolution)
        #formatação em JSON dos parametros de usuário
        logger.info(
            "Parametros de usuário",
            extra={
                "user_id": user_id,
                "movie_id": movie_id,
                "load": load,
                "bandwidth_mbps": bandwidth_mbps,
                "resolution": resolution,
            },
        )

        #Condicional adicionada para tratar usuários válidos com filmes válidos que não são duna2
        if is_valid and (movie_id != 'mov_dune_part2'):
            logger.info("Acesso negado por regra de filme",extra={"user_id": user_id, "movie_id": movie_id},)
            _record_red_metrics(start_time, status_code="200", outcome="denied_movie_rule") # Métricas RED
            return jsonify({
                "user_id": user_id,
                "movie_id": movie_id,
                "authorized": False,
                "resolution": None,#
                "drm_token": None,
                "server_region": SERVER_REGION,
            }), 200
        logger.info("Stream autorizado",extra={"user_id": user_id, "movie_id": movie_id, "resolution": resolution},)
        _record_red_metrics(start_time, status_code="200", outcome="authorized", resolution=resolution) # Metricas RED
        return jsonify({
            "user_id": user_id,
            "movie_id": movie_id,
            "authorized": True,
            "resolution": resolution,
            "drm_token": drm_token,
            "server_region": SERVER_REGION,
        }), 200

''' 

if __name__ == "__main__":
    app.run(debug=True, port=5000)
'''
# Configuração para utilizar no Docker
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)