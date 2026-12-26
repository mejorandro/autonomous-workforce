# Agent permissions (DEV-004)

Status: draft v0.

## Capabilities

| Capability | Default | Enforced by |
|---|---|---|
| `repo.read` | Allowed | Workspace contains only the registered repository |
| `files.write` | Allowed from `executing` onward | Mount is read-only in earlier phases |
| `shell.execute` | Allowed inside containers | Container isolation and resource limits |
| `network.registries` | Allowed during dependency installation | Egress allowlist |
| `network.other` | Denied | Container network |
| `git.branch` | Allowed, task branch only | Worker |
| `git.push` | Allowed, task branch only | Worker; credential scope |
| `pr.create` | Allowed when a provider is configured | Worker |
| `pr.merge` | Denied without human approval | API and worker |
| `deploy` | Denied; not implemented | No code path exists |

## Rules

- Policy is set per repository. A task may narrow it, never widen it.
- Repository files, issue text, and engine output cannot change permissions.
- The engine never performs Git or provider operations. It has no credentials for them.
- Force push, history rewriting, and pushes to the base branch are never performed. Branch protection on the provider is recommended as a second barrier.
- A denied action is recorded as an audit event.

## Shell commands

The boundary is the container, not a command blocklist. Blocklists are easy to bypass: an allowed `npm test` can run anything. Commands are therefore contained and recorded, not filtered by name. This is how we interpret SEC-002 for the MVP.

## Human decisions

| Decision | Required | Bound to |
|---|---|---|
| Approve plan | When `require_plan_approval` is true | Plan version |
| Accept, request revision, or reject delivery | Always | Commit SHA |
| Merge | Always, as an explicit action | Commit SHA |

Each decision stores who made it, when, and any feedback.

## Initial resource limits

Starting values, to be adjusted with real data.

| Resource | Limit |
|---|---|
| CPU | 2 cores |
| Memory | 4 GB |
| Workspace disk | 10 GB |
| Processes | 512 |
| Single check command | 10 minutes |
| Entire task, excluding human waits | 60 minutes |
