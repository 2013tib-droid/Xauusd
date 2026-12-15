"""OA-NAT-03 dan pemulihan transfer terputus — transport sintetis dan fault injection lokal.

Tidak ada jaringan, token nyata, atau Google Drive owner. Server `FaultDrive` meniru
perilaku protokol resumable yang relevan:

* body yang terputus hanya disimpan sampai kelipatan 256 KiB (seperti Drive);
* respons bisa hilang setelah server menerapkan request;
* sesi bisa kedaluwarsa (404);
* `version` objek bisa naik secara asinkron setelah dibuat (OA-NAT-03, H1 terkonfirmasi native
  14 Des 2026 pada 5/5 objek; perilaku settle-before-pin diuji di sini dan di
  `test_oa_nat_03_settle.py`).

Proses yang "mati" dimodelkan dengan `SimulatedCrash` (BaseException): tidak ada blok
`except Exception` atau retry yang menangkapnya, dan state lokal hanya yang sudah
disimpan lewat `store.save`, persis seperti berkas di disk setelah proses dibunuh.
Uji `os._exit` sungguhan ada di `test_kill_really_ends_the_process`.
"""
from copy import deepcopy
import io
import json
import re
import socket
import ssl
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import drive_reliability as reliability
from scripts.low_storage.drive import (CHUNK, Drive, DriveConfig, RemoteError, Response, Retryable,
                                       VersionChanged)
from scripts.low_storage.storage import Admission, canonical, drive_sha
from scripts.low_storage.test_drive_diagnostic import EMAIL, GRANT, Endpoint, MemoryStore

GRANULE = 256 * 1024
MB = 1024 * 1024
WRITE = diagnostic.WRITE_GRANTS


class SimulatedCrash(BaseException):
    pass


def crash(code):
    raise SimulatedCrash(code)


class FaultDrive(Endpoint):
    def __init__(self):
        super().__init__()
        self.bump_after = {}       # role -> metadata reads served before version becomes "2"
        self.tamper_after = {}     # role -> metadata reads served before one stored byte flips
        self.reads = {}
        self.begins = {}
        self.received = {}
        self.conflicts = 0
        self.no_checksum = False
        self.stall = None          # "5xx" or "no-advance": refuse to advance data PUTs
        self.forbid_once = False   # one 403 on the next data PUT (handoff Cloud 1)
        self.roles = reliability.role_keys()

    def role(self, file_id):
        meta = self.objects.get(file_id, ({},))[0]
        return self.roles.get((meta.get("appProperties") or {}).get("archiveKey"))

    def __call__(self, method, url, *, headers, params, document, data):
        path = urlsplit(url).path
        if method == "POST" and (params or {}).get("uploadType") == "resumable":
            role = self.roles.get(document["appProperties"]["archiveKey"])
            self.begins[role] = self.begins.get(role, 0) + 1
        if method == "PUT" and data and self.forbid_once:
            self.forbid_once = False
            return Response(403, {}, {"error": {"errors": [{"reason": "forbidden"}]}})
        if method == "PUT" and data and self.stall:
            # 5xx: temporarily unavailable; no-advance: 308 without confirming any new byte.
            return Response(503, {}) if self.stall == "5xx" else Response(308, {})
        if method == "PUT" and data:
            role = self.session_role(url)
            self.received[role] = self.received.get(role, 0) + len(data)
        response = super().__call__(method, url, headers=headers, params=params, document=document, data=data)
        if response.status == 409:
            self.conflicts += 1
        file_id = path.rsplit("/", 1)[-1]
        if method == "GET" and file_id in self.objects and not (params or {}).get("alt") \
                and path.startswith("/drive/v3/files/") and not path.endswith("/permissions"):
            role = self.role(file_id)
            self.reads[file_id] = self.reads.get(file_id, 0) + 1
            limit = self.bump_after.get(role)
            if limit is not None and self.reads[file_id] == limit:
                meta, payload = self.objects[file_id]
                self.objects[file_id] = ({**meta, "version": str(int(meta["version"]) + 1)}, payload)
            if self.tamper_after.get(role) == self.reads[file_id]:
                # Same size and stale checksum metadata: only a byte readback can notice.
                meta, payload = self.objects[file_id]
                self.objects[file_id] = (meta, bytes([payload[0] ^ 1]) + payload[1:])
        if self.no_checksum and response.document and "sha256Checksum" in response.document:
            response = Response(response.status, response.headers,
                                {k: v for k, v in response.document.items() if k != "sha256Checksum"}, response.data)
        return response

    def session_key(self, url):
        return "/mock-session/" + parse_qs(urlsplit(url).query)["upload_id"][0]

    def session_role(self, url):
        meta = self.sessions.get(self.session_key(url), ({},))[0]
        return self.roles.get((meta.get("appProperties") or {}).get("archiveKey"))

    def session_of(self, role):
        found = [received for meta, received in self.sessions.values()
                 if self.roles.get(meta["appProperties"]["archiveKey"]) == role]
        assert len(found) == 1
        return found[0]

    def receive_partial(self, url, headers, body):
        """The server got only `body` of a chunk before the connection dropped."""
        meta, received = self.sessions[self.session_key(url)]
        start = int(re.fullmatch(r"bytes (\d+)-\d+/\d+", headers["Content-Range"])[1])
        assert start == len(received)
        keep = len(body) // GRANULE * GRANULE
        received.extend(body[:keep])
        role = self.session_role(url)
        self.received[role] = self.received.get(role, 0) + keep


class Lane:
    """One synthetic lane: memory store, fault server and a fresh run per 'process'."""

    def __init__(self, tmp_path):
        root = tmp_path / "lane"
        root.mkdir()
        self.store = MemoryStore(root)
        self.api = FaultDrive()
        self.admission = Admission(root, root, root, diagnostic.BUDGET, 0,
                                   probe=lambda _: ("disk", 100_000_000_000))
        self.trace = io.StringIO()

    def run(self, command, fault=None, **kwargs):
        tracer = reliability.Tracer(self.trace)
        transport = self.api
        if fault:
            transport = reliability.FaultExchange(self.api, reliability.FaultPlan.parse(fault), tracer,
                                                  partial=self.api.receive_partial, terminate=crash)
        exchange = reliability.TracingExchange(transport, tracer)
        store = reliability.TracingStore(self.store, tracer)
        return diagnostic.run(command, store, exchange, self.admission, interactive=lambda _: GRANT, **kwargs)

    def attempt(self, command, fault=None):
        """Run like the CLI: return (exit code, state before, state after)."""
        before = self.window()
        try:
            self.run(command, fault, grant=WRITE.get(command))
            code = 0
        except SimulatedCrash as stopped:
            code = stopped.args[0]
        except diagnostic.Interrupted:
            code = 3
        except Exception:
            code = 2
        return code, before, self.window()

    def classify(self):
        state = self.store.load()
        drive = Drive(DriveConfig(state.get("folder") or "root", lambda: "synthetic-access"), self.api)
        return reliability.classify(state, drive.metadata)

    def window(self):
        return self.classify()["window"]

    def provision(self):
        self.run("authorize", expected_email=EMAIL)
        self.run("provision", grant=WRITE["provision"])

    def events(self):
        return [json.loads(line) for line in self.trace.getvalue().splitlines()]


@pytest.fixture
def lane(tmp_path, monkeypatch):
    # Importers outside this directory (Paket 7 QA) do not load its conftest; never sleep for real.
    if diagnostic.SETTLE_WAIT is time.sleep:
        monkeypatch.setattr(diagnostic, "SETTLE_WAIT", lambda _: None)
    lane = Lane(tmp_path)
    lane.provision()
    return lane


def key(role):
    return drive_sha(canonical([reliability.window_key(), role]))


def verify_published(lane):
    """Manifest, journal and remote agree byte for byte; nothing extra, nothing duplicated."""
    state = lane.store.load()
    assert state["published"] is True
    records = state["journal"]["objects"]
    assert all("session" not in record for record in records.values())
    manifest_bytes = (lane.store.root / f"{reliability.window_key()}.archive.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    assert set(manifest["objects"]) == {"empty", "one-byte", "multi-chunk"}
    for role, entry in manifest["objects"].items():
        record = records[key(role)]
        assert entry == {name: record[name] for name in ("id", "key", "bytes", "sha256", "version")}
        meta, payload = lane.api.objects[entry["id"]]
        assert len(payload) == entry["bytes"] and drive_sha(payload) == entry["sha256"]
        assert meta["version"] == entry["version"]
    publication = records[key("publication")]
    meta, payload = lane.api.objects[publication["id"]]
    assert payload == manifest_bytes and meta["version"] == publication["version"]
    expected = set(state["plan"]["ids"].values()) | {state["reservation"]["id"]}
    assert set(lane.api.objects) == expected          # no duplicate, no stray object
    assert lane.api.conflicts == 0                    # never wrote over an existing ID
    assert lane.window() == "PUBLISHED"


# ------------------------------------------------------------------------ OA-NAT-03


def test_version_change_is_named_separately_and_still_refused():
    folder = "folder"
    record = {"id": "obj", "key": "k" * 64, "bytes": 3, "sha256": "a" * 64, "version": "1"}
    meta = {"id": "obj", "trashed": False, "parents": [folder], "appProperties": {"archiveKey": "k" * 64},
            "size": "3", "sha256Checksum": "a" * 64, "version": "2"}

    def exchange(method, url, **_):
        if url.endswith("/permissions"):
            return Response(200, {}, {"permissions": [{"type": "user", "role": "owner"}]})
        return Response(200, {}, dict(current))

    drive = Drive(DriveConfig(folder, lambda: "t"), exchange)
    current = meta
    with pytest.raises(VersionChanged):
        drive.match(record)
    assert issubclass(VersionChanged, RemoteError) and not issubclass(VersionChanged, Retryable)
    for change in ({"size": "4"}, {"sha256Checksum": "b" * 64}, {"trashed": True}, {"parents": ["x"]}):
        current = {**meta, **change}
        with pytest.raises(RemoteError) as refused:
            drive.match(record)
        assert type(refused.value) is RemoteError      # identity conflict, not a version drift
    current = {**meta, "version": "1"}
    assert drive.match(record)["version"] == "1"


def test_unpinned_readback_names_a_version_change():
    """drive.py readback end check: reachable for an unpinned record (e.g. a pending reservation)."""
    folder = "folder"
    record = {"id": "obj", "key": "k" * 64, "bytes": 3, "sha256": drive_sha(b"abc")}
    state = {"version": "1"}

    def exchange(method, url, *, headers, params, document, data):
        if url.endswith("/permissions"):
            return Response(200, {}, {"permissions": [{"type": "user", "role": "owner"}]})
        if (params or {}).get("alt") == "media":
            state["version"] = "2"                    # changes while the bytes are read
            return Response(206, {"content-range": "bytes 0-2/3"}, data=b"abc")
        return Response(200, {}, {"id": "obj", "trashed": False, "parents": [folder], "size": "3",
                                  "appProperties": {"archiveKey": "k" * 64}, "version": state["version"]})

    drive = Drive(DriveConfig(folder, lambda: "t"), exchange)
    with pytest.raises(VersionChanged, match="during readback"):
        drive.readback(record)


@pytest.mark.parametrize("roles", [{"multi-chunk"}, {"multi-chunk", "publication"}])
def test_async_version_bump_native_signature_now_publishes_first_time(lane, roles):
    """Native 12 and 14 Dec: every newly written object stepped 1 -> 2 once. Before the fix each was
    refused once with VersionChanged; now it is pinned at 2 only after it settled, in one run."""
    lane.api.bump_after = {role: 2 for role in roles}
    assert lane.run("upload", grant=WRITE["upload"]) == "SYNTHETIC_SHA256_VERIFIED"
    verify_published(lane)
    records = lane.store.load()["journal"]["objects"]
    assert {role: records[key(role)]["version"] for role in roles} == dict.fromkeys(roles, "2")
    assert lane.api.begins["multi-chunk"] == 1 and lane.api.received["multi-chunk"] == diagnostic.FIXTURE_BYTES
    versions = [e["version"] for e in lane.events() if e.get("kind") == "metadata" and e.get("role") == "multi-chunk"
                and e.get("status") == 200]
    assert versions[:3] == ["1", "1", "2"]           # the trace still shows the transition itself
    assert set(versions[2:]) == {"2"}


def test_first_publication_survives_async_version_bump(lane):
    """Formerly a strict xfail (OA-NAT-03 OPEN). The specification it locked is now met."""
    lane.api.bump_after = {"multi-chunk": 2, "publication": 2}
    assert lane.run("upload", grant=WRITE["upload"]) == "SYNTHETIC_SHA256_VERIFIED"
    verify_published(lane)


def test_content_change_under_same_identity_is_never_accepted(lane):
    """The OA-NAT-03 fix must not accept a replaced object: bytes are verified, not versions alone.
    Here the object steps 1 -> 2 (benign) and its bytes also change behind unchanged metadata."""
    lane.api.bump_after = {"multi-chunk": 2}
    lane.api.tamper_after = {"multi-chunk": 3}
    with pytest.raises(RemoteError, match="SHA-256"):
        lane.run("upload", grant=WRITE["upload"])
    assert not lane.store.load().get("published")
    with pytest.raises(RemoteError, match="SHA-256"):
        lane.run("resume", grant=WRITE["resume"])     # still refused on every later attempt
    assert not lane.store.load().get("published") and lane.api.conflicts == 0


# ------------------------------------------------------------------ interrupted transfer


def test_cut_mid_body_recovers_in_process_from_server_offset(lane):
    code, before, after = lane.attempt("upload", "cut:multi-chunk:1:3145728")
    assert (code, after) == (0, "PUBLISHED")
    assert reliability.outcome(code, before, after) == "TRANSFER_SUCCEEDED"
    verify_published(lane)
    events = lane.events()
    fault = next(i for i, e in enumerate(events) if e["kind"] == "fault")
    query = next(e for e in events[fault:] if e["kind"] == "session-put" and e["body_bytes"] == 0)
    assert query["server_range"] == f"bytes=0-{CHUNK + 3 * MB - 1}"   # 3 MiB = 12 whole 256 KiB granules
    assert lane.api.begins["multi-chunk"] == 1
    assert lane.api.received["multi-chunk"] == diagnostic.FIXTURE_BYTES


def test_process_killed_mid_body_resumes_same_session(lane, tmp_path):
    code, before, after = lane.attempt("upload", "kill:multi-chunk:1:3000000")
    assert code == reliability.KILL_EXIT and after == "TRANSFER_INCOMPLETE"
    assert lane.classify()["roles"]["multi-chunk"] == "session-open"
    assert reliability.outcome(code, before, after) == "INTERRUPTED_AS_PLANNED"
    assert len(lane.api.session_of("multi-chunk")) == CHUNK + 3000000 // GRANULE * GRANULE
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    verify_published(lane)
    assert lane.api.begins["multi-chunk"] == 1
    assert lane.api.received["multi-chunk"] == diagnostic.FIXTURE_BYTES   # nothing sent twice
    target = tmp_path / "restore"
    assert lane.run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target)).startswith(
        "RESTORE_SHA256_VERIFIED files=4")


@pytest.mark.parametrize("role", ["one-byte", "multi-chunk"])
def test_lost_final_response_then_kill_is_unconfirmed_not_failed(lane, role):
    code, before, after = lane.attempt("upload", f"dropkill:{role}:final")
    assert code == reliability.DROP_KILL_EXIT
    assert after == "UNCONFIRMED_REMOTE_COMPLETE" and lane.classify()["roles"][role] == "remote-unpinned"
    sent = dict(lane.api.received)
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    assert lane.api.received[role] == sent[role]       # the complete object is not uploaded again
    verify_published(lane)


def test_lost_final_response_recovers_in_process(lane):
    code, before, after = lane.attempt("upload", "drop:multi-chunk:final")
    assert reliability.outcome(code, before, after) == "TRANSFER_SUCCEEDED"
    verify_published(lane)
    assert lane.api.received["multi-chunk"] == diagnostic.FIXTURE_BYTES


def test_kill_during_publication_leaves_uploaded_not_published(lane):
    code, _, after = lane.attempt("upload", "kill:publication:0:400")
    assert code == reliability.KILL_EXIT and after == "UPLOADED_NOT_PUBLISHED"
    roles = lane.classify()["roles"]
    assert roles["publication"] == "session-open" and roles["multi-chunk"] == "pinned"
    data = {role: lane.api.received.get(role) for role in ("one-byte", "multi-chunk")}
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    assert {role: lane.api.received.get(role) for role in data} == data
    verify_published(lane)


def test_kill_after_manifest_before_published_flag(lane, monkeypatch):
    original = MemoryStore.save

    def save(self, state):
        if state.get("published"):
            raise SimulatedCrash(reliability.KILL_EXIT)
        original(self, state)

    monkeypatch.setattr(MemoryStore, "save", save)
    code, _, after = lane.attempt("upload")
    assert code == reliability.KILL_EXIT and after == "UPLOADED_NOT_PUBLISHED"
    assert lane.classify()["roles"]["publication"] == "pinned"
    monkeypatch.setattr(MemoryStore, "save", original)
    received = dict(lane.api.received)
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    assert lane.api.received == received               # idempotent: nothing re-sent
    verify_published(lane)


def test_expired_session_after_kill_restarts_on_the_reserved_id(lane):
    lane.attempt("upload", "kill:multi-chunk:2:1048576")
    lane.api.sessions.clear()
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    assert lane.api.begins["multi-chunk"] == 2       # fresh session, same reserved Drive ID
    verify_published(lane)


def test_expired_session_after_lost_final_response_does_not_reupload(lane):
    lane.attempt("upload", "dropkill:multi-chunk:final")
    lane.api.sessions.clear()
    sent = lane.api.received["multi-chunk"]
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    assert lane.api.begins["multi-chunk"] == 1 and lane.api.received["multi-chunk"] == sent
    verify_published(lane)


@pytest.mark.parametrize("checksum", [True, False])
def test_corrupted_partial_data_fails_recovery_and_stays_refused(lane, checksum):
    lane.attempt("upload", "kill:multi-chunk:1:3145728")
    received = lane.api.session_of("multi-chunk")
    received[CHUNK + 5] ^= 1                         # the server stored a wrong byte
    lane.api.no_checksum = not checksum
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_FAILED"
    assert not lane.store.load().get("published")
    if checksum:
        assert after == "INCONSISTENT" and lane.classify()["roles"]["multi-chunk"] == "remote-conflict"
    with pytest.raises(RemoteError):
        lane.run("resume", grant=WRITE["resume"])     # fail closed on every later attempt
    assert not lane.store.load().get("published") and lane.api.conflicts == 0


@pytest.mark.parametrize("stall", ["5xx", "no-advance"])
def test_stalled_server_fails_transfer_then_recovers(lane, stall):
    lane.api.stall = stall
    code, before, after = lane.attempt("upload")
    assert reliability.outcome(code, before, after) == "TRANSFER_FAILED"
    assert after == "TRANSFER_INCOMPLETE" and not lane.store.load().get("published")
    lane.api.stall = None
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    verify_published(lane)


def test_forbidden_during_resumable_stops_without_restarting(lane):
    """Handoff Cloud 1: Google suggests restarting after other 4xx; this code stops (fail closed)."""
    lane.api.forbid_once = True
    code, before, after = lane.attempt("upload")
    assert reliability.outcome(code, before, after) == "TRANSFER_FAILED"
    assert after == "TRANSFER_INCOMPLETE" and lane.api.begins.get("one-byte") == 1
    code, before, after = lane.attempt("resume")      # the same session continues once 403 is gone
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    assert lane.api.begins == {"one-byte": 1, "multi-chunk": 1, "publication": 1}
    verify_published(lane)


def test_published_window_refuses_every_overwrite(lane):
    lane.run("upload", grant=WRITE["upload"])
    snapshot = deepcopy(lane.api.objects)
    for command in ("upload", "interrupt", "resume"):
        with pytest.raises(RemoteError):
            lane.run(command, grant=WRITE[command])
    assert lane.api.objects == snapshot and lane.api.conflicts == 0


# ------------------------------------------------------------------ tooling guarantees


def test_outcome_flags_false_success_and_unreported_publication():
    assert reliability.outcome(0, "TRANSFER_INCOMPLETE", "TRANSFER_INCOMPLETE") == "FALSE_SUCCESS"
    assert reliability.outcome(2, "TRANSFER_INCOMPLETE", "PUBLISHED") == "UNREPORTED_PUBLICATION"
    assert reliability.outcome(2, "RESERVED", "TRANSFER_INCOMPLETE") == "TRANSFER_FAILED"
    assert reliability.outcome(2, "UNCONFIRMED_REMOTE_COMPLETE", "INCONSISTENT") == "RECOVERY_FAILED"


def test_trace_is_sanitized(lane):
    lane.attempt("upload", "kill:multi-chunk:1:3145728")
    lane.attempt("resume")
    text = lane.trace.getvalue()
    state = lane.store.load()
    secrets = ["synthetic-access", "synthetic-refresh", "upload_id", "SYNTHETIC_CRD", "http", EMAIL,
               "Bearer", str(lane.store.root), state["folder"], state["reservation"]["id"],
               *state["plan"]["ids"].values()]
    assert not [secret for secret in secrets if secret in text]
    kinds = {e["kind"] for e in lane.events()}
    assert {"metadata", "session-put", "media", "fault", "fault-exit", "upload-resumable"} <= kinds


@pytest.mark.parametrize("spec", ["cut:multi-chunk:1", "drop:multi-chunk:1:5", "kill:empty:0:1",
                                  "boom:multi-chunk:1:1", "cut:multi-chunk:-1:1", "cut:multi-chunk:1:0",
                                  "kill:publication"])
def test_fault_spec_validation(spec):
    with pytest.raises(ValueError):
        reliability.FaultPlan.parse(spec)


def test_fault_bytes_must_cut_inside_the_body(lane):
    with pytest.raises(RemoteError, match="smaller"):
        lane.run("upload", "cut:one-byte:0:1", grant=WRITE["upload"])
    assert not lane.store.load().get("published")


def test_lane_roots_never_touch_the_original_installation(tmp_path):
    roots = {reliability.lane_root(name, tmp_path) for name in reliability.LANES}
    assert len(roots) == 3 and all(root.name.startswith("DriveOAuth-OA-NAT-03-") for root in roots)
    for bad in ("", "d", "../a", "A"):
        with pytest.raises(ValueError):
            reliability.lane_root(bad, tmp_path)


def test_cli_refuses_fault_outside_upload_and_redacts(monkeypatch, capsys):
    assert reliability.main(["--lane", "a", "inspect", "--fault", "cut:multi-chunk:1:5"]) == 2
    assert "LANE_REFUSED class=RemoteError reason=Fault injection" in capsys.readouterr().err
    leaked = RemoteError("C:\\Users\\someone\\AppData token=abc")
    assert reliability.refusal(leaked) == "LANE_REFUSED class=RemoteError"
    assert reliability.refusal(OSError("C:\\x")) == "LANE_REFUSED class=OSError"


def test_status_reports_lane_state_read_only(tmp_path):
    lane = Lane(tmp_path)
    lane.provision()
    lane.attempt("upload", "kill:multi-chunk:1:3145728")
    mutations = list(lane.api.mutations)
    line = reliability.status(lane.store, lane.api)
    assert line.startswith("LANE_STATUS ")
    assert json.loads(line.split(" ", 1)[1])["window"] == "TRANSFER_INCOMPLETE"
    assert lane.api.mutations == mutations


# ------------------------------------------------------- real socket and real process exit


def _tls_pair(tmp_path):
    from datetime import datetime, timedelta, timezone

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
            .sign(key, hashes.SHA256()))
    cert_path, key_path = tmp_path / "c.pem", tmp_path / "k.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()))
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert_path, key_path)
    client = ssl.create_default_context(cafile=str(cert_path))
    return server, client


def test_send_partial_really_cuts_the_body_on_a_tls_socket(tmp_path):
    import http.client

    server_context, client_context = _tls_pair(tmp_path)
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    seen = {}

    def serve():
        connection, _ = listener.accept()
        raw = b""
        tls = server_context.wrap_socket(connection, server_side=True)
        try:
            while part := tls.recv(65536):
                raw += part
        except OSError:
            pass                                      # an abort may also arrive as a reset or broken pipe
        finally:
            tls.close()
        head, body = raw.split(b"\r\n\r\n", 1)
        seen["declared"] = int(re.search(rb"Content-Length: (\d+)", head)[1])
        seen["body"] = len(body)
        seen["put"] = head.startswith(b"PUT /upload/drive/v3/files?upload_id=x ")

    thread = threading.Thread(target=serve)
    thread.start()
    total, cut = 4 * MB, 1_500_000
    connection = http.client.HTTPSConnection("localhost", port, timeout=10, context=client_context)
    reliability.send_partial("https://www.googleapis.com/upload/drive/v3/files?upload_id=x",
                             {"Content-Length": str(total), "Content-Range": f"bytes 0-{total - 1}/{total}"},
                             b"X" * cut, connection=connection)
    thread.join(10)
    listener.close()
    assert seen["put"] and seen["declared"] == total and 0 < seen["body"] <= cut < total


def test_send_partial_refuses_other_origins_and_proxies(monkeypatch):
    for name in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(RemoteError, match="origin"):
        reliability.send_partial("https://example.invalid/upload", {}, b"x")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:1")
    with pytest.raises(RemoteError, match="prox"):
        reliability.send_partial("https://www.googleapis.com/upload/drive/v3/files?upload_id=x", {}, b"x")


def test_kill_really_ends_the_process(tmp_path):
    trace = tmp_path / "trace.jsonl"
    script = f"""
import sys
from scripts.low_storage import drive_reliability as r
from scripts.low_storage.drive import Response
tracer = r.Tracer(open({str(trace)!r}, "x"))
url = "https://www.googleapis.com/upload/drive/v3/files?upload_id=s"
tracer.sessions[url] = "multi-chunk"
fault = r.FaultExchange(lambda *a, **k: Response(308, {{}}), r.FaultPlan.parse("kill:multi-chunk:0:10"),
                        tracer, partial=lambda *a: None)
fault("PUT", url, headers={{"Content-Range": "bytes 0-99/200"}}, params=None, document=None, data=b"x" * 100)
print("NOT KILLED")
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60,
                            cwd=str(__import__("pathlib").Path(__file__).resolve().parents[2]))
    assert result.returncode == reliability.KILL_EXIT and "NOT KILLED" not in result.stdout
    events = [json.loads(line) for line in trace.read_text().splitlines()]
    assert [e["kind"] for e in events] == ["fault", "fault-exit"] and events[0]["sent_bytes"] == 10


def test_status_checks_published_identity(lane):
    lane.run("upload", grant=WRITE["upload"])
    state = lane.store.load()
    drive = Drive(DriveConfig(state["folder"], lambda: "synthetic-access"), lane.api)
    assert reliability.classify(state, drive.metadata)["window"] == "PUBLISHED"
    for change in ({"parents": ["other"]}, {"id": "other"}, {"appProperties": {}}, {"version": None}):
        def altered(file_id):
            return {**drive.metadata(file_id), **change}

        assert reliability.classify(state, altered)["window"] == "INCONSISTENT"


def test_trace_rejects_unstructured_metadata():
    tracer = reliability.Tracer(io.StringIO())
    marker = "SYNTHETIC PRIVATE VALUE"
    info = dict.fromkeys(("version", "size", "trashed", "sha256Checksum"), marker)
    tracer.record(server_range=marker, content_range=marker, **tracer.describe(info))
    assert marker not in tracer.stream.getvalue()
    assert marker not in reliability.refusal(RemoteError(marker))


def test_restart_refuses_blank_version_in_verified_record(lane):
    assert lane.attempt("upload", "kill:multi-chunk:1:3000000")[0] == reliability.KILL_EXIT
    state = lane.store.load()
    record = next(x for x in state["journal"]["objects"].values() if x.get("version"))
    record["version"] = ""
    lane.store.save(state)
    assert lane.window() == "INCONSISTENT"
    with pytest.raises(RemoteError, match="version"):
        lane.run("resume", grant=WRITE["resume"])
    assert not lane.store.load().get("published")


def test_mutation_during_final_readback(lane, monkeypatch):
    original = Drive.readback

    def mutate(self, record):
        original(self, record)
        if record["bytes"] == diagnostic.FIXTURE_BYTES:
            (lane.store.root / "fixture-multi-chunk.bin").write_bytes(b"changed")

    monkeypatch.setattr(Drive, "readback", mutate)
    with pytest.raises(RemoteError, match="source"):
        lane.run("upload", grant=WRITE["upload"])
    assert not lane.store.load().get("published")
