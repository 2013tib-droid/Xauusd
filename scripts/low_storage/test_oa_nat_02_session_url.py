"""OA-NAT-02 — guard URL sesi resumable terhadap bentuk asli Google.

Di laptop owner (11 Des 2026) Google mengembalikan URL sesi resumable dengan kunci
query `fields`, `session_crd`, `uploadType`, `upload_id` (nilai tidak dicatat). Guard
lama hanya menerima `{upload_id, uploadType, upload_protocol}`, sehingga PUT pertama
ditolak dan upload tidak pernah jalan. Adapter tes lama menulis ulang `location`
menjadi `?upload_id=<x>` saja, sehingga CI tidak melihatnya; sekarang adapter
`Endpoint` memakai bentuk Google.

Perbaikan (12 Des 2026) menerima tepat kunci Google itu dan tetap fail-closed:
origin `https://www.googleapis.com` dan path upload dipatok di guard, kunci yang kita
kirim (`uploadType`, `fields`) harus kembali dengan nilai yang sama, kunci opak Google
harus tunggal, tidak kosong dan tanpa spasi/kontrol, dan kunci lain ditolak.
"""
import pytest

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage.drive import FIELDS, RemoteError
from scripts.low_storage.test_drive_diagnostic import Endpoint, installation, provision  # noqa: F401

BASE = "https://www.googleapis.com/upload/drive/v3/files?"
GOOGLE_SHAPE = "uploadType=resumable&fields=" + FIELDS.replace(",", "%2C") \
    + "&upload_id={id}&session_crd=SYNTHETIC_CRD"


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


def refused(installation, monkeypatch, location):
    _, api, run = installation
    provision(run)
    shape_location(monkeypatch, location)
    before = len(api.mutations)
    with pytest.raises(RemoteError, match="Unexpected resumable session endpoint"):
        run("upload", grant=diagnostic.WRITE_GRANTS["upload"])
    # Fail closed before any byte or Content-Range reaches a session URI.
    assert not any(method == "PUT" for method, _ in api.mutations[before:])


def test_upload_accepts_google_session_url_shape(installation, monkeypatch):
    _, api, run = installation
    provision(run)
    shape_location(monkeypatch, BASE + GOOGLE_SHAPE)
    assert run("upload", grant=diagnostic.WRITE_GRANTS["upload"]) == "SYNTHETIC_SHA256_VERIFIED"
    assert any(method == "PUT" for method, _ in api.mutations)


def test_upload_accepts_minimal_session_url(installation, monkeypatch):
    _, _, run = installation
    provision(run)
    shape_location(monkeypatch, BASE + "upload_id={id}")
    assert run("upload", grant=diagnostic.WRITE_GRANTS["upload"]) == "SYNTHETIC_SHA256_VERIFIED"


@pytest.mark.parametrize("prefix", [
    "https://upload.invalid.test", "http://www.googleapis.com", "https://www.googleapis.com:8443",
    "https://user@www.googleapis.com", "https://www.googleapis.com.invalid.test",
])
def test_session_url_on_other_host_or_scheme_is_refused(installation, monkeypatch, prefix):
    refused(installation, monkeypatch, prefix + "/upload/drive/v3/files?uploadType=resumable&upload_id={id}")


@pytest.mark.parametrize("location", [
    BASE + GOOGLE_SHAPE + "&redirect=SYNTHETIC",                        # unknown key
    BASE + GOOGLE_SHAPE + "&redirect=",                                 # C1-03
    BASE + GOOGLE_SHAPE + "&session_crd=SECOND",                        # repeated key
    BASE + "uploadType=resumable&upload_id=&x={id}",                    # empty upload_id + unknown key
    BASE + "uploadType=resumable&upload_id=&session_crd={id}",          # empty upload_id
    BASE + "session_crd={id}&uploadType=resumable",                     # upload_id missing
    BASE + GOOGLE_SHAPE.replace("uploadType=resumable", "uploadType=media"),
    BASE + GOOGLE_SHAPE.replace("fields=id", "fields=kind%2Cid"),       # echoed value changed
    BASE + GOOGLE_SHAPE.replace("SYNTHETIC_CRD", "A%20B"),              # whitespace in opaque value
    BASE + GOOGLE_SHAPE.replace("SYNTHETIC_CRD", "A%0AB"),              # control char in opaque value
    BASE + "novalue&" + GOOGLE_SHAPE,                                   # malformed pair
    "https://www.googleapis.com/upload/drive/v3/files/other?" + GOOGLE_SHAPE,
    "https://www.googleapis.com/drive/v3/files?" + GOOGLE_SHAPE,
])
def test_malformed_session_url_is_refused(installation, monkeypatch, location):
    refused(installation, monkeypatch, location)


def test_session_url_with_unknown_query_key_stays_refused(installation, monkeypatch):
    refused(installation, monkeypatch, BASE + GOOGLE_SHAPE + "&redirect=SYNTHETIC")


@pytest.mark.parametrize("url, expected", [
    (BASE + "uploadType=resumable&fields=" + FIELDS + "&upload_id=ABC-_9&session_crd=Cg.~x", True),
    (BASE + "upload_id=ABC", True),
    (BASE + "upload_id=ABC&upload_id=ABC", False),
    (BASE + "upload_id=ABC&&uploadType=resumable", False),          # empty segment (strict parsing)
    (BASE + "upload_id=ABC&", False),
    (BASE + "upload_id=" + "A" * 4097, False),
    (BASE + "upload_id=ABC#frag", False),
    ("https://WWW.googleapis.com/upload/drive/v3/files?upload_id=ABC", False),
    ("https://www.googleapis.com/upload/drive/v3/files/?upload_id=ABC", False),
])
def test_session_endpoint_unit(url, expected):
    assert diagnostic.session_endpoint(url) is expected
