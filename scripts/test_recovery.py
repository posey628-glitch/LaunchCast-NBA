"""Exercise recovery against a temporary, local-only Git remote."""
import os
from pathlib import Path
import subprocess

import pytest


@pytest.mark.parametrize("advanced", [False, True])
def test_restore(tmp_path, advanced):
    script = Path(__file__).with_name("restore_application.sh").resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=tmp_path, env=env, text=True).strip()

    remote = tmp_path / "remote.git"
    git("init", "-q", "--bare", "-b", "main", str(remote))
    work = tmp_path / "work"
    git("init", "-q", "-b", "main", str(work))

    def local(*args):
        return git("-C", str(work), *args)

    local("remote", "add", "origin", str(remote))
    local("config", "user.email", "test@example.invalid")
    local("config", "user.name", "Test")

    def save(label):
        local("add", ".")
        local("commit", "-qm", label)
        local("push", "-q", "origin", "main")
        return local("rev-parse", "HEAD")

    paths = ["app.py", "data/source.py", "core/model.py", "ui/home.py",
             "requirements.txt", "data/test_data.py", "README.md"]
    for path in paths:
        (work / path).parent.mkdir(exist_ok=True)
        (work / path).write_text("before")
    env["BEFORE"] = save("passing")
    for path in paths:
        (work / path).write_text("after")
    env["GITHUB_SHA"] = save("regression")
    if advanced:
        (work / "README.md").write_text("newer")
        latest = save("concurrent release")
        local("switch", "--detach", env["GITHUB_SHA"])
    result = subprocess.run(["bash", str(script)], cwd=work, env=env)
    tip = git("--git-dir", str(remote), "rev-parse", "main")
    if advanced:
        assert result.returncode != 0 and tip == latest
        return
    assert result.returncode == 0
    assert local("rev-parse", tip + "^") == env["GITHUB_SHA"]
    for path in paths:
        expected = "after" if path in ("data/test_data.py", "README.md") else "before"
        assert local("show", tip + ":" + path) == expected


def test_only_guarded_recovery_job_can_push():
    workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/recovery.yml").read_text()
    verify, recover = workflow.split("\n  recover:\n")
    assert "contents: write" not in verify and "restore_application.sh" not in verify
    assert 'echo "recover=true"' in verify and '/tmp/prior/bin/python -m pytest' in verify
    assert "if: needs.verify.outputs.recover == 'true'" in recover
    assert "bash scripts/restore_application.sh" in recover
