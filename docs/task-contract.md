# Task contract (DEV-006)

Status: draft v0, to be finalized after the coding-engine spike. Implementation will use Pydantic models; the frontend types will be generated from the OpenAPI schema.

## Repository

Implemented by REPO-001 at `/api/v1/repositories` (register, list, read, and change the configuration). Registration checks the format only; it does not contact the Git host.

```json
{
  "id": "repo_01",
  "name": "app",
  "provider": "github",
  "url": "https://github.com/example/app",
  "default_branch": "main",
  "access": {"method": "token", "credential_name": "GIT_CREDENTIAL_GITHUB"},
  "created_at": "2026-12-25T21:00:00Z",
  "updated_at": "2026-12-25T21:00:00Z"
}
```

- `url` is HTTPS or SSH, without credentials. It cannot change after registration, and the same repository cannot be registered twice, whichever transport is used.
- `provider` is `github` or `other`.
- `default_branch` is `null` until it is set or the first clone reads it from the remote.
- `access.method` is `anonymous` or `token` for HTTPS, and `ssh_agent` for SSH. `credential_name` names a variable that only the worker reads; see [configuration.md](configuration.md). Neither the API nor the database ever holds the token.

## Request

Sent by the client. Only `repository_id` and `objective` are required.

```json
{
  "contract_version": "0.1",
  "repository_id": "repo_01",
  "base_branch": "main",
  "objective": "Change the primary color to forest green across all pages.",
  "category": "feature",
  "acceptance_criteria": ["All pages use the shared theme color"],
  "constraints": ["Do not add dependencies"],
  "require_plan_approval": true,
  "denied_capabilities": []
}
```

- `base_branch` defaults to the repository's default branch.
- `category` is `feature`, `bug_fix`, `refactor`, `test`, or `configuration`. If omitted, analysis sets it.
- `require_plan_approval` defaults to `true` for the MVP.
- `denied_capabilities` uses names from [permissions.md](permissions.md) and can only remove capabilities.

## Task

Returned by the API: the request, plus fields the server controls.

```json
{
  "id": "task_01",
  "contract_version": "0.1",
  "state": "awaiting_review",
  "failure": null,
  "retry_of": null,
  "base_commit": "a1b2c3d",
  "branch": "agent/task_01",
  "created_at": "2026-12-25T21:00:00Z",
  "updated_at": "2026-12-25T21:18:00Z",
  "plan": {
    "version": 1,
    "summary": "Update the shared theme token.",
    "steps": ["Change the primary token", "Replace hard-coded colors"],
    "affected_files": ["src/theme.ts", "src/components/Button.tsx"],
    "assumptions": ["Forest green is #228B22"],
    "checks": ["build", "test"]
  },
  "result": {
    "head_commit": "d4e5f6a",
    "summary": "Primary color now comes from the theme token.",
    "known_limitations": [],
    "changed_files": [
      {"path": "src/theme.ts", "change": "modified", "previous_path": null},
      {"path": "src/components/Button.tsx", "change": "modified", "previous_path": null}
    ],
    "checks": [
      {"name": "build", "command": "npm run build", "status": "passed", "exit_code": 0, "duration_ms": 41200, "reason": null},
      {"name": "test", "command": null, "status": "skipped", "exit_code": null, "duration_ms": null, "reason": "No test script found"}
    ],
    "pull_request": {"url": "https://github.com/example/repo/pull/1", "draft": false}
  }
}
```

- `state` and `failure.reason` use the values in [task-lifecycle.md](task-lifecycle.md). `failure` is `{"reason", "message"}`.
- `change` is `created`, `modified`, `renamed`, or `deleted`.
- Check `status` is `passed`, `failed`, `timed_out`, `error`, or `skipped`. Any status other than `passed` needs a `reason`.
- `pull_request` is `null` when no provider is configured.

`changed_files`, check statuses, and commits come from the worker's own observations. `summary`, `known_limitations`, and `plan` are written by the engine, and the UI must label them as such.

## Decision

```json
{
  "action": "approve_merge",
  "commit": "d4e5f6a",
  "plan_version": null,
  "feedback": null
}
```

| Action | Valid in | Requires |
|---|---|---|
| `approve_plan` | `awaiting_plan_approval` | `plan_version` |
| `revise_plan` | `awaiting_plan_approval` | `plan_version`, `feedback` |
| `reject_plan` | `awaiting_plan_approval` | `plan_version` |
| `approve_merge` | `awaiting_review` | `commit` |
| `accept_without_merge` | `awaiting_review` | `commit` |
| `request_revision` | `awaiting_review` | `commit`, `feedback` |
| `reject_delivery` | `awaiting_review` | `commit` |

A decision with an outdated commit or plan version is rejected with a conflict. The API takes the reviewer from the session, never from the payload.

## Event

Append-only, ordered by `sequence` within a task. Used for live progress and audit.

```json
{
  "task_id": "task_01",
  "sequence": 42,
  "at": "2026-12-25T21:07:12Z",
  "actor": "engine",
  "type": "command.finished",
  "data": {"command": "npm run build", "exit_code": 0}
}
```

- `actor` is `human`, `api`, `worker`, or `engine`.
- Initial types: `state.changed`, `message`, `command.started`, `command.finished`, `file.changed`, `permission.denied`, `decision.recorded`, `cancel.requested`, `error`, `cleanup.finished`.
- Known secrets are redacted before events are stored. Large output is stored separately and referenced.

## Versioning

Adding an optional field raises the minor version. Removing, renaming, or changing the meaning of a field raises the major version.
