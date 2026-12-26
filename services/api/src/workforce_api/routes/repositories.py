"""Register repositories and manage their Git configuration."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from workforce_api.database import SessionDep
from workforce_api.repositories import (
    Repository,
    RepositoryCreate,
    RepositoryRead,
    RepositoryUpdate,
)

router = APIRouter(prefix="/repositories", tags=["repositories"])


def _get_or_404(session: SessionDep, repository_id: str) -> Repository:
    repository = session.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Repository not found")
    return repository


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "The repository is already registered"}},
)
def register_repository(body: RepositoryCreate, session: SessionDep) -> RepositoryRead:
    """Register a repository. This does not contact the Git host or check access."""
    repository = body.to_model()
    session.add(repository)
    try:
        session.commit()
    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) != "23505":  # unique_violation
            raise
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This repository is already registered"
        ) from None
    return RepositoryRead.from_model(repository)


@router.get("")
def list_repositories(session: SessionDep) -> list[RepositoryRead]:
    query = select(Repository).order_by(Repository.name, Repository.id)
    return [RepositoryRead.from_model(repository) for repository in session.scalars(query)]


@router.get("/{repository_id}")
def get_repository(repository_id: str, session: SessionDep) -> RepositoryRead:
    return RepositoryRead.from_model(_get_or_404(session, repository_id))


@router.patch("/{repository_id}")
def update_repository(
    repository_id: str, body: RepositoryUpdate, session: SessionDep
) -> RepositoryRead:
    repository = _get_or_404(session, repository_id)
    try:
        body.apply_to(repository)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    session.commit()
    return RepositoryRead.from_model(repository)
