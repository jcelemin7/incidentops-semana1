"""Factory REST y composición del caso de uso de triaje."""

import hmac
import os
from collections.abc import Sequence
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Request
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


def _verify_optional_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    """Restringe operaciones si hay clave configurada; nunca refleja su valor."""
    expected = os.getenv("INCIDENTOPS_API_KEY", "")
    if expected and (x_api_key is None or not hmac.compare_digest(x_api_key.encode("utf-8"), expected.encode("utf-8"))):
        raise HTTPException(status_code=401, detail="Acceso no autorizado.")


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

    @application.exception_handler(HTTPException)
    async def denied_request(request: Request, exc: HTTPException) -> JSONResponse:
        return _error_response(exc.status_code, "UNAUTHORIZED", "Acceso no autorizado.", [])

    @application.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception) -> JSONResponse:
        return _error_response(500, "INTERNAL_ERROR", "Error interno inesperado al procesar la solicitud.", [])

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
        except Exception as exc:
            return await internal_error(request, exc)

    @application.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
    def health() -> JSONResponse:
        available = services.check_health()
        body = HealthResponse(status="ok", database="connected") if available else HealthResponse(
            status="error", database="unavailable",
        )
        return JSONResponse(status_code=200 if available else 503, content=body.model_dump())

    @application.post(
        "/api/v1/incidents/triage",
        dependencies=[Depends(_verify_optional_api_key)],
        response_model=TriageResponse,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    @application.post(
        "/triage",
        dependencies=[Depends(_verify_optional_api_key)],
        response_model=TriageResponse,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def triage(payload: TriageRequest) -> TriageResponse:
        result = incident_service.triage_incident(payload.incident_id, payload.raw_text)
        return TriageResponse.model_validate(result)

    @application.get(
        "/api/v1/incidents/summary",
        dependencies=[Depends(_verify_optional_api_key)],
        response_model=SummaryResponse,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def summary(component: str | None = None, reference_time: str | None = None) -> SummaryResponse:
        result = services.get().get_active_incidents_summary(component, reference_time)
        return SummaryResponse.model_validate(result)

    @application.post(
        "/api/v1/incidents",
        dependencies=[Depends(_verify_optional_api_key)],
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
        dependencies=[Depends(_verify_optional_api_key)],
        response_model=SLAEvaluationResponse,
        responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def sla(incident_id: str = Path(max_length=64), reference_time: str | None = None) -> SLAEvaluationResponse:
        return SLAEvaluationResponse.model_validate(services.get().evaluate_incident_sla(incident_id, reference_time))

    # El último middleware agregado es el más externo.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )
    return application
