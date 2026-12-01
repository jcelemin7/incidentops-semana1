"""Adaptador de terminal: triaje local mediante los casos de uso compartidos."""

import json
from dataclasses import asdict
from datetime import datetime

import typer

from src.application.ports import IncidentAlreadyExistsError
from src.application.services import (
    IncidentNotFoundError,
    IncidentService,
    ValidationError,
)
from src.bootstrap import incident_service_context, triage_service


def create_cli(service: IncidentService | None = None) -> typer.Typer:
    """Compone una CLI; la factory permite aislar errores en las pruebas."""
    application = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False)
    incident_service = triage_service(service)

    @application.callback()
    def main() -> None:
        """Herramientas locales de IncidentOps."""

    @application.command("health")
    def health(
        json_output: bool = typer.Option(True, "--json/--human", help="JSON por defecto."),
    ) -> None:
        try:
            with incident_service_context(service) as use_case:
                available = use_case.check_health()
        except Exception:
            available = False
        output = {"status": "ok", "database": "connected"} if available else {
            "status": "error", "database": "unavailable",
        }
        _emit_lifecycle_result(output, json_output)
        if not available:
            raise typer.Exit(code=1)

    @application.command("triage")
    def triage(
        incident_id: str = typer.Option(..., "--incident-id", help="Identificador del reporte."),
        text: str | None = typer.Option(None, "--text", help="Texto del reporte."),
        stdin: bool = typer.Option(False, "--stdin", help="Leer texto hasta el fin de stdin."),
        json_output: bool = typer.Option(False, "--json", help="Emitir únicamente JSON."),
    ) -> None:
        try:
            if (text is not None) == stdin:
                raise ValidationError([
                    {"field": "source", "message": "Use exactamente una fuente: --text o --stdin."}
                ])
            raw_text = typer.get_text_stream("stdin").read() if stdin else text
            result = incident_service.triage_incident(incident_id, raw_text)
            # El campo legado sigue disponible internamente, pero no es contrato público.
            output = asdict(result)
            output.pop("consistency_ratio", None)
            output["similar_incident_ids"] = list(result.similar_incident_ids)
        except ValidationError as exc:
            typer.echo("; ".join(f"{item['field']}: {item['message']}" for item in exc.details), err=True)
            raise typer.Exit(code=2 if any(item["field"] == "source" for item in exc.details) else 1) from None
        except Exception:
            typer.echo("Error interno del servicio.", err=True)
            raise typer.Exit(code=1) from None

        if json_output:
            # Los escapes JSON preservan Unicode incluso al redirigir la salida
            # desde una terminal Windows con una codificación distinta de UTF-8.
            typer.echo(json.dumps(output))
        else:
            for field, value in output.items():
                typer.echo(f"{field}: {value}")

    @application.command("summary")
    def summary(
        component: str | None = typer.Option(None, "--component", help="Componente exacto opcional."),
        reference_time: str | None = typer.Option(None, "--reference-time", help="Instante ISO 8601; sin zona = Colombia."),
        json_output: bool = typer.Option(False, "--json", help="Emitir únicamente JSON."),
    ) -> None:
        try:
            with incident_service_context(service) as use_case:
                result = use_case.get_active_incidents_summary(component, reference_time)
                output = asdict(result)
                output["reference_time"] = result.reference_time.isoformat()
        except ValidationError as exc:
            typer.echo("; ".join(f"{item['field']}: {item['message']}" for item in exc.details), err=True)
            raise typer.Exit(code=2) from None
        except Exception:
            typer.echo("Error interno del servicio.", err=True)
            raise typer.Exit(code=1) from None
        if json_output:
            typer.echo(json.dumps(output))
        else:
            for field in ("reference_time", "total_active", "breached_count"):
                typer.echo(f"{field}: {output[field]}")
            for item in output["incidents"]:
                typer.echo("---")
                for field, value in item.items():
                    typer.echo(f"{field}: {value}")

    @application.command("create")
    def create(
        title: str | None = typer.Option(None, "--title", help="Título del incidente."),
        text: str | None = typer.Option(None, "--text", help="Reporte que se clasificará."),
        incident_id: str | None = typer.Option(None, "--incident-id"),
        created_at: str | None = typer.Option(None, "--created-at"),
        status: str = typer.Option("OPEN", "--status"),
        resolved_at: str | None = typer.Option(None, "--resolved-at"),
        json_output: bool = typer.Option(True, "--json/--human", help="JSON por defecto."),
    ) -> None:
        try:
            created, resolved = incident_service.validate_create_input(title, text, incident_id, created_at, status, resolved_at)
            with incident_service_context(service) as use_case:
                result = use_case.create_incident(title, text, incident_id, created, status, resolved)
        except ValidationError as exc:
            typer.echo("; ".join(f"{item['field']}: {item['message']}" for item in exc.details), err=True)
            raise typer.Exit(code=1) from None
        except IncidentAlreadyExistsError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from None
        except Exception:
            typer.echo("Error interno del servicio.", err=True)
            raise typer.Exit(code=1) from None
        _emit_lifecycle_result(asdict(result), json_output)

    @application.command("sla")
    def sla(
        incident_id: str | None = typer.Option(None, "--incident-id"),
        reference_time: str | None = typer.Option(None, "--reference-time"),
        json_output: bool = typer.Option(True, "--json/--human", help="JSON por defecto."),
    ) -> None:
        try:
            with incident_service_context(service) as use_case:
                result = use_case.evaluate_incident_sla(incident_id, reference_time)
        except ValidationError as exc:
            typer.echo("; ".join(f"{item['field']}: {item['message']}" for item in exc.details), err=True)
            raise typer.Exit(code=1) from None
        except IncidentNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from None
        except Exception:
            typer.echo("Error interno del servicio.", err=True)
            raise typer.Exit(code=1) from None
        _emit_lifecycle_result(asdict(result), json_output)

    return application


def _emit_lifecycle_result(output: dict, json_output: bool) -> None:
    for field, value in output.items():
        if isinstance(value, datetime):
            output[field] = value.isoformat()
        elif isinstance(value, tuple):
            output[field] = list(value)
    if json_output:
        typer.echo(json.dumps(output))
    else:
        for field, value in output.items():
            typer.echo(f"{field}: {value}")


app = create_cli()

if __name__ == "__main__":
    app()
