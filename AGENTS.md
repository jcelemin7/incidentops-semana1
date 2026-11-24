# Repository Guidelines

## Project Structure & Module Organization

IncidentOps uses Python >=3.10 and `uv`. Pure rules and entities live in `src/domain/`; shared use cases and `typing.Protocol` ports live in `src/application/`. REST and CLI adapters are in `src/adapters/inbound/`; SQLite/PostgreSQL implementations and selection are in `src/adapters/outbound/`. `src/bootstrap.py` composes and closes owned resources lazily. Root modules preserve legacy demonstrations. Tests, samples, specifications and decisions live in `tests/`, `data/`, `specs/` and `docs/adr/`.

## Build, Test, and Development Commands

Run from the repository root:

- `uv sync --locked`: install locked dependencies and the editable CLI.
- `uv run pytest -v`: run deterministic acceptance and regression checks.
- `uv run ruff check src/`: check style and architectural imports.
- `uv run uvicorn src.adapters.inbound.api.app:create_app --factory --host 127.0.0.1`: start REST.
- `uv run incidentops triage --incident-id INC-1 --text "Reporte" --json`: classify without persistence.
- `uv run incidentops health`: check actual database access.
- `docker compose config -q`: validate runtime configuration; `docker compose up -d --build` starts API and PostgreSQL with an active engine.

See README.md for `summary`, `create`, `sla`, stdin and readable output.

## Coding Style & Naming Conventions

Use four spaces, `snake_case` functions, `PascalCase` classes, uppercase constants, type annotations and Spanish docstrings. Dependencies point inward: adapters → application → domain. Keep SQL and drivers in outbound adapters. Follow hierarchical Ruff rules; preserve legacy contracts.

## Testing Guidelines

Use pytest, Given/When/Then, TestClient and CliRunner in `tests/test_spec_*.py`. Isolate databases and clocks; cover interface parity, SLA boundaries, identity conflicts and recovery. Local tests must work without PostgreSQL or a Docker daemon. Validate real integration separately. Never regenerate `tests/fixtures/triage_baseline.json` to hide regressions. No coverage threshold is configured.

## Commit & Pull Request Guidelines

Use concise Spanish commit subjects describing behavior. PRs explain changes, validation and related specs/ADRs. Keep both constitutions synchronized; new database engines require a prior ADR. Codex workflows and project skills live in `.agents/skills/`. Record actual assisted work and evidence in CONTEXT_LOG.md and SDD_LOG.md.

## Security & Configuration

Keep credentials, environments and local data out of Git. Configure explicit CORS origins through `INCIDENTOPS_CORS_ORIGINS`. DATABASE_URL selects SQLite or PostgreSQL; absence means memory. Use `.env.example` for Compose configuration. Use synthetic incidents.
