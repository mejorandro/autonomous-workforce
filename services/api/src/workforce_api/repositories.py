"""Registered repositories: storage model and API schemas."""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import uuid4

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from workforce_api.database import Base
from workforce_api.git_refs import GITHUB_HOST, GitRemote, parse_remote, validate_branch

Provider = Literal["github", "other"]
AccessMethod = Literal["anonymous", "token", "ssh_agent"]


class Repository(Base):
    __tablename__ = "repositories"
    __table_args__ = (
        CheckConstraint("provider IN ('github', 'other')", name="provider"),
        CheckConstraint(
            "access_method IN ('anonymous', 'token', 'ssh_agent')", name="access_method"
        ),
        CheckConstraint(
            "(access_method = 'token') = (credential_name IS NOT NULL)", name="credential_name"
        ),
    )

    id: Mapped[str] = mapped_column(
        String(40), primary_key=True, default=lambda: f"repo_{uuid4().hex}"
    )
    name: Mapped[str] = mapped_column(String(100))
    provider: Mapped[str] = mapped_column(String(20))
    url: Mapped[str] = mapped_column(String(500))
    identity: Mapped[str] = mapped_column(String(500), unique=True)
    default_branch: Mapped[str | None] = mapped_column(String(200))
    access_method: Mapped[str] = mapped_column(String(20))
    credential_name: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


def _validate_url(value: str) -> str:
    return parse_remote(value).url


Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]*$"
    ),
]
Branch = Annotated[str, Field(max_length=200), AfterValidator(validate_branch)]
UtcDatetime = Annotated[datetime, AfterValidator(lambda value: value.astimezone(UTC))]
RemoteUrl = Annotated[str, Field(max_length=500), AfterValidator(_validate_url)]
# The prefix stops a registration from sending an unrelated secret to a Git host.
CredentialName = Annotated[str, Field(max_length=100, pattern=r"^GIT_CREDENTIAL_[A-Z0-9_]+$")]


class Access(BaseModel):
    """How the worker will authenticate. The secret itself is never sent or stored."""

    model_config = ConfigDict(extra="forbid")

    method: AccessMethod
    credential_name: CredentialName | None = Field(
        default=None,
        description="Environment variable that holds the token. Only for the token method.",
        examples=["GIT_CREDENTIAL_GITHUB"],
    )

    @model_validator(mode="after")
    def _token_needs_a_name(self) -> Self:
        if (self.method == "token") != (self.credential_name is not None):
            raise ValueError("credential_name is required for token and not allowed otherwise")
        return self

    def check_transport(self, remote: GitRemote) -> None:
        if (self.method == "ssh_agent") != (remote.transport == "ssh"):
            raise ValueError("SSH URLs use ssh_agent; HTTPS URLs use anonymous or token")


class RepositoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: RemoteUrl = Field(examples=["https://github.com/owner/name"])
    name: Name | None = Field(default=None, description="Defaults to the name in the URL.")
    provider: Provider | None = Field(default=None, description="Defaults to the URL's host.")
    default_branch: Branch | None = Field(
        default=None, description="If omitted, the remote's default branch will be used."
    )
    access: Access | None = Field(
        default=None, description="Defaults to anonymous for HTTPS and ssh_agent for SSH."
    )

    @model_validator(mode="after")
    def _check_combination(self) -> Self:
        remote = parse_remote(self.url)
        if self.access:
            self.access.check_transport(remote)
        if remote.host == GITHUB_HOST and self.provider == "other":
            raise ValueError("github.com repositories use the github provider")
        return self

    def to_model(self) -> Repository:
        remote = parse_remote(self.url)
        method = "ssh_agent" if remote.transport == "ssh" else "anonymous"
        access = self.access or Access(method=method)
        return Repository(
            name=self.name or remote.name[:100],
            provider=self.provider or ("github" if remote.host == GITHUB_HOST else "other"),
            url=remote.url,
            identity=remote.identity,
            default_branch=self.default_branch,
            access_method=access.method,
            credential_name=access.credential_name,
        )


class RepositoryUpdate(BaseModel):
    """Only the fields sent are changed. The URL is fixed: register another repository."""

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    default_branch: Branch | None = None
    access: Access | None = None

    @model_validator(mode="after")
    def _only_the_branch_can_be_cleared(self) -> Self:
        for field in ("name", "access"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

    def apply_to(self, repository: Repository) -> None:
        if self.access is not None:
            self.access.check_transport(parse_remote(repository.url))
            repository.access_method = self.access.method
            repository.credential_name = self.access.credential_name
        if self.name is not None:
            repository.name = self.name
        if "default_branch" in self.model_fields_set:
            repository.default_branch = self.default_branch


class RepositoryRead(BaseModel):
    id: str
    name: str
    provider: Provider
    url: str
    default_branch: str | None
    access: Access
    created_at: UtcDatetime
    updated_at: UtcDatetime

    @classmethod
    def from_model(cls, repository: Repository) -> Self:
        return cls(
            id=repository.id,
            name=repository.name,
            provider=repository.provider,
            url=repository.url,
            default_branch=repository.default_branch,
            access=Access(
                method=repository.access_method, credential_name=repository.credential_name
            ),
            created_at=repository.created_at,
            updated_at=repository.updated_at,
        )
