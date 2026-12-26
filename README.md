# autonomous-workforce

A repository-independent platform for coordinating AI agents that do real software work. See [CLAUDE.md](CLAUDE.md) for the product context and [BACKLOG.md](BACKLOG.md) for the plan.

## Backend API

The FastAPI backend lives in `services/api`. It needs [uv](https://docs.astral.sh/uv/), which also provides the pinned Python version (3.12).

Run these PowerShell commands from `services/api`:

```powershell
uv sync                          # install dependencies
uv run python -m workforce_api   # start on http://127.0.0.1:8000 (Ctrl+C stops it)
uv run pytest                    # tests
uv run ruff check .              # lint
uv run ruff format --check .     # formatting
```

- `GET /health` is a liveness check only; it does not check any dependency.
- `/docs` and `/openapi.json` describe the API.
- Feature endpoints belong under `/api/v1`. There are none yet.

Settings are environment variables with the `WORKFORCE_API_` prefix. The defaults work without configuration. To change them locally, copy the example file and edit it:

```powershell
Copy-Item .env.example .env
```
