import json
import logging
import os
import sys
from datetime import datetime, timezone

from opentelemetry import trace
from opentelemetry.logs import SeverityNumber
from opentelemetry.exporter.otlp.proto.http.log_exporter import (
    OTLPLogExporter,
)
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource


SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "mainstage-api")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        context = trace.get_current_span().get_span_context()

        log_data = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "service": SERVICE_NAME,
            "message": record.getMessage(),
            "method": getattr(record, "method", None),
            "route": getattr(record, "route", None),
            "status_code": getattr(record, "status_code", None),
            "duration_ms": getattr(record, "duration_ms", None),
            "trace_id": (
                format(context.trace_id, "032x")
                if context.is_valid
                else None
            ),
            "span_id": (
                format(context.span_id, "016x")
                if context.is_valid
                else None
            ),
        }

        return json.dumps(log_data, ensure_ascii=False)


class OtelJsonHandler(logging.Handler):
    def __init__(self, otel_logger):
        super().__init__()
        self.otel_logger = otel_logger

    def emit(self, record):
        try:
            severity = SeverityNumber.INFO

            if record.levelno >= logging.ERROR:
                severity = SeverityNumber.ERROR
            elif record.levelno >= logging.WARNING:
                severity = SeverityNumber.WARN

            self.otel_logger.emit(
                body=self.format(record),
                severity_number=severity,
                severity_text=record.levelname,
            )
        except Exception:
            self.handleError(record)


def setup_logging():
    logger = logging.getLogger("mainstage-api")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = JsonFormatter()

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")

    if endpoint:
        resource = Resource.create(
            {
                "service.name": SERVICE_NAME,
                "service.version": "1.0.0",
            }
        )

        provider = LoggerProvider(resource=resource)

        exporter = OTLPLogExporter(
            endpoint=f"{endpoint.rstrip('/')}/v1/logs"
        )

        provider.add_log_record_processor(
            BatchLogRecordProcessor(exporter)
        )

        otel_logger = provider.get_logger("mainstage-api")

        otel_handler = OtelJsonHandler(otel_logger)
        otel_handler.setFormatter(formatter)

        logger.addHandler(otel_handler)

    return logger