"""IQA binding akun/klien/folder dan batas otorisasi perintah diagnostik."""
import ast
from copy import deepcopy
from pathlib import Path

import pytest

from iqa_fixtures import CLIENT_ID, EMAIL, GRANTS, OWNER, ROOT, Installation, no_browser
from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import oauth_windows as oauth
from scripts.low_storage.drive import API, AuthorizationExpired, DriveConfig, RemoteError
from scripts.low_storage.storage import StorageError

CANDIDATE = Path(diagnostic.__file__).resolve().parents[2]
READ_ONLY = ("preflight", "inspect", "reconcile", "refresh", "reauthorize")


# --- Akun Google ----------------------------------------------------------------------------

@pytest.mark.parametrize("email,owner", [("other@iqa.invalid", OWNER), (EMAIL, "other-permission"),
                                         ("", OWNER), (EMAIL + ".evil", OWNER)])
def test_wrong_account_refused_on_every_bound_command(tmp_path, email, owner):
    inst = Installation(tmp_path).provisioned()
    before = deepcopy(inst.store.saved)
    mutations = list(inst.api.mutations)
    inst.api.email, inst.api.owner = email, owner
    for command in ("inspect", "reconcile", "refresh", "reauthorize", "upload", "interrupt"):
        with pytest.raises(RemoteError):
            inst.run(command)
    assert inst.api.mutations == mutations
    assert {k: v for k, v in inst.store.saved.items() if k != "token"} == \
           {k: v for k, v in before.items() if k != "token"}
    assert inst.store.saved["token"]["refresh"] == before["token"]["refresh"]


def test_initial_wrong_account_persists_nothing(tmp_path):
    inst = Installation(tmp_path)
    inst.api.email = "other@iqa.invalid"
    with pytest.raises(RemoteError, match="account"):
        inst.run("authorize")
    assert inst.store.saved == {} and inst.store.saves == 0


def test_email_comparison_is_case_insensitive_but_permission_pinned(tmp_path):
    inst = Installation(tmp_path)
    inst.api.email = EMAIL.upper()
    assert inst.run("authorize", email=EMAIL.title()) == "AUTHORIZATION_BOUND"
    assert inst.store.saved["owner"] == OWNER and inst.store.saved["email"] == EMAIL


@pytest.mark.parametrize("email", [None, "", "not-an-email", "a@b c", " @x"])
def test_authorize_requires_plausible_expected_email_before_browser(tmp_path, email):
    inst = Installation(tmp_path)
    with pytest.raises(RemoteError):
        inst.run("authorize", email=email, interactive=no_browser)


# --- Klien OAuth -------------------------------------------------------------------------------

@pytest.mark.parametrize("command", ["inspect", "reconcile", "refresh", "reauthorize", "provision", "upload",
                                     "interrupt", "resume"])
def test_changed_client_refused_before_any_network(tmp_path, command):
    inst = Installation(tmp_path).provisioned()
    inst.store.configuration["installed"]["client_id"] = "replacement.apps.googleusercontent.com"
    requests, posts = len(inst.api.requests), len(inst.api.token_posts)
    with pytest.raises(RemoteError, match="Original OAuth client"):
        inst.run(command, interactive=no_browser)
    assert len(inst.api.requests) == requests and len(inst.api.token_posts) == posts


def test_rotated_secret_same_client_id_is_the_only_tolerated_change(tmp_path):
    inst = Installation(tmp_path).provisioned()
    inst.store.configuration["installed"]["client_secret"] = "rotated-secret"
    assert inst.run("inspect").startswith("READ_ONLY_OK")
    assert inst.store.saved["client_id"] == CLIENT_ID


# --- Folder dan izin ---------------------------------------------------------------------------

FOLDER_FAULTS = {
    "wrong_id": {"id": "other-folder"},
    "moved": {"parents": ["other-parent"]},
    "two_parents": {"parents": [ROOT, "other-parent"]},
    "trashed": {"trashed": True},
    "not_folder": {"mimeType": "application/octet-stream"},
    "not_owned": {"ownedByMe": False},
    "shared_flag": {"shared": True},
    "shared_drive": {"driveId": "0AAshared"},
    "other_owner": {"owners": [{"permissionId": "intruder"}]},
    "co_owner": {"owners": [{"permissionId": OWNER}, {"permissionId": "intruder"}]},
}

PERMISSION_FAULTS = {
    "anyone_reader": [{"id": OWNER, "type": "user", "role": "owner"}, {"id": "anyone", "type": "anyone", "role": "reader"}],
    "domain": [{"id": OWNER, "type": "user", "role": "owner"}, {"id": "d", "type": "domain", "role": "reader"}],
    "writer": [{"id": OWNER, "type": "user", "role": "owner"}, {"id": "u2", "type": "user", "role": "writer"}],
    "transferred": [{"id": "intruder", "type": "user", "role": "owner"}],
    "owner_as_writer": [{"id": OWNER, "type": "user", "role": "writer"}],
    "group_owner": [{"id": OWNER, "type": "group", "role": "owner"}],
    "deleted_owner": [{"id": OWNER, "type": "user", "role": "owner", "deleted": True}],
    "empty": [],
}


def _apply_folder_fault(inst, fault):
    if fault in FOLDER_FAULTS:
        inst.api.folder_override = FOLDER_FAULTS[fault]
    elif fault == "paginated":
        inst.api.permissions[inst.store.saved["folder"]] = {
            "permissions": [{"id": OWNER, "type": "user", "role": "owner"}], "nextPageToken": "more"}
    else:
        inst.api.permissions[inst.store.saved["folder"]] = {"permissions": PERMISSION_FAULTS[fault]}


@pytest.mark.parametrize("fault", [*FOLDER_FAULTS, *PERMISSION_FAULTS, "paginated"])
@pytest.mark.parametrize("command", ["upload", "interrupt", "inspect", "reconcile", "refresh", "reauthorize"])
def test_folder_identity_privacy_and_ownership_enforced(tmp_path, fault, command):
    inst = Installation(tmp_path).provisioned()
    inst.store.saved["token"]["expires"] = 0  # refresh path re-validates the folder too
    _apply_folder_fault(inst, fault)
    mutations = list(inst.api.mutations)
    with pytest.raises(RemoteError):
        inst.run(command)
    assert inst.api.mutations == mutations


@pytest.mark.parametrize("fault", ["anyone_reader", "transferred", "writer"])
def test_published_object_sharing_or_ownership_change_detected(tmp_path, fault):
    inst = Installation(tmp_path).provisioned()
    assert inst.run("upload") == "SYNTHETIC_SHA256_VERIFIED"
    target = inst.store.saved["plan"]["ids"]["multi-chunk"]
    inst.api.permissions[target] = {"permissions": PERMISSION_FAULTS[fault]}
    for command in ("reconcile", "inspect", "reauthorize"):
        with pytest.raises(RemoteError, match="owner"):
            inst.run(command)


def test_shared_pending_folder_blocks_provision_completion(tmp_path):
    inst = Installation(tmp_path)
    inst.run("authorize")
    inst.api.crash_after = lambda method, path: method == "POST" and path == "/drive/v3/files"
    from iqa_fixtures import Crash
    with pytest.raises(Crash):
        inst.run("provision")
    inst.api.folder_override = {"shared": True}
    with pytest.raises(RemoteError):
        inst.run("provision")
    with pytest.raises(RemoteError):
        inst.run("inspect")
    assert "folder" not in inst.store.saved


# --- Rebinding --------------------------------------------------------------------------------

def test_no_silent_folder_rebinding(tmp_path):
    inst = Installation(tmp_path).provisioned()
    folder = inst.store.saved["folder"]
    mutations = list(inst.api.mutations)
    with pytest.raises(RemoteError, match="already pinned"):
        inst.run("provision")
    assert inst.api.mutations == mutations
    inst.run("reauthorize")
    inst.run("refresh")
    assert inst.store.saved["folder"] == folder and inst.store.saved["parent"] == ROOT


def test_bound_drive_rejects_config_folder_differing_from_pin(tmp_path):
    inst = Installation(tmp_path).provisioned()
    state = inst.store.load()
    token = next(iter(inst.api.valid))
    drive = diagnostic.BoundDrive(DriveConfig("another-folder", lambda: token), inst.api, state, write=True)
    with pytest.raises(RemoteError, match="binding"):
        drive.allocate()


def test_reauthorization_keeps_original_pins_and_reads_every_byte(tmp_path):
    inst = Installation(tmp_path).provisioned()
    assert inst.run("upload") == "SYNTHETIC_SHA256_VERIFIED"
    pins = {k: deepcopy(inst.store.saved[k]) for k in ("client_id", "email", "owner", "folder", "parent",
                                                        "plan", "reservation", "journal")}
    inst.api.requests.clear()
    assert inst.run("reauthorize") == "REAUTHORIZED_RECONCILED"
    ranges = [(url.split("?")[0].rsplit("/", 1)[-1], rng) for method, url, rng in inst.api.requests if rng]
    for role, file_id in pins["plan"]["ids"].items():
        size = len(inst.api.objects[file_id][1])
        covered = sum(int(r.split("-")[1]) - int(r.split("=")[1].split("-")[0]) + 1
                      for fid, r in ranges if fid == file_id)
        assert covered == size, role
    assert {k: inst.store.saved[k] for k in pins} == pins


@pytest.mark.parametrize("fault", ["corrupt_last_byte", "missing", "resized"])
def test_reauthorization_integrity_failure_keeps_previous_grant(tmp_path, fault):
    inst = Installation(tmp_path).provisioned()
    assert inst.run("upload") == "SYNTHETIC_SHA256_VERIFIED"
    before = deepcopy(inst.store.saved)
    target = before["plan"]["ids"]["multi-chunk"]
    if fault == "corrupt_last_byte":
        inst.api.corrupt = lambda path, rng: path.endswith(target) and rng and rng.endswith(f"-{25 * 1024 * 1024 - 1}")
        inst.api.strip_checksum = True
    elif fault == "missing":
        del inst.api.objects[target]
    else:
        meta, payload = inst.api.objects[target]
        inst.api.objects[target] = ({**meta, "size": str(len(payload) - 1)}, payload[:-1])
    with pytest.raises(RemoteError):
        inst.run("reauthorize")
    assert inst.store.saved == before


# --- Batas otorisasi perintah -------------------------------------------------------------------

@pytest.mark.parametrize("phase", ["new", "provisioned", "interrupted", "published"])
def test_read_only_commands_issue_no_drive_mutation(tmp_path, phase):
    inst = Installation(tmp_path)
    if phase != "new":
        inst.provisioned()
    if phase == "interrupted":
        try:
            inst.run("interrupt")
        except diagnostic.Interrupted:
            pass
    if phase == "published":
        inst.run("upload")
    mutations = list(inst.api.mutations)
    commands = ("preflight",) if phase == "new" else READ_ONLY
    for command in commands:
        inst.store.saved.get("token", {})["expires"] = 0  # force refresh+validate on each read
        result = inst.run(command)
        assert result in {"OFFLINE_PREFLIGHT_OK", "READ_ONLY_RECONCILED", "REFRESH_VERIFIED",
                          "REAUTHORIZED_RECONCILED"} or result.startswith("READ_ONLY_OK")
    assert inst.api.mutations == mutations


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("url", [f"{API}/files", f"{API}/files/x", f"{API}/files/x/permissions",
                                 "https://www.googleapis.com/upload/drive/v3/files?upload_id=x",
                                 f"{API}/files/generateIds"])
def test_read_only_bound_drive_refuses_every_mutation_shape(tmp_path, method, url):
    inst = Installation(tmp_path).provisioned()
    state = inst.store.load()
    calls = []
    drive = diagnostic.BoundDrive(DriveConfig(state["folder"], lambda: calls.append(1) or "t"),
                                  lambda *a, **k: calls.append(2), state, write=False)
    with pytest.raises(RemoteError, match="Read-only"):
        drive.request(method, url)
    with pytest.raises(RemoteError, match="Read-only"):
        drive.request("GET", f"{API}/files/generateIds")
    assert not calls


@pytest.mark.parametrize("command", list(GRANTS))
@pytest.mark.parametrize("grant", [None, "", "approve", "write_synthetic", *GRANTS.values()])
def test_write_commands_require_their_own_exact_grant(tmp_path, command, grant):
    inst = Installation(tmp_path)
    inst.run("authorize")
    requests = len(inst.api.requests)
    saves = inst.store.saves
    if grant == GRANTS[command]:
        return
    with pytest.raises(RemoteError, match="explicit authorization"):
        inst.run(command, grant=grant)
    assert len(inst.api.requests) == requests and inst.store.saves == saves


def test_cli_grant_parsing_matches_run_gate(monkeypatch, capsys):
    import scripts.low_storage.drive_diagnostic as module
    monkeypatch.setattr(module, "WindowsStore", lambda *_a: pytest.fail("store opened without grant"))
    for argv in (["upload"], ["upload", "--approve", "CREATE_PRIVATE_ROOT"], ["resume", "--approve", "WRITE_SYNTHETIC"],
                 ["provision", "--approve", "RESUME_SYNTHETIC"]):
        monkeypatch.setattr("sys.argv", ["diagnostic", *argv])
        assert module.main() == 2
    assert capsys.readouterr().err.count("DIAGNOSTIC_REFUSED") == 4
    for argv in (["delete"], ["acquire"], ["upload", "--approve", "DELETE_SOURCE"], ["inspect", "--data", "x"]):
        monkeypatch.setattr("sys.argv", ["diagnostic", *argv])
        with pytest.raises(SystemExit):
            module.main()


def test_command_surface_is_exactly_the_ten_reviewed_commands():
    tree = ast.parse((CANDIDATE / "scripts/low_storage/drive_diagnostic.py").read_text())
    choices = None
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "choices" and isinstance(node.value, ast.Tuple):
            values = [elt.value for elt in node.value.elts if isinstance(elt, ast.Constant)]
            if "preflight" in values:
                choices = values
    assert sorted(choices) == sorted(["preflight", "authorize", "inspect", "provision", "upload", "interrupt",
                                      "resume", "refresh", "reauthorize", "reconcile"])
    assert set(GRANTS) == {"provision", "upload", "interrupt", "resume"}
    assert len(set(GRANTS.values())) == 4


def test_no_acquisition_deletion_or_source_paths_reachable():
    forbidden_calls = {"unlink", "rmtree", "remove", "rmdir", "delete_source", "trash_file"}
    forbidden_imports = ("download_", "jforex", "acquire", "broker", "histdata", "mt5_history_export")
    for name in ("drive_diagnostic.py", "oauth_windows.py"):
        tree = ast.parse((CANDIDATE / "scripts/low_storage" / name).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr not in forbidden_calls, (name, node.attr)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                module = getattr(node, "module", "") or ""
                names = [alias.name for alias in node.names]
                for item in [module, *names]:
                    if item == "scripts.mt5_history_export":
                        assert names == ["private_root"], (name, names)
                        continue
                    assert not any(word in item.lower() for word in forbidden_imports if word != "mt5_history_export")


def test_diagnostic_archive_ignores_any_supplied_partition_or_roots(tmp_path):
    inst = Installation(tmp_path).provisioned()
    for role, payload in (("empty", b""), ("one-byte", b"X"), ("multi-chunk", b"X" * diagnostic.FIXTURE_BYTES)):
        (tmp_path / f"fixture-{role}.bin").write_bytes(payload)
    elsewhere = tmp_path.parent / "elsewhere"
    elsewhere.mkdir(exist_ok=True)
    (elsewhere / "historical.csv").write_text("2026-01-01,1,2,3,4\n")
    archive = diagnostic.DiagnosticArchive(None, inst.store, inst.store.load(), inst.admission)
    key, items = archive._inputs(elsewhere, {"anything": "x"}, [elsewhere])
    assert [Path(p).parent for _r, p, _i in items] == [tmp_path] * 3
    assert [r for r, _p, _i in items] == ["empty", "one-byte", "multi-chunk"]
    with pytest.raises(PermissionError):
        archive.delete_source(elsewhere / "historical.csv")


def test_write_mode_mutation_methods_are_limited(tmp_path):
    """Pertahanan berlapis: mode tulis hanya perlu POST (dua endpoint), PUT sesi dan generateIds."""
    inst = Installation(tmp_path).provisioned()
    state = inst.store.load()
    token = next(iter(inst.api.valid))
    drive = diagnostic.BoundDrive(DriveConfig(state["folder"], lambda: token), inst.api, state, write=True)
    for url in (f"{API}/files/x/permissions", f"{API}/files/x/copy"):
        with pytest.raises(RemoteError, match="write endpoint"):
            drive.request("POST", url)


@pytest.mark.xfail(strict=True, reason="IQA-OAUTH-04: BoundDrive mode tulis tidak membatasi PATCH/DELETE")
@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_write_mode_refuses_patch_and_delete(tmp_path, method):
    inst = Installation(tmp_path).provisioned()
    state = inst.store.load()
    token = next(iter(inst.api.valid))
    drive = diagnostic.BoundDrive(DriveConfig(state["folder"], lambda: token), inst.api, state, write=True)
    before = list(inst.api.mutations)
    try:
        drive.request(method, f"{API}/files/{state['folder']}", (200, 204, 404))
    except RemoteError as error:
        assert "write endpoint" in str(error) or "Read-only" in str(error)
    assert inst.api.mutations == before


def test_full_flows_never_issue_patch_delete_or_permission_writes(tmp_path):
    inst = Installation(tmp_path).provisioned()
    try:
        inst.run("interrupt")
    except diagnostic.Interrupted:
        pass
    inst.run("resume")
    inst.run("reauthorize")
    inst.run("reconcile")
    methods = {m for m, _p in inst.api.mutations}
    assert methods <= {"GET", "POST", "PUT"}
    assert not [p for m, p in inst.api.mutations if p.endswith("/permissions") or p.endswith("/copy")]


# --- Kapasitas ---------------------------------------------------------------------------------

def test_cloud_reserve_boundary_is_exact_and_precedes_mutation(tmp_path):
    inst = Installation(tmp_path)
    inst.run("authorize")
    reserve = 50 * 10**9 + diagnostic.TOTAL_REMOTE
    inst.api.quota = reserve - 1
    with pytest.raises(StorageError, match="Cloud"):
        inst.run("provision")
    assert not inst.api.mutations
    with pytest.raises(StorageError, match="Cloud"):
        inst.run("inspect")
    inst.api.quota = reserve
    assert inst.run("provision") == "PRIVATE_ROOT_PINNED"


def test_cloud_reserve_rechecked_before_transfer_and_mid_window(tmp_path):
    inst = Installation(tmp_path).provisioned()
    inst.api.quota = 50 * 10**9 + diagnostic.TOTAL_REMOTE - 1
    mutations = list(inst.api.mutations)
    with pytest.raises(StorageError):
        inst.run("upload")
    assert inst.api.mutations == mutations and "reservation_id" not in inst.store.saved
    inst.api.quota = 390_190_000_000
    try:
        inst.run("interrupt")
    except diagnostic.Interrupted:
        pass
    inst.api.quota = 50 * 10**9 + 1
    with pytest.raises(StorageError):
        inst.run("resume")
    inst.api.quota = 390_190_000_000
    assert inst.run("resume") == "SYNTHETIC_SHA256_VERIFIED"


@pytest.mark.parametrize("command", ["preflight", "inspect", "refresh", "reconcile", "reauthorize", "provision",
                                     "upload"])
def test_local_reserve_refuses_before_state_or_network(tmp_path, command):
    inst = Installation(tmp_path)
    inst.run("authorize")
    inst.free_local = 20 * 10**9 - 1
    requests = len(inst.api.requests)
    with pytest.raises(StorageError, match="reserve"):
        inst.run(command, interactive=no_browser)
    assert len(inst.api.requests) == requests
    inst.free_local = 20 * 10**9
    assert inst.run("preflight") == "OFFLINE_PREFLIGHT_OK"


def test_local_fixture_write_counts_budget_and_reserve(tmp_path):
    inst = Installation(tmp_path).provisioned()
    inst.free_local = 20 * 10**9 + diagnostic.FIXTURE_BYTES  # system and staging are one volume here
    with pytest.raises(StorageError):
        inst.run("upload")
    assert not (tmp_path / "fixture-multi-chunk.bin").exists()
