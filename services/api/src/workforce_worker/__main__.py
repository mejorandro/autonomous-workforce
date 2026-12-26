"""Command line for the worker: python -m workforce_worker clone <repository_id>."""

import argparse
import json
import sys

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from workforce_api.database import build_engine
from workforce_api.repositories import Repository
from workforce_api.settings import Settings, describe_errors
from workforce_worker.git import GitError
from workforce_worker.settings import WorkerSettings, read_git_credential
from workforce_worker.workspaces import Workspace, clone_repository


def clone(repository_id: str, settings: Settings, worker: WorkerSettings) -> Workspace:
    """Clone a registered repository, saving its default branch if it was not known."""
    engine = build_engine(settings)
    try:
        with Session(engine) as session:
            repository = session.get(Repository, repository_id)
            if repository is None:
                raise GitError("Repository not found. List them at GET /api/v1/repositories")
            token = None
            if repository.access_method == "token":
                token = read_git_credential(repository.credential_name)
                if token is None:
                    raise GitError(f"{repository.credential_name} is not set")
            url, branch = repository.url, repository.default_branch
            session.rollback()  # Do not hold a transaction open while cloning.

            workspace = clone_repository(
                url,
                branch=branch,
                token=token,
                workspaces_dir=worker.workspaces_dir,
                timeout=worker.clone_timeout_seconds,
            )
            if branch is None:
                repository.default_branch = workspace.branch
                session.commit()
            return workspace
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="workforce_worker")
    commands = parser.add_subparsers(dest="command", required=True)
    clone_parser = commands.add_parser(
        "clone", help="clone a registered repository into a new workspace"
    )
    clone_parser.add_argument("repository_id")
    args = parser.parse_args(argv)

    try:
        settings = Settings()
        worker = WorkerSettings()
    except ValidationError as error:
        prefix = "WORKFORCE_WORKER_" if error.title == "WorkerSettings" else None
        sys.exit(f"Invalid configuration:\n{describe_errors(error, prefix)}")
    try:
        workspace = clone(args.repository_id, settings, worker)
    except (GitError, OSError) as error:
        sys.exit(f"Clone failed: {error}")
    except SQLAlchemyError:
        sys.exit("Clone failed: the database is unavailable or its migrations are not applied")
    print(
        json.dumps(
            {
                "workspace_id": workspace.id,
                "path": str(workspace.path),
                "branch": workspace.branch,
                "commit": workspace.commit,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
