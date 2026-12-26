# Configuration and secrets (INF-006)

All configuration comes from environment variables. For local development, each application can also read its own ignored file. Real environment variables take precedence over the file.

## Variables

| Variable | Used by | Secret | Default |
|---|---|---|---|
| `WORKFORCE_API_ENVIRONMENT` | API | No | `development` (or `test`, `production`) |
| `WORKFORCE_API_HOST` | API | No | `127.0.0.1` |
| `WORKFORCE_API_PORT` | API | No | `8000` |
| `WORKFORCE_API_DATABASE_URL` | API, worker, Alembic | **Yes** | Local database without a password; required in production |
| `WORKSPACE_API_URL` | Workspace server | No | `http://127.0.0.1:8000` |
| `WORKFORCE_WORKER_WORKSPACES_DIR` | Worker | No | `.autonomous-workforce/workspaces` in the user's home |
| `WORKFORCE_WORKER_CLONE_TIMEOUT_SECONDS` | Worker | No | `600` |
| `GIT_CREDENTIAL_*` | Worker | **Yes** | None |
| `ANTHROPIC_API_KEY` | Coding engine (not built yet) | **Yes** | None |

| Application | Local file | Example |
|---|---|---|
| `services/api` | `.env` | `.env.example` |
| `apps/workspace` | `.env.local` | `.env.example` |

## Rules

- **Never commit a secret.** Git ignores `.env` files; only `.env.example`, with placeholders, is tracked.
- **Each process gets only its own secrets.** The API must not hold the model key or Git credentials. It refuses to start if its `.env` contains any name it does not know, which also catches typos. Unknown names in the real environment are not checked.
- **Set `WORKFORCE_WORKER_*` and `GIT_CREDENTIAL_*` as environment variables.** The worker does not read them from a file.
- **Set `ANTHROPIC_API_KEY` as an environment variable**, not in a file in this repository.
- **The database stores credential names, never values.** A repository registration refers to a `GIT_CREDENTIAL_*` variable that only the worker will read.
- **Never use the `NEXT_PUBLIC_` prefix for a secret.** Next.js sends those values to the browser.
- **Errors never show values.** Configuration errors name the variable and the problem only.
- **If a secret leaks, replace it at its source.** Deleting it from a file or from Git history is not enough.

A hosted release needs a secret manager. Choosing one is still open.
