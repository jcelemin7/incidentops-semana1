# Repository Guidelines

## Project Structure & Module Organization
IncidentOps is a Python 3.10+ teaching backend managed with `uv`. `src/domain/` owns domain models, deterministic triage, and SLA rules. `src/application/services.py` defines shared use cases and application validation. REST lives in `src/adapters/inbound/api/`; the Typer CLI lives in `src/adapters/inbound/cli.py`. Root-level source modules preserve legacy imports and demonstrations. `incident_repository.py` retains the SQLite exercise; `context_audit.py` measures context tokens. Samples live in `data/`, acceptance tests in `tests/`, specifications in `specs/`, ADRs in `docs/adr/`, and screenshots in `evidencias/`. Record AI-assisted work in `CONTEXT_LOG.md`.

## Build, Test, and Development Commands
Run commands from the repository root:

- `uv sync`: install dependencies from `pyproject.toml` and `uv.lock`.
- `uv run pytest`: run automated acceptance and migration checks.
- `uv run uvicorn src.adapters.inbound.api.app:create_app --factory --host 127.0.0.1`: start local REST.
- `uv run incidentops triage --incident-id INC-1 --text "Reporte" --json`: classify locally without a server or database. Use `--stdin` instead of `--text` for piped input; omit `--json` for readable output.
- `uv run python -m src.triage_rules`: classify the sample incident reports.
- `uv run python -m src.sla_calculator`: run the SLA demonstration.
- `uv run python -m src.incident_repository`: run the SQLite benchmark scenario.
- `uv run python -m src.context_audit --symbol evaluate_sla_status`: compare context collection strategies.
- `uv run python -m src.context_audit --compare-formats`: compare serialization token costs.

The project installs an editable package and the `incidentops` command during `uv sync`.

## Coding Style & Naming Conventions
Use four-space indentation, `snake_case` functions, `PascalCase` classes, constants in `UPPER_SNAKE_CASE`, type annotations, and Spanish docstrings. Dependencies point inward: adapters → application → domain. Keep domain pure; never duplicate rules in adapters. Preserve legacy contracts. No formatter or linter is configured.

## Testing Guidelines
Use `pytest` and Given/When/Then scenarios in `tests/test_spec_001_triage.py`, with `TestClient` and `CliRunner`. Cover all 13 H001 scenarios, interface parity, validation, and infrastructure independence. `tests/fixtures/triage_baseline.json` records pre-migration expectations; do not regenerate it to hide regressions. No coverage threshold is configured.

## Commit & Pull Request Guidelines
The available history contains one descriptive Spanish commit, so no established commit format exists. Use concise, action-oriented subjects identifying the affected behavior. Pull requests should explain the problem, changes, and validation commands; link relevant issues or ADRs. Include screenshots when changing documented evidence. Distinguish proposed ADR behavior from current implementation, and document intentional changes to the repository's pedagogical performance problems.

## Security & Configuration
Keep secrets, local databases, environments, and generated artifacts out of commits. REST is local and unauthenticated. Configure exact frontend origins through comma-separated `INCIDENTOPS_CORS_ORIGINS`; wildcards are rejected. Use synthetic incident data.
