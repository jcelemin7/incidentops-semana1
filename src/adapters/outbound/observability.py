"""Trazabilidad opcional, diferida y tolerante a fallos en infraestructura."""

import json
import logging
import os
from threading import RLock

_lock = RLock()
_destination: tuple[str, str] | None = None
_autolog_enabled = False
_logger = logging.getLogger(__name__)


def is_mlflow_tracing_enabled() -> bool:
    """Lee activación explícita; el runtime predeterminado no depende de MLflow."""
    return os.getenv("MLFLOW_TRACING_ENABLED", "false").strip().lower() in {"true", "1", "yes", "on"}


def configure_mlflow_tracing(tracking_uri: str | None = None, experiment_name: str | None = None) -> bool:
    """Configura un destino explícito e instala autologging una sola vez."""
    global _destination, _autolog_enabled
    if not is_mlflow_tracing_enabled():
        return False
    try:
        import mlflow

        with _lock:
            prior_uri, prior_experiment = _destination or (None, None)
            uri = tracking_uri or prior_uri or os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
            experiment = experiment_name or prior_experiment or os.getenv("MLFLOW_EXPERIMENT_NAME", "incidentops-observability")
            if _destination == (uri, experiment):
                return True
            mlflow.set_tracking_uri(uri)
            mlflow.set_experiment(experiment)
            if not _autolog_enabled:
                mlflow.langchain.autolog(log_traces=True, silent=True)
                _autolog_enabled = True
            _destination = (uri, experiment)
            return True
    except Exception:
        _logger.warning("Trazabilidad opcional no disponible.")
        return False


def record_trace_attributes(attributes: dict) -> None:
    """Adjunta atributos serializables al span activo sin alterar el negocio."""
    if not is_mlflow_tracing_enabled():
        return
    try:
        import mlflow

        span = mlflow.get_current_active_span()
        if span is not None:
            serializable = json.loads(json.dumps(attributes, allow_nan=False))
            span.set_attributes(serializable)
    except Exception:
        return
