"""Factory REST y composición del caso de uso de triaje."""

import os
from collections.abc import Sequence
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.adapters.inbound.api.schemas import (
    CreateIncidentRequest,
    ErrorBody,
    ErrorResponse,
    HealthResponse,
    IncidentCreatedResponse,
    SLAEvaluationResponse,
    SummaryResponse,
    TriageRequest,
    TriageResponse,
)
from src.application.ports import IncidentAlreadyExistsError
from src.application.services import (
    IncidentNotFoundError,
    IncidentService,
    ValidationError,
)
from src.bootstrap import IncidentServiceProvider, triage_service


def _error_response(status: int, code: str, message: str, details: list) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details))
    return JSONResponse(status_code=status, content=body.model_dump())


def create_app(
    service: IncidentService | None = None,
    cors_origins: Sequence[str] | None = None,
) -> FastAPI:
    """Construye una aplicación sin abrir conexiones ni requerir base de datos."""
    services = IncidentServiceProvider(service)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            yield
        finally:
            services.close()

    application = FastAPI(title="IncidentOps", debug=False, lifespan=lifespan)
    incident_service = triage_service(service)
    origins = list(cors_origins) if cors_origins is not None else [
        origin.strip()
        for origin in os.getenv("INCIDENTOPS_CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]
    if any("*" in origin for origin in origins):
        raise ValueError("CORS requiere orígenes explícitos, sin comodines.")

    @application.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(part) for part in error["loc"] if part != "body") or "$",
                "message": error["msg"],
            }
            for error in exc.errors()
        ]
        return _error_response(422, "VALIDATION_ERROR", "Entrada inválida.", details)

    @application.exception_handler(ValidationError)
    async def invalid_input(request: Request, exc: ValidationError) -> JSONResponse:
        return _error_response(422, "VALIDATION_ERROR", str(exc), exc.details)

    @application.exception_handler(IncidentAlreadyExistsError)
    async def identity_conflict(request: Request, exc: IncidentAlreadyExistsError) -> JSONResponse:
        return _error_response(409, "INCIDENT_ALREADY_EXISTS", str(exc), [{"field": "incident_id", "message": str(exc)}])

    @application.exception_handler(IncidentNotFoundError)
    async def not_found(request: Request, exc: IncidentNotFoundError) -> JSONResponse:
        return _error_response(404, "INCIDENT_NOT_FOUND", str(exc), [{"field": "incident_id", "message": str(exc)}])

    @application.middleware("http")
    async def unexpected_error(request: Request, call_next):
        # El error se convierte antes de atravesar CORS para que el frontend
        # autorizado también pueda leer las respuestas de fallo.
        try:
            return await call_next(request)
        except Exception:
            return _error_response(500, "INTERNAL_ERROR", "Error interno del servicio.", [])

    @application.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
    def health() -> JSONResponse:
        available = services.check_health()
        body = HealthResponse(status="ok", database="connected") if available else HealthResponse(
            status="error", database="unavailable",
        )
        return JSONResponse(status_code=200 if available else 503, content=body.model_dump())

    @application.post(
        "/api/v1/incidents/triage",
        response_model=TriageResponse,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    @application.post(
        "/triage",
        response_model=TriageResponse,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def triage(payload: TriageRequest) -> TriageResponse:
        result = incident_service.triage_incident(payload.incident_id, payload.raw_text)
        return TriageResponse.model_validate(result)

    @application.get(
        "/api/v1/incidents/summary",
        response_model=SummaryResponse,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def summary(component: str | None = None, reference_time: str | None = None) -> SummaryResponse:
        result = services.get().get_active_incidents_summary(component, reference_time)
        return SummaryResponse.model_validate(result)

    @application.post(
        "/api/v1/incidents",
        status_code=201,
        response_model=IncidentCreatedResponse,
        responses={422: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def create(payload: CreateIncidentRequest) -> IncidentCreatedResponse:
        values = payload.model_dump()
        values["created_at"], values["resolved_at"] = incident_service.validate_create_input(**values)
        return IncidentCreatedResponse.model_validate(services.get().create_incident(**values))

    @application.get(
        "/api/v1/incidents/{incident_id:path}/sla",
        response_model=SLAEvaluationResponse,
        responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def sla(incident_id: str, reference_time: str | None = None) -> SLAEvaluationResponse:
        return SLAEvaluationResponse.model_validate(services.get().evaluate_incident_sla(incident_id, reference_time))

    # El último middleware agregado es el más externo.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    return application
