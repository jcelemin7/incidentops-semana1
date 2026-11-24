"""Factory REST y composición del caso de uso de triaje."""

import os
from collections.abc import Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.application.services import IncidentService, ValidationError
from src.adapters.inbound.api.schemas import (
    ErrorBody, ErrorResponse, TriageRequest, TriageResponse,
)


def _error_response(status: int, code: str, message: str, details: list) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details))
    return JSONResponse(status_code=status, content=body.model_dump())


def create_app(
    service: IncidentService | None = None,
    cors_origins: Sequence[str] | None = None,
) -> FastAPI:
    """Construye una aplicación sin abrir conexiones ni requerir base de datos."""
    application = FastAPI(title="IncidentOps", debug=False)
    incident_service = service if service is not None else IncidentService()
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

    @application.middleware("http")
    async def unexpected_error(request: Request, call_next):
        # El error se convierte antes de atravesar CORS para que el frontend
        # autorizado también pueda leer las respuestas de fallo.
        try:
            return await call_next(request)
        except Exception:
            return _error_response(500, "INTERNAL_ERROR", "Error interno del servicio.", [])

    @application.post(
        "/triage",
        response_model=TriageResponse,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    def triage(payload: TriageRequest) -> TriageResponse:
        result = incident_service.triage_incident(payload.incident_id, payload.raw_text)
        return TriageResponse.model_validate(result)

    # El último middleware agregado es el más externo.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["POST"],
        allow_headers=["Content-Type"],
    )
    return application
