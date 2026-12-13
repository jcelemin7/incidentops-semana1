# Repository Guidelines

## Project Structure & Module Organization

IncidentOps uses Python >=3.10 and `uv`. Pure rules, policies and entities live in `src/domain/`; shared use cases and `typing.Protocol` ports live in `src/application/`. REST, CLI and MCP adapters are in `src/adapters/inbound/`; persistence, semantic search, duplicate detection, AI triage and factories live in `src/adapters/outbound/`. `src/bootstrap.py` composes triage without a repository and closes owned resources lazily. Root modules preserve legacy demonstrations. Tests, samples, specifications and decisions live in `tests/`, `data/`, `specs/` and `docs/adr/`.

## Build, Test, and Development Commands

Run from the repository root:

- `uv sync --locked`: install locked dependencies and the editable CLI.
- `uv run pytest -v`: run deterministic acceptance and regression checks.
- `uv run pytest -v --cov=src/domain --cov=src/application --cov-report=term-missing --cov-fail-under=80`: enforce core coverage.
- `uv run ruff check src/ evals/ tests/`: check style and architectural imports.
- `uv run ruff check --select S src/`: check production security findings.
- `uv run uvicorn src.adapters.inbound.api.app:create_app --factory --host 127.0.0.1`: start REST.
- `uv run incidentops triage --incident-id INC-1 --text "Reporte" --json`: classify without persistence.
- `uv run incidentops health`: check actual database access.
- `docker compose config -q`: validate runtime configuration; `docker compose up -d --build` starts API and PostgreSQL with an active engine.

See README.md for `summary`, `create`, `sla`, stdin and readable output.
See `docs/evaluations.md` for the isolated MLflow laboratory in `evals/`;
`docker compose --profile eval up -d db-eval mlflow` starts its services.
Keep experimental SDKs outside production layers and generated reports out of Git.

## Coding Style & Naming Conventions

Use four spaces, `snake_case` functions, `PascalCase` classes, uppercase constants, type annotations and Spanish docstrings. Dependencies point inward: adapters → application → domain. Keep SQL and drivers in outbound adapters. ADR-008 permits lazy MLflow tracing there only when `MLFLOW_TRACING_ENABLED=true`; tracing defaults to false. `INCIDENTOPS_MCP_READONLY=true` blocks MCP writes before resolving services; summary/search outputs mark external content as untrusted. Follow hierarchical Ruff rules; preserve legacy contracts.

ADR-005 permits AI classification through `TriageClassifierPort`; preserve deterministic rules as fallback. Retrieval is optional context, distinct from duplicate verification. Validate before AI or storage; keep triage available without database access.

## Testing Guidelines

Use pytest, Given/When/Then, TestClient, CliRunner and MCP clients in `tests/test_spec_*.py` and `tests/test_week3_mcp_and_dedup_agent.py`. Isolate databases, clocks, credentials and AI doubles; cover interface parity, SLA, identity, semantic verification and fallback. Local tests require neither external AI nor PostgreSQL/Docker. Validate real integration separately. Never regenerate `tests/fixtures/triage_baseline.json` to hide regressions. Triage CLI content errors use exit 1; syntax/source errors use exit 2. CI requires at least 80% core coverage; coverage measures branches as well as statements.

## Commit & Pull Request Guidelines

Use concise Spanish commit subjects describing behavior. PRs explain changes, validation and related specs/ADRs. Keep both constitutions synchronized; new database engines require a prior ADR. Codex workflows and project skills live in `.agents/skills/`. Record technical decisions, results and reproducible evidence in CONTEXT_LOG.md and SDD_LOG.md. Exclude chat transcripts, prompts, attachment references and personal requests from project records.

## Security & Configuration

Keep credentials, environments and local data out of Git. Configure explicit CORS origins through `INCIDENTOPS_CORS_ORIGINS`. DATABASE_URL selects SQLite or PostgreSQL; absence means memory. Use `.env.example` for Compose configuration. Use synthetic incidents.

ADR-009 places security controls in adapters. REST limits ID/title/report to
64/200/4000 characters; CLI/MCP retain shared limits. Configure `INCIDENTOPS_API_KEY`
for shared access; `/health` stays public. Docker runs as appuser; production
excludes MLflow, while the optional tracing target includes the eval group.
