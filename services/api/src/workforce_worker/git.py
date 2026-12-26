"""Run Git without the machine's configuration, credentials or hooks."""

import os
import shutil
import signal
import subprocess
from collections.abc import Mapping
from pathlib import Path

# Everything else, including every secret the worker holds, stays out of Git's environment.
_INHERITED = (
    "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR",
    "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "SSH_AUTH_SOCK",
    "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy",
    "SSL_CERT_FILE", "SSL_CERT_DIR",
)  # fmt: skip

_TOKEN_VARIABLE = "WORKFORCE_GIT_TOKEN"
# Git runs this only when the server at the configured address asks for credentials.
_TOKEN_HELPER = (
    '!f() { test "$1" = get && echo username=x-access-token '
    f'&& echo "password=${_TOKEN_VARIABLE}"; }}; f'
)


class GitError(Exception):
    """A Git failure with a message that is safe to show."""


def run_git(
    *args: str,
    cwd: Path,
    timeout: float,
    protocols: str = "",
    token: str | None = None,
    token_origin: str | None = None,
) -> str:
    """Run one Git command and return its output.

    ``protocols`` lists the transports the command may use (none by default). ``token`` is
    offered only to ``token_origin``, such as ``https://github.com``, and reaches Git through
    its environment: never through arguments, files or the repository's configuration.
    """
    program = shutil.which("git")
    if program is None:
        raise GitError("Git is not installed")

    config = {
        "core.hooksPath": os.devnull,
        "core.fsmonitor": "false",
        "core.symlinks": "false",  # Links are checked out as plain text files.
        "core.longpaths": "true",
        "submodule.recurse": "false",
    }
    env = {name: os.environ[name] for name in _INHERITED if name in os.environ}
    if token is not None:
        if token_origin is None:
            raise ValueError("token_origin is required with a token")
        if any(character in token for character in "\r\n\0"):
            raise GitError("The Git credential contains invalid characters")
        config[f"credential.{token_origin}.helper"] = _TOKEN_HELPER
        env[_TOKEN_VARIABLE] = token
    env |= _config_environment(config)
    env |= {
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": protocols or "none",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_SSH_COMMAND": "ssh -o BatchMode=yes -o StrictHostKeyChecking=yes",
        "LC_ALL": "C",
    }

    process = subprocess.Popen(
        [program, *args],
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=os.name != "nt",
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except BaseException as error:
        _kill_tree(process)
        process.communicate()
        if isinstance(error, subprocess.TimeoutExpired):
            raise GitError(f"Git did not finish within {timeout:g} seconds") from None
        raise
    if process.returncode != 0:
        raise GitError(_safe_message(stderr.decode("utf-8", "replace"), token))
    return stdout.decode("utf-8", "replace").strip()


def _config_environment(config: Mapping[str, str]) -> dict[str, str]:
    env = {"GIT_CONFIG_COUNT": str(len(config))}
    for index, (key, value) in enumerate(config.items()):
        env[f"GIT_CONFIG_KEY_{index}"] = key
        env[f"GIT_CONFIG_VALUE_{index}"] = value
    return env


def _kill_tree(process: subprocess.Popen[bytes]) -> None:
    """Git starts helper processes, so stopping only the parent is not enough."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False
        )
    else:
        os.killpg(process.pid, signal.SIGKILL)


def _safe_message(stderr: str, token: str | None) -> str:
    """Keep Git's own error lines. A server controls part of this text."""
    if token:
        stderr = stderr.replace(token, "[hidden]")
    if "Authentication failed" in stderr or "could not read Username" in stderr:
        return "Access was denied, or the repository does not exist"
    lines = [line for line in stderr.splitlines() if line.startswith(("fatal:", "error:"))]
    message = " ".join(lines or stderr.splitlines()[-1:]) or "Git failed without a message"
    return "".join(c if c.isprintable() else " " for c in message)[:500]
