"""Fixtures de aceptación BDD sin servidor HTTP ni base de datos reales."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from src.adapters.inbound.api.app import create_app
from src.adapters.inbound.cli import create_cli
from src.application.services import IncidentService


@pytest.fixture
def service():
    return IncidentService()


@pytest.fixture
def client(service):
    with TestClient(create_app(service), raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def cli(service):
    return create_cli(service)


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture(scope="session")
def baseline():
    """Resultados capturados del motor original antes de moverlo al dominio."""
    path = Path(__file__).parent / "fixtures" / "triage_baseline.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def report():
    return {
        "incident_id": "INC-1001",
        "raw_text": "Todas las transacciones de pago fallan con HTTP 502.",
    }
