# System architecture (DEV-005)

Status: draft v0. Items marked **[spike]** are assumptions to prove with the coding-engine spike.

## Components

| Component | Responsibility | Trusted | Must never |
|---|---|---|---|
| Workspace UI (Next.js) | Submit tasks, show progress, collect decisions | Client only | Decide task state |
| API (FastAPI) | Validate requests, own state transitions, record approvals | Yes | Run repository code |
| PostgreSQL | Tasks, events, approvals, audit; also the job queue | Yes | Store secrets in plain text |
| Execution worker (Python) | Claim jobs, run Git, manage containers, collect evidence | Yes | Run repository code in its own process |
| Engine container | Run the coding engine against the workspace | **No** | Receive Git credentials or the real model API key |
| Check container | Install dependencies, run build/tests/lint | **No** | Receive any credential |
| Model gateway | Forward engine requests to the model API, adding the real key | Yes | Forward to any other destination |

The API and worker share one Python codebase (modular monolith) and run as two processes. The worker claims jobs from PostgreSQL with `SELECT ... FOR UPDATE SKIP LOCKED`; no message broker is needed.

## Data flow

```text
UI --> API <--> PostgreSQL <--> Worker --> Git provider (clone, push, PR)
                                  |
                                  +--> Engine container --> Model gateway --> Model API
                                  |        (workspace rw, .git ro)
                                  +--> Check container
                                           (workspace rw, no network during checks)
```

1. The API validates and stores the task.
2. The worker clones the repository and creates the task branch.
3. The engine analyzes and plans with the workspace mounted read-only.
4. The engine edits files with the workspace mounted read-write.
5. The worker computes the diff itself. It does not rely on the engine's account of what changed.
6. The check container runs the project's checks; the worker records exit codes and logs.
7. The worker commits, pushes the task branch, and opens the PR.
8. A human decides. Only then can the worker merge.

## Security decisions

**Containers are the security boundary.** They run as non-root, with dropped capabilities, resource limits, no host mounts beyond the task workspace, and no Docker socket. The engine's own sandbox is an additional layer where it works inside the container **[spike]**.

**The model key stays out of the engine container.** The engine and the commands it runs share a container, so any key there is readable by repository code. The container gets a short-lived, per-task token that is valid only at the gateway. **[spike]** Confirm that Codex can target a custom endpoint with such a token. If it cannot, use a dedicated key with a low spending limit and document the exposure.

**Network is denied by default.**

| Phase | Egress |
|---|---|
| Analysis, planning, execution | Model gateway only |
| Dependency installation | Allowlisted package registries only |
| Checks | None |

Dependency installation runs repository-controlled scripts, so it happens in the check container, which has no credentials.

**Git runs in the worker.** `.git` is mounted read-only in containers. Repository hooks are disabled (`core.hooksPath` points to an empty directory), because a hook would otherwise run as trusted code. Credentials are supplied per operation and never written to `.git/config`. Cloning (REPO-002) also ignores the machine's Git configuration, checks links out as plain files, and skips submodules and Git LFS content.

**Worker access to Docker is equivalent to root on its host.** This is acceptable for local, single-user use. Revisit it before hosting.

## Coding engine

The worker depends on a small `CodingEngine` interface: `start`, `resume`, `cancel`, and an event stream normalized to our own event types. Codex is the first adapter.

Findings from the official documentation, reviewed 2026-12-25:

- The Python SDK (`openai-codex`, Python 3.10+) is described as stable and bundles a pinned CLI runtime. It is the preferred integration.
- `codex exec --json` streams JSON Lines events and is the fallback.
- Sandbox modes are `read-only`, `workspace-write`, and `danger-full-access`. `workspace-write` has network access off by default.
- The Linux sandbox can fail in containers that block the namespace or seccomp operations it needs.
- We found no guidance on hiding the API key from commands the agent runs, hence the gateway.

Sources: [SDK](https://learn.chatgpt.com/docs/codex-sdk), [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode), [approvals and security](https://learn.chatgpt.com/docs/agent-approvals-security), [authentication](https://learn.chatgpt.com/docs/auth).

## Spike: exit criteria

Run Codex in a container against a disposable repository and answer:

1. Does it edit several files and stream events through the Python SDK?
2. Does it work through the gateway without the real key in the container?
3. Does its sandbox work inside our container restrictions?
4. Can a run be cancelled with no processes left behind, and can a session be resumed?

Finalize the task contract and design the database schema (DEV-007) after this.

## Open questions

- Git authentication: fine-grained personal token for local use, or a GitHub App from the start?
- Which base images cover the first supported repositories?
