"""Apply single source mutants to the OAuth candidate and score both suites."""
import json, re, subprocess, sys
from pathlib import Path

# Usage: python mutate_oauth.py <checkout 81fde6f>
O = "scripts/low_storage/oauth_windows.py"
D = "scripts/low_storage/drive_diagnostic.py"
MUTANTS = {
 "M01 callback state check removed": (O, "or not hmac.compare_digest(received[0], state)", "or False"),
 "M02 callback Host check removed": (D.replace("drive_diagnostic", "oauth_windows"), 'or self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]', "or False"),
 "M03 denial accepted before state": (O, '    received = args.get("state", [])', '    if "error" in args: raise AuthorizationExpired("x")\n    received = args.get("state", [])'),
 "M04 initial grant scope may be omitted": (O, 'scope = body.get("scope", previous and previous.get("scope"))', 'scope = body.get("scope", SCOPE)'),
 "M05 scope check removed": (O, "if (scope != SCOPE or", "if (False or"),
 "M06 token_type check removed": (O, 'or body.get("token_type", "").lower() != "bearer"', ""),
 "M07 expires type check weakened": (O, "type(seconds) is not int", "not isinstance(seconds, int)"),
 "M08 refresh persisted after use (no save)": (O, "        self.store.save(updated)\n        self.state.update(updated)\n\n    def __call__", "        self.state.update(updated)\n\n    def __call__"),
 "M09 refresh lock removed": (O, "        with self.lock:\n            token = self.state.get(\"token\")", "        if True:\n            token = self.state.get(\"token\")"),
 "M10 invalidate no-op": (O, '            token = {**self.state["token"], "expires": 0}', '            token = {**self.state["token"]}'),
 "M11 auth_uri pin removed": (O, 'item["auth_uri"] != AUTH or ', ""),
 "M12 token validate skipped": (O, '        self.validate(token["access"])', '        pass'),
 "M13 read-only guard removed": (D, "if mutation and not self.write:", "if False:"),
 "M14 account check before mutation removed": (D, '            account(self, self.state["email"], self.state["owner"])\n            if self.state.get("folder"):', '            if self.state.get("folder"):'),
 "M15 permission id pin ignored": (D, 'expected_id is not None and permission_id != expected_id', 'False'),
 "M16 shared flag ignored": (D, 'or info.get("ownedByMe") is not True or info.get("shared") is not False', 'or info.get("ownedByMe") is not True'),
 "M17 owner_only skipped": (D, "                or info.get(\"driveId\") or info.get(\"owners\") != [{\"permissionId\": self.state[\"owner\"]}]):\n            raise RemoteError(\"Archive folder identity or privacy could not be verified\")\n        self.owner_only(folder)", "                or info.get(\"driveId\") or info.get(\"owners\") != [{\"permissionId\": self.state[\"owner\"]}]):\n            raise RemoteError(\"Archive folder identity or privacy could not be verified\")"),
 "M18 PUT session path check removed": (D, 'if (parsed.path != "/upload/drive/v3/files" or not query.get("upload_id")', 'if (False'),
 "M19 write grant check removed": (D, "    if command in WRITE_GRANTS and grant != WRITE_GRANTS[command]:\n        raise RemoteError(\"Separate explicit authorization required for this write\")\n    admission.check(0)", "    admission.check(0)"),
 "M20 client switch allowed": (D, 'if state and state.get("client_id") != client_id:', "if False:"),
 "M21 401 does not invalidate": (D, "                self.provider.invalidate()", "                pass"),
 "M22 duplicate object check removed": (D, '        if found is not None and found["id"] != file_id:\n            raise RemoteError("Duplicate archive object identity")', ''),
 "M23 re-authorize on existing install allowed": (D, "if state or not expected_email", "if not expected_email"),
 "M24 folder parent unchecked": (D, 'or info.get("parents") != [self.state["parent"]]', ''),
}
root = Path(sys.argv[1]); suites = {"implementer": "scripts/low_storage/test_drive_diagnostic.py",
          "independent": str(Path(__file__).resolve().parent / "test_oauth_iqa.py")}
results = {}
base = {}
for name, (path, old, new) in MUTANTS.items():
    p = root / path; src = base.setdefault(path, p.read_text())
    assert src.count(old) == 1, (name, src.count(old))
    p.write_text(src.replace(old, new))
    try:
        runs = {s: subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", t],
                                           cwd=root, capture_output=True, text=True, env={**__import__("os").environ, "IQA_CANDIDATE_ROOT": str(root)}) for s, t in suites.items()}
        for suite, run in runs.items():
            assert run.returncode == 0 or (run.returncode == 1 and re.search(r"\b[1-9]\d* failed\b", run.stdout)), (
                name, suite, run.stdout, run.stderr)
        results[name] = {suite: run.returncode == 1 for suite, run in runs.items()}
    finally:
        p.write_text(src)
ctrl = {s: subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", t], cwd=root,
                          capture_output=True, env={**__import__("os").environ, "IQA_CANDIDATE_ROOT": str(root)}).returncode for s, t in suites.items()}
print(json.dumps({"control_exit": ctrl, "results": results}, indent=1))
for s in suites: print(s, sum(r[s] for r in results.values()), "/", len(results))
print("union", sum(any(r.values()) for r in results.values()), "/", len(results))
