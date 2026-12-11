"""OA-NAT-02 — reproduksi sintetis dari bukti native owner 11 Des 2026.

Di laptop owner, Google mengembalikan URL sesi resumable dengan kunci query
`fields`, `session_crd`, `uploadType`, `upload_id` (nilai tidak dicatat). Guard
`BoundDrive.request` hanya menerima `{upload_id, uploadType, upload_protocol}`, jadi
PUT pertama ditolak dengan "Unexpected resumable session endpoint" dan upload tidak
pernah jalan. Adapter tes lama menulis ulang `location` menjadi `?upload_id=<x>` saja,
sehingga CI tidak melihatnya.

Berkas ini tidak memperbaiki apa pun. Strict xfail mendefinisikan "selesai" untuk
remediasi (handoff ke Claude Cloud, laporan eksekusi owner 11 Des §10.1); tes tanpa
xfail adalah perilaku fail-closed yang wajib tetap lulus sesudah perbaikan.
"""
import pytest

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage.drive import RemoteError
from scripts.low_storage.test_drive_diagnostic import Endpoint, installation, provision  # noqa: F401

GOOGLE_SHAPE = "uploadType=resumable&fields=SYNTHETIC_FIELDS&upload_id={id}&session_crd=SYNTHETIC_CRD"


def shape_location(monkeypatch, template):
    """Ubah header `location` sesi resumable menjadi bentuk lain, nilai sintetis."""
    original = Endpoint.__call__

    def call(self, method, url, **kwargs):
        response = original(self, method, url, **kwargs)
        location = response.headers.get("location")
        if location and "upload_id=" in location:
            session = location.rsplit("upload_id=", 1)[-1]
            response.headers["location"] = template.format(id=session)
        return response

    monkeypatch.setattr(Endpoint, "__call__", call)


@pytest.mark.xfail(strict=True, reason="OA-NAT-02: guard menolak kunci query sesi asli Google")
def test_upload_accepts_google_session_url_shape(installation, monkeypatch):
    _, api, run = installation
    provision(run)
    shape_location(monkeypatch, "https://www.googleapis.com/upload/drive/v3/files?" + GOOGLE_SHAPE)
    assert run("upload", grant=diagnostic.WRITE_GRANTS["upload"]) == "SYNTHETIC_SHA256_VERIFIED"


@pytest.mark.xfail(strict=True, reason="OA-NAT-02 hardening: guard belum memeriksa host dan skema")
@pytest.mark.parametrize("prefix", ["https://upload.invalid.test", "http://www.googleapis.com"])
def test_session_url_on_other_host_or_scheme_is_refused(installation, monkeypatch, prefix):
    _, api, run = installation
    provision(run)
    shape_location(monkeypatch, prefix + "/upload/drive/v3/files?uploadType=resumable&upload_id={id}")
    before = len(api.mutations)
    with pytest.raises(RemoteError, match="Unexpected resumable session endpoint"):
        run("upload", grant=diagnostic.WRITE_GRANTS["upload"])
    assert not any(method == "PUT" for method, _ in api.mutations[before:])


def test_session_url_with_unknown_query_key_stays_refused(installation, monkeypatch):
    _, api, run = installation
    provision(run)
    shape_location(monkeypatch, "https://www.googleapis.com/upload/drive/v3/files?"
                   + GOOGLE_SHAPE + "&redirect=SYNTHETIC")
    with pytest.raises(RemoteError, match="Unexpected resumable session endpoint"):
        run("upload", grant=diagnostic.WRITE_GRANTS["upload"])
