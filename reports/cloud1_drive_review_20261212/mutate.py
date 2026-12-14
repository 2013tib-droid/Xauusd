"""Mutation testing independen Cloud 1 atas drive_diagnostic.py (snapshot 3cbd8a6).

Pemakaian: python mutate.py <repo_root> <python>
Setiap mutan: satu penggantian teks persis-sekali; berkas dipulihkan sesudahnya.
Suite: tiga berkas tes Drive yang dijalankan CI low-storage (tanpa -x).
"""
import subprocess, sys, pathlib

root = pathlib.Path(sys.argv[1]); py = sys.argv[2]
src = root / "scripts/low_storage/drive_diagnostic.py"
SUITE = ["scripts/low_storage/test_drive_diagnostic.py", "scripts/low_storage/test_oa_nat_02_session_url.py",
         "scripts/low_storage/test_drive_diagnostic_restore.py"]
M = [
 # --- guard OA-NAT-02 ---
 ("G01 no-scheme", '(parsed.scheme, parsed.netloc, parsed.path) != ("https", "www.googleapis.com", "/upload/drive/v3/files")',
  '(parsed.netloc, parsed.path) != ("www.googleapis.com", "/upload/drive/v3/files")'),
 ("G02 no-netloc", '(parsed.scheme, parsed.netloc, parsed.path) != ("https", "www.googleapis.com", "/upload/drive/v3/files")',
  '(parsed.scheme, parsed.path) != ("https", "/upload/drive/v3/files")'),
 ("G03 no-path", '(parsed.scheme, parsed.netloc, parsed.path) != ("https", "www.googleapis.com", "/upload/drive/v3/files")',
  '(parsed.scheme, parsed.netloc) != ("https", "www.googleapis.com")'),
 ("G04 no-fragment", "            or parsed.fragment:\n        return False", "            :\n        return False"),
 ("G05 non-strict-parse", "strict_parsing=True", "strict_parsing=False"),
 ("G06 drop-blank-values", "keep_blank_values=True", "keep_blank_values=False"),
 ("G07 no-dup-check", "len(query) != len(pairs) or ", ""),
 ("G08 upload-id-optional", ' or "upload_id" not in query \\', ' \\'),
 ("G09 unknown-key-allowed", " \\\n            or set(query) - SESSION_OPAQUE - set(SESSION_ECHOED):", ":"),
 ("G10 no-echo-check", "return all(query[key] == value for key, value in SESSION_ECHOED.items() if key in query) \\\n        and ",
  "return "),
 ("G11 no-opaque-check", "\\\n        and all(OPAQUE_VALUE.fullmatch(query[key]) for key in SESSION_OPAQUE if key in query)", ""),
 ("G12 opaque-allow-empty", r'r"[\x21-\x7e]{1,4096}"', r'r"[\x21-\x7e]{0,4096}"'),
 ("G13 opaque-no-max", r'r"[\x21-\x7e]{1,4096}"', r'r"[\x21-\x7e]{1,}"'),
 ("G14 opaque-allow-space", r'r"[\x21-\x7e]{1,4096}"', r'r"[\x20-\x7e]{1,4096}"'),
 ("G15 opaque-search-not-full", "OPAQUE_VALUE.fullmatch(query[key])", "OPAQUE_VALUE.match(query[key])"),
 ("G16 guard-disabled", 'if method == "PUT" and not session_endpoint(url):', 'if False and method == "PUT" and not session_endpoint(url):'),
 ("G17 echo-allows-missing-upload-type", 'SESSION_OPAQUE = {"upload_id", "session_crd", "upload_protocol"}',
  'SESSION_OPAQUE = {"upload_id", "session_crd", "upload_protocol", "uploadType"}'),
 # --- restore ---
 ("R01 no-published-check", '    if not state.get("published"):\n        raise RemoteError("Nothing published to restore")\n', ""),
 ("R02 no-absolute-check", "not target.is_absolute() or os.path.lexists(target)", "os.path.lexists(target)"),
 ("R03 no-exists-check", "not target.is_absolute() or os.path.lexists(target)", "not target.is_absolute()"),
 ("R04 no-store-equal", "if parent == root or root in parent.parents:", "if root in parent.parents:"),
 ("R05 no-store-nested", "if parent == root or root in parent.parents:", "if parent == root:"),
 ("R06 no-git-check", "parent = private_root(target.parent.resolve(strict=True))", "parent = target.parent.resolve(strict=True)"),
 ("R07 no-record-id-check", 'or record["id"] != state["plan"]["ids"][role] ', ""),
 ("R08 no-version-check", ' or not str(record.get("version", "")).isdigit()\n', "\n"),
 ("R09 no-local-size-check", "or local.stat().st_size != record[\"bytes\"] or digest(local) != record[\"sha256\"]",
  "or digest(local) != record[\"sha256\"]"),
 ("R10 no-local-digest-check", "or local.stat().st_size != record[\"bytes\"] or digest(local) != record[\"sha256\"]",
  "or local.stat().st_size != record[\"bytes\"]"),
 ("R11 mkdir-exist-ok", "    target.mkdir()\n", "    target.mkdir(exist_ok=True)\n"),
 ("R12 empty-skip-match", "            drive.match(record)\n            with path.open(\"xb\"):", "            with path.open(\"xb\"):"),
 ("R13 empty-open-w", 'with path.open("xb"):', 'with path.open("wb"):'),
 ("R14 no-final-recheck", '        if path.stat().st_size != record["bytes"] or digest(path) != record["sha256"]:\n            raise RemoteError("Restored data checksum mismatch")\n', ""),
 ("R15 restore-no-grant", 'if command == "restore" and (grant != RESTORE_GRANT or target is None):', 'if command == "restore" and target is None:'),
 ("R16 restore-with-write", 'write=command in WRITE_GRANTS,', 'write=command in WRITE_GRANTS or command == "restore",'),
 ("R17 skip-publication", '    expected.append(("publication", store.root / f"{key}.archive.json"))\n', ""),
]
orig = src.read_text()
out = []
ONLY = set(sys.argv[3:])
for name, old, new in M:
    if ONLY and name.split()[0] not in ONLY: continue
    if orig.count(old) != 1:
        out.append(f"{name}: INVALID (pattern count {orig.count(old)})"); continue
    src.write_text(orig.replace(old, new))
    try:
        r = subprocess.run([py, "-m", "pytest", "-q", "-p", "no:cacheprovider", *SUITE], cwd=root,
                           capture_output=True, text=True, timeout=900)
        last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
        out.append(f"{name}: {'KILLED' if r.returncode else 'SURVIVED'} :: {last}")
    finally:
        src.write_text(orig)
    print(out[-1], flush=True)
