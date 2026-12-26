"""Clone a repository into its own new workspace directory."""

import os
import shutil
import stat
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from workforce_api.git_refs import parse_remote, validate_branch
from workforce_worker.git import GitError, run_git


@dataclass(frozen=True)
class Workspace:
    id: str
    path: Path
    branch: str
    commit: str


def clone_repository(
    url: str,
    *,
    branch: str | None,
    token: str | None,
    workspaces_dir: Path,
    timeout: float,
) -> Workspace:
    """Clone one branch of a registered remote. ``branch=None`` uses the remote's default."""
    remote = parse_remote(url)  # Checked again: the database is not proof of validity.
    if branch is not None:
        validate_branch(branch)
    if token is not None and remote.transport != "https":
        raise GitError("Tokens can only be used with HTTPS")
    origin = f"https://{urlsplit(remote.url).netloc}" if token is not None else None
    return _clone(
        remote.url,
        branch=branch,
        token=token,
        token_origin=origin,
        protocols=remote.transport,
        workspaces_dir=workspaces_dir,
        timeout=timeout,
    )


def _clone(
    source: str,
    *,
    branch: str | None,
    token: str | None,
    token_origin: str | None,
    protocols: str,
    workspaces_dir: Path,
    timeout: float,
) -> Workspace:
    deadline = time.monotonic() + timeout
    workspaces_dir.mkdir(parents=True, exist_ok=True)
    workspace_id = f"ws_{uuid4().hex}"
    root = workspaces_dir / workspace_id
    root.mkdir(mode=0o700)  # Fails if it exists: a workspace is never reused.
    path = root / "repo"

    def git(*args: str, **options: str | None) -> str:
        remaining = max(deadline - time.monotonic(), 0.1)
        return run_git(*args, timeout=remaining, **options)

    try:
        run_git(
            "clone",
            "--quiet",
            "--template=",
            "--single-branch",
            "--no-tags",
            "--no-recurse-submodules",
            *(["--branch", branch] if branch else []),
            "--",
            source,
            str(path),
            cwd=root,
            timeout=timeout,
            protocols=protocols,
            token=token,
            token_origin=token_origin,
        )
        return Workspace(workspace_id, path, *_read_head(path, git))
    except BaseException:
        remove_workspace(root)
        raise


def _read_head(path: Path, git: Callable[..., str]) -> tuple[str, str]:
    try:
        commit = git("rev-parse", "--verify", "HEAD^{commit}", cwd=path)
    except GitError:
        raise GitError("The repository has no commits") from None
    try:
        branch = git("symbolic-ref", "--short", "HEAD", cwd=path)
    except GitError:
        raise GitError("The configured branch is a tag, not a branch") from None
    return validate_branch(branch), commit


def remove_workspace(root: Path) -> None:
    """Delete a workspace directory. Git marks its objects read-only, which blocks Windows."""

    def make_writable(function: Callable[[str], object], name: str, _: BaseException) -> None:
        os.chmod(name, stat.S_IWRITE)
        function(name)

    shutil.rmtree(root, onexc=make_writable)
