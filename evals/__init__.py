"""Herramientas experimentales independientes del runtime de IncidentOps."""

import os
import sys

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")


def configure_console() -> None:
    """Permite Markdown y mensajes del SDK en terminales Windows y redirecciones."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
