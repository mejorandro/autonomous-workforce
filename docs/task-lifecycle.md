# Task lifecycle (DEV-003)

Status: draft v0. The API owns this state machine and rejects any transition not listed here.

## States

| State | Meaning | Waits for |
|---|---|---|
| `submitted` | Stored and queued | Worker |
| `preparing_workspace` | Validating access, cloning, creating the task branch | Worker |
| `analyzing` | Inspecting the repository and the request, read-only | Worker |
| `planning` | Producing the implementation plan, read-only | Worker |
| `awaiting_plan_approval` | Plan ready; used only when the task requires it | Human |
| `executing` | Engine is modifying files | Worker |
| `validating` | Running project checks | Worker |
| `delivering` | Committing, pushing, opening or updating the PR | Worker |
| `awaiting_review` | Delivery and evidence ready | Human |
| `merging` | Merging the approved commit | Worker |
| `completed` | Merged, or accepted without a merge | Terminal |
| `rejected` | A human declined the plan or delivery | Terminal |
| `failed` | Could not continue; has a failure reason | Terminal |
| `cancelled` | Stopped by a human | Terminal |

## Transitions

| From | To | Trigger |
|---|---|---|
| `submitted` | `preparing_workspace` | Worker claims the task |
| `preparing_workspace` | `analyzing` | Workspace ready |
| `analyzing` | `planning` | Analysis stored |
| `planning` | `awaiting_plan_approval` | Plan stored, approval required |
| `planning` | `executing` | Plan stored, approval not required |
| `awaiting_plan_approval` | `executing` | Plan approved |
| `awaiting_plan_approval` | `planning` | Changes to the plan requested |
| `awaiting_plan_approval` | `rejected` | Plan rejected |
| `executing` | `validating` | Engine finished with changes |
| `validating` | `executing` | A check failed and repair attempts remain |
| `validating` | `delivering` | Checks finished, or repair attempts exhausted |
| `delivering` | `awaiting_review` | Delivery stored |
| `awaiting_review` | `executing` | Revision requested |
| `awaiting_review` | `merging` | Merge approved |
| `awaiting_review` | `completed` | Accepted without a merge |
| `awaiting_review` | `rejected` | Delivery rejected |
| `merging` | `completed` | Merge confirmed by the provider |
| `merging` | `awaiting_review` | Merge refused: conflict, new commits, or branch rules |

Any non-terminal state can also move to `failed` or `cancelled`.

## Rules

- **Workspace first.** Analysis and planning need the code, so preparation comes before them. This differs from the proposal in `CLAUDE.md`.
- **Failing checks do not hide the work.** When repair attempts run out, the task is delivered with the failures visible and the PR opened as a draft. The default limit is 2 repair attempts.
- **No changes is a failure.** If the engine finishes without a diff, the task fails with `no_changes`.
- **Approval is tied to a commit.** A merge approval stores the commit SHA. If the branch head differs, the merge is refused.
- **Cancellation is a request.** The API records it; the worker stops the containers and then moves the task to `cancelled`. If no worker holds the task, the API cancels it directly.
- **Cancellation during `merging`** takes effect only if the merge has not been sent to the provider.
- **Lost workers.** The worker renews a lease while it works. If the lease expires, the task fails with `interrupted`.
- **Retry creates a new task** linked to the original. Terminal states never reopen.
- **Cleanup** runs after every terminal state. Its outcome is recorded separately and does not change the task state.
- Each transition is stored with its timestamp, actor, and reason.

## Failure reasons

`repository_access`, `workspace_setup`, `engine_error`, `no_changes`, `timeout`, `resource_limit`, `permission_denied`, `delivery_error`, `interrupted`, `internal_error`.
