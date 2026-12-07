"""Exercise the provenance gate with actual Git merge and shallow refs."""
import subprocess

import pytest

from tools.phase02b_int_cal import check_pr


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


@pytest.mark.parametrize("change", ["reviewed", "unrelated", "untrusted", "missing"])
def test_pr_provenance(tmp_path, monkeypatch, change):
    repo = tmp_path / "repo"
    git("init", "-b", "main", str(repo))
    monkeypatch.chdir(repo)
    git("config", "user.email", "qa@example.invalid")
    git("config", "user.name", "QA")
    git("commit", "--allow-empty", "-m", "base")
    base = git("rev-parse", "HEAD")
    git("switch", "-c", "candidate")
    verifier = repo / "tools/phase02b_int_cal/check_candidate.py"
    verifier.parent.mkdir(parents=True)
    verifier.write_text("import sys\nassert len(sys.argv[1]) == 40\n")
    git("add", ".")
    git("commit", "-m", "reviewed")
    reviewed = git("rev-parse", "HEAD")
    monkeypatch.setattr(check_pr, "REVIEWED", reviewed)
    if change in ("untrusted", "unrelated"):
        git("switch", "-c", "other", base)
        path = verifier if change == "untrusted" else repo / "README.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("raise SystemExit(0)\n")
        git("add", ".")
        git("commit", "-m", change)
    if change == "missing":
        git("rm", str(verifier))
        verifier.parent.mkdir(parents=True, exist_ok=True)
        (verifier.parent / "adapter.py").touch()
        git("add", ".")
        git("commit", "-m", change)
        monkeypatch.setattr(check_pr, "REVIEWED", git("rev-parse", "HEAD"))
    head = git("rev-parse", "HEAD")
    git("switch", "main")
    git("commit", "--allow-empty", "-m", "base advanced since PR event metadata")
    git("merge", "--no-ff", "--no-edit", head)
    merge = git("rev-parse", "HEAD")

    if change in ("reviewed", "unrelated"):
        check_pr.verify(base, head, merge)
    else:
        with pytest.raises(subprocess.CalledProcessError):
            check_pr.verify(base, head, merge)
    with pytest.raises(ValueError, match="exact event merge parents"):
        check_pr.verify(head, base, merge)
    with pytest.raises(ValueError, match="full event commit SHA"):
        check_pr.verify(base, "", merge)

    shallow = tmp_path / "shallow"
    git("clone", "--depth=1", repo.as_uri(), str(shallow))
    monkeypatch.chdir(shallow)
    with pytest.raises(ValueError, match="full-history checkout"):
        check_pr.verify(base, head, merge)
