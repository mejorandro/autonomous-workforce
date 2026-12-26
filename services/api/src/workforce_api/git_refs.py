"""Validation of Git remote URLs and branch names.

These values are later passed to Git, so anything that could carry a credential, select an
unexpected transport (``ext::``, ``file://``) or be read as a command option is rejected.
"""

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import unquote, urlsplit

GITHUB_HOST = "github.com"

_HOST = re.compile(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?")
_USER = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
_SEGMENT = re.compile(r"([A-Za-z0-9._~+-]|%[0-9A-Fa-f]{2})+")
_SCP = re.compile(r"(?P<user>[^@/:]+)@(?P<host>[^@/:]+):(?P<path>[^/].*)")
_BRANCH_FORBIDDEN = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]|\.\.|@\{|//")


@dataclass(frozen=True)
class GitRemote:
    url: str
    transport: Literal["https", "ssh"]
    host: str
    path: str
    identity: str
    """Same value for every spelling of the same repository, whatever the transport."""

    @property
    def name(self) -> str:
        return unquote(self.path.rsplit("/", 1)[-1]).removesuffix(".git")


def parse_remote(value: str) -> GitRemote:
    """Parse an HTTPS or SSH remote. Error messages never include the value."""
    if not value.isprintable() or " " in value:
        raise ValueError("must not contain spaces or control characters")
    scp = _SCP.fullmatch(value) if "://" not in value else None
    if scp:
        user, host, port, path = scp["user"], scp["host"].lower(), None, scp["path"]
        transport = "ssh"
    else:
        try:
            parts = urlsplit(value)
            port = parts.port
        except ValueError:
            raise ValueError("must be a valid Git URL") from None
        if parts.scheme not in ("https", "ssh"):
            raise ValueError("must be an https:// or SSH URL")
        if parts.password is not None or (parts.scheme == "https" and "@" in parts.netloc):
            raise ValueError("must not contain credentials")
        if "?" in value or "#" in value:
            raise ValueError("must not contain a query or fragment")
        transport, user, host = parts.scheme, parts.username, parts.hostname or ""
        path = parts.path.removeprefix("/")

    path = path.removesuffix("/")
    if not _HOST.fullmatch(host) or (user is not None and not _USER.fullmatch(user)):
        raise ValueError("must be a valid Git URL")
    segments = path.split("/")
    if not all(_is_safe_segment(segment) for segment in segments):
        raise ValueError("must include a valid repository path")
    if host == GITHUB_HOST and len(segments) != 2:
        raise ValueError("must point to a GitHub repository, such as github.com/owner/name")

    authority = f"{user}@{host}" if user else host
    if scp:
        url = f"{authority}:{path}"
    else:
        url = f"{transport}://{authority}{f':{port}' if port else ''}/{path}"

    key = path.removesuffix(".git")
    if host == GITHUB_HOST:
        key = key.lower()  # GitHub ignores case; other hosts may not.
    default_port = {"https": 443, "ssh": 22}[transport]
    suffix = f":{port}" if port and port != default_port else ""
    return GitRemote(url, transport, host, path, f"{host}{suffix}/{key}")


def _is_safe_segment(segment: str) -> bool:
    if not _SEGMENT.fullmatch(segment):
        return False
    decoded = unquote(segment)
    return (
        decoded.isprintable()
        and "/" not in decoded
        and "\\" not in decoded
        and not decoded.startswith("-")
        and decoded not in (".", "..", ".git")
    )


def validate_branch(value: str) -> str:
    """Apply the rules of ``git check-ref-format --branch``."""
    invalid = (
        not value
        or value in ("@", "HEAD")
        or value.startswith(("-", "/"))
        or value.endswith(("/", "."))
        or _BRANCH_FORBIDDEN.search(value)
        or any(part.startswith(".") or part.endswith(".lock") for part in value.split("/"))
    )
    if invalid:
        raise ValueError("must be a valid Git branch name")
    return value
