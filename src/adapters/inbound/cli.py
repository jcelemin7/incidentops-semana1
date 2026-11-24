"""Adaptador de terminal: triaje local mediante los casos de uso compartidos."""

import json
from dataclasses import asdict

import typer

from src.application.services import IncidentService, ValidationError


def create_cli(service: IncidentService | None = None) -> typer.Typer:
    """Compone una CLI; la factory permite aislar errores en las pruebas."""
    application = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False)
    incident_service = service if service is not None else IncidentService()

    @application.callback()
    def main() -> None:
        """Herramientas locales de IncidentOps."""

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
        except ValidationError as exc:
            typer.echo("; ".join(f"{item['field']}: {item['message']}" for item in exc.details), err=True)
            raise typer.Exit(code=2) from None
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

    return application


app = create_cli()

if __name__ == "__main__":
    app()
