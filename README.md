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
- `GET /ready` returns 200 when the database accepts queries and 503 when it does not.
- `/docs` and `/openapi.json` describe the API.
- Feature endpoints are under `/api/v1`. The first one is `/api/v1/repositories`, which registers repositories and their Git configuration.
- The API has no authentication. Keep it on `127.0.0.1`.

Settings are environment variables with the `WORKFORCE_API_` prefix. To set them locally, copy the example file and edit it:

```powershell
Copy-Item .env.example .env
```

Replace the example password, or remove the database line to run without one. In that case `/ready` reports 503. All variables and the rules for secrets are in [docs/configuration.md](docs/configuration.md).

### Database

The backend uses PostgreSQL (tested with 17). Data is kept in the PostgreSQL server's own data directory, so it survives restarts of the API and the server.

Create a role and a database once. The first command asks for the new role's password twice, then for the `postgres` password. Adjust the version in the path if needed:

```powershell
& "C:\Program Files\PostgreSQL\17\bin\createuser.exe" -h 127.0.0.1 -U postgres --pwprompt workforce
& "C:\Program Files\PostgreSQL\17\bin\createdb.exe" -h 127.0.0.1 -U postgres --owner workforce workforce
```

Put the password in `WORKFORCE_API_DATABASE_URL` in `services/api/.env`, then manage the schema from `services/api`:

```powershell
uv run alembic upgrade head                                 # apply migrations
uv run alembic revision --autogenerate -m "describe change" # create one from the models
uv run alembic downgrade -1                                 # revert the last one
```

The only table so far is `repositories`; the rest of the schema is defined in DEV-007. Migrations are applied by hand, never when the API starts.

Database tests start a temporary PostgreSQL server from the installed programs and never use your database. They are skipped if PostgreSQL is not installed.

### Cloning a repository

The worker clones a registered repository into a new directory of its own. There is no task queue yet, so start it by hand from `services/api`:

```powershell
uv run python -m workforce_worker clone <repository_id>
```

It prints the workspace path, branch and commit. If no default branch was registered, it saves the one the remote uses. Workspaces go to `.autonomous-workforce\workspaces` in your home directory and are not deleted automatically.

For a private repository registered with the `token` method, set the token for the current PowerShell session. This asks for it without showing it or saving it to the command history:

```powershell
$env:GIT_CREDENTIAL_GITHUB = [System.Net.NetworkCredential]::new("", (Read-Host -AsSecureString "Token")).Password
```

- SSH repositories use your SSH keys. They must work without a passphrase prompt, and the host must already be in `known_hosts`.
- Submodules and Git LFS files are not downloaded.
- A separate directory is not a sandbox. Do not run code from a workspace until container isolation (SEC-001) exists.

## Developer workspace

The Next.js and TypeScript web app lives in `apps/workspace`. It needs Node.js 22.18 or later.

Run these PowerShell commands from `apps/workspace`:

```powershell
npm install          # install dependencies
npm run dev          # start on http://localhost:3000 (Ctrl+C stops it)
npm test             # unit tests
npm run lint         # lint
npm run typecheck    # types
npm run build        # production build
```

The page shows whether the backend is reachable and explains the route a task will follow. Tasks cannot be submitted yet.

The app expects the backend at `http://127.0.0.1:8000`. To use another address, copy the example file and edit it:

```powershell
Copy-Item .env.example .env.local
```
