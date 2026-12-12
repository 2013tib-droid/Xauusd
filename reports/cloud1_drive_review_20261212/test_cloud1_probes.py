"""Probe review independen Cloud 1 (12 Des 2026). Bukan tes produksi.

Mendokumentasikan PERILAKU SAAT INI kode `drive_diagnostic` pada snapshot 3cbd8a6;
assert menggambarkan apa yang diamati, bukan apa yang diharapkan.
"""
import pytest

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage.drive import FIELDS, RemoteError
from scripts.low_storage.test_drive_diagnostic import installation, provision  # noqa: F401

BASE = "https://www.googleapis.com/upload/drive/v3/files?"


def published(run):
    provision(run)
    assert run("upload", grant=diagnostic.WRITE_GRANTS["upload"]) == "SYNTHETIC_SHA256_VERIFIED"


def test_p1_failed_restore_leaves_partial_target(installation):
    """R-02: restore gagal di tengah meninggalkan direktori target + sisa berkas."""
    store, api, run = installation
    published(run)
    for file_id, (meta, payload) in list(api.objects.items()):
        if len(payload) > 1024:  # multi-chunk: rusak di byte terakhir
            api.objects[file_id] = (meta, payload[:-1] + bytes([payload[-1] ^ 1]))
    target = store.root.parent / "probe-restore"
    with pytest.raises(RemoteError):
        run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target))
    left = sorted(p.name for p in target.iterdir())
    print("LEFT", left)
    assert target.exists()                    # direktori tidak dibersihkan
    assert ".capture.lock" in left            # lock tertinggal
    assert len(left) >= 2                     # berkas yang sudah lolos tetap ada


def test_p2_restore_needs_local_originals(installation):
    """R-01: restore bergantung pada fixture lokal; bukan pemulihan di lingkungan terpisah."""
    store, _, run = installation
    published(run)
    (store.root / "fixture-one-byte.bin").unlink()
    target = store.root.parent / "probe-restore2"
    with pytest.raises(Exception):
        run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target))
    assert not target.exists()


def test_p3_restore_target_inside_git_repo_raises_valueerror(installation, tmp_path):
    """R-05: target di dalam repo Git ditolak, tetapi lewat ValueError (bukan RemoteError)."""
    store, _, run = installation
    published(run)
    repo = store.root.parent / "probe-repo"
    (repo / ".git").mkdir(parents=True)
    (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    target = repo / "restore"
    with pytest.raises(ValueError, match="outside Git"):
        run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target))
    assert not target.exists()


@pytest.mark.parametrize("url, observed", [
    (BASE + "upload_id=ABC&upload_protocol=x", True),                 # nilai upload_protocol bebas
    (BASE + "upload_id=ABC&uploadType=Resumable", False),             # case-sensitive gema
    (BASE + "upload_id=ABC&fields=" + ",".join(reversed(FIELDS.split(","))), False),  # urutan fields
    (BASE + "upload_id=A%2FB%3D", True),                              # opak di-decode, '/' '=' lolos
    ("https://www.googleapis.com/upload/drive/v3/%66iles?upload_id=A", False),  # path ter-encode
    ("https://www.googleapis.com:443/upload/drive/v3/files?upload_id=A", False),  # port eksplisit
])
def test_p4_session_endpoint_edges(url, observed):
    """G-02/G-03: tepi guard yang belum dikunci tes resmi."""
    assert diagnostic.session_endpoint(url) is observed
