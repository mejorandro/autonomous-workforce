import pytest

from workforce_api.git_refs import parse_remote, validate_branch


@pytest.mark.parametrize(
    ("value", "url", "identity", "name"),
    [
        (
            "https://GitHub.com/Owner/Repo.git/",
            "https://github.com/Owner/Repo.git",
            "github.com/owner/repo",
            "Repo",
        ),
        (
            "git@github.com:Owner/Repo.git",
            "git@github.com:Owner/Repo.git",
            "github.com/owner/repo",
            "Repo",
        ),
        (
            "ssh://git@github.com:22/owner/repo",
            "ssh://git@github.com:22/owner/repo",
            "github.com/owner/repo",
            "repo",
        ),
        (
            "https://git.example.com:8443/Team/sub/App",
            "https://git.example.com:8443/Team/sub/App",
            "git.example.com:8443/Team/sub/App",
            "App",
        ),
        (
            "https://dev.azure.com/org/My%20Project/_git/app",
            "https://dev.azure.com/org/My%20Project/_git/app",
            "dev.azure.com/org/My%20Project/_git/app",
            "app",
        ),
    ],
)
def test_valid_remotes(value, url, identity, name):
    remote = parse_remote(value)

    assert (remote.url, remote.identity, remote.name) == (url, identity, name)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "owner/repo",
        "http://github.com/owner/repo",
        "file:///etc/passwd",
        "C:/repos/app",
        "C:\\repos\\app",
        "ext::sh -c calc",
        "https://hunter2@github.com/owner/repo",
        "https://user:hunter2@github.com/owner/repo",
        "ssh://git:hunter2@github.com/owner/repo",
        "https://github.com/owner/repo?token=hunter2",
        "https://github.com/owner/repo#hunter2",
        "https://github.com/owner",
        "https://github.com/owner/repo/tree/main",
        "https://git.example.com/",
        "https://git.example.com/a/../b",
        "https://git.example.com/a/%2e%2e/b",
        "https://git.example.com/a%0ab",
        "https://git.example.com/a b",
        "https://git.example.com/a\nb",
        "https://git.example.com:port/a",
        "ssh://-oProxyCommand=calc/a",
        "-oProxyCommand=calc@host:a",
        "git@-oProxyCommand=calc:a",
        "git@host.example:-a",
    ],
)
def test_unsafe_remotes_are_rejected_without_showing_them(value):
    with pytest.raises(ValueError, match="^must ") as error:
        parse_remote(value)

    assert "hunter2" not in str(error.value)


@pytest.mark.parametrize("value", ["main", "release/1.x", "feature/añadir", "a-b_c"])
def test_valid_branches(value):
    assert validate_branch(value) == value


@pytest.mark.parametrize(
    "value",
    ["", "-f", "/a", "a/", "a..b", "a b", "a~1", "a:b", "a.lock", "a/.b", "a@{1}", "@", "HEAD"]
    + ["a\\b", "a//b", "a.", "a\n"],
)
def test_invalid_branches(value):
    with pytest.raises(ValueError, match="valid Git branch"):
        validate_branch(value)
