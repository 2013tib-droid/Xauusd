"""Penjaga kredensial di check `uji`: seluruh pohon yang dilacak, tanpa mencetak isi."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import check_secrets_tracked as guard  # noqa: E402

# Dirakit saat runtime supaya berkas ini sendiri tidak memuat pola utuh.
FAKE_REFRESH = '{"refresh_token": "' + "1//" + "x" * 30 + '"}'
FAKE_KEY = "-----BEGIN " + "PRIVATE KEY-----\nabc\n"


def _repo(tmp_path, files):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for name, text in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-f", "."], check=True)
    return tmp_path


@pytest.mark.parametrize("files", [
    {"notes/a.json": FAKE_REFRESH},
    {"keys/id.txt": FAKE_KEY},
    {"token.json": "{}"},
    {"cfg/client_secret_123.json": "{}"},
    {"cfg/service_account.json": "{}"},
    {"x/server.pem": "kosong"},
    {"state/creds.dpapi": "kosong"},
])
def test_tracked_credentials_are_refused(tmp_path, files):
    repo = _repo(tmp_path, {"README.md": "ok", **files})
    assert guard.scan(repo) == list(files)


def test_clean_tree_passes(tmp_path):
    repo = _repo(tmp_path, {"README.md": "refresh_token disebut di dokumentasi tanpa nilai", "a.py": "x = 1"})
    assert guard.scan(repo) == []


def test_repository_itself_is_clean():
    assert guard.scan(ROOT) == []
