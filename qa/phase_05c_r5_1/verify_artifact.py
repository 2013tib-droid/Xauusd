"""Independently verify hosted artifact 15804591352 for the R5.1 candidate.

Usage: python -I verify_artifact.py artifact.zip
Reads only the ZIP; never executes its contents. Prints a JSON summary; exits non-zero on mismatch.
"""
import hashlib
import io
import json
import sys
import zipfile
from xml.etree import ElementTree

CANDIDATE = "5acf8ec6f47be7bd2522b0229818bbb1b7194871"
PROVIDER_DIGEST = "eb4658cf52011b6fe083037022e3e29cb6889a316ab227cca11c53759dd4f045"
SKIPS = {
    "test_backward_500ms_step_during_poll_sleep_is_accepted_limitation",
    "test_cumulative_sub_tolerance_forward_steps_are_unbounded_limitation",
    "test_self_attestation_from_wrong_local_clock_is_accepted_limitation",
    "test_capture_cli_requires_trusted_utc_and_evidence",
    "test_in_process_restart_without_attestation_accepts_stepped_clock_limitation",
}
EXPECTED = {
    "api-isolation.xml": ({"pass": 4}, set()),
    "phase-05c-r3-characterizations.xml": ({"pass": 5}, set()),
    "phase-05c-r4-delta.xml": ({"failure": 5}, {
        "test_blocked_recovery_does_not_put_capture_in_worker_cooldown",
        "test_quarter_second_configuration_is_rejected_before_connection",
        "test_open_legacy_handle_cannot_publish_after_policy_activation",
        "test_worker_exposes_latency_segments",
        "test_bad_payload_does_not_latch_supervisor_clock[future]"}),
    "phase-05c-r5-1-regression.xml": ({"pass": 890, "skipped": 5}, set()),
    "r5-independent.xml": ({"pass": 19}, set()),
    "r5-1-independent.xml": ({"pass": 17, "failure": 2}, {
        "test_publication_after_watchdog_expires[before_transaction]",
        "test_publication_after_watchdog_expires[during_transaction]"}),
    "r5-publication.xml": ({"pass": 2, "failure": 6}, {
        "test_foreground_transaction_deadline[begin]", "test_foreground_transaction_deadline[lock]",
        "test_foreground_transaction_deadline[staged]", "test_foreground_transaction_deadline[precommit]",
        "test_foreground_transaction_deadline[equal]", "test_in_flight_commit_overrun_is_ineligible"}),
    "r5-1-publication.xml": ({"pass": 8}, set()),
}


def cases(data):
    root = ElementTree.fromstring(data)
    for case in root.iter("testcase"):
        status = "pass"
        for child in case:
            if child.tag in ("failure", "error", "skipped"):
                status = child.tag
        yield case.get("name"), status, case


def identities(text):
    return {line for line in text.splitlines() if "::" in line}


def main(path):
    raw = open(path, "rb").read()
    out, problems = {"zip_sha256": hashlib.sha256(raw).hexdigest(), "files": {}}, []
    if out["zip_sha256"] != PROVIDER_DIGEST:
        problems.append("zip digest differs from provider digest")
    z = zipfile.ZipFile(io.BytesIO(raw))
    files = {n: z.read(n) for n in z.namelist()}
    head = files["phase-05c-r5-1-head.txt"].decode().strip()
    out["embedded_head"] = head
    if head != CANDIDATE:
        problems.append("embedded head SHA differs")
    for line in files["phase-05c-r5-1-junit.sha256"].decode().splitlines():
        digest, name = line.split(maxsplit=1)
        ok = hashlib.sha256(files[name]).hexdigest() == digest
        out["files"][name] = {"sha256": digest, "internal_manifest_match": ok}
        if not ok:
            problems.append(f"internal manifest mismatch {name}")
    for name, (counts, failing) in EXPECTED.items():
        seen, failed, skipped = {}, set(), {}
        for case_name, status, case in cases(files[name]):
            seen[status] = seen.get(status, 0) + 1
            if status in ("failure", "error"):
                failed.add(case_name)
            if status == "skipped":
                skipped[case_name] = case.find("skipped").get("message")
        out["files"][name]["counts"] = seen
        if seen != counts:
            problems.append(f"{name} counts {seen} != {counts}")
        if failed != failing:
            problems.append(f"{name} failing set differs: {sorted(failed ^ failing)}")
        if name == "phase-05c-r5-1-regression.xml":
            out["skips"] = skipped
            if set(skipped) != SKIPS:
                problems.append("skip identities differ")
    r5 = identities(files["r5-identities.txt"].decode())
    r51 = identities(files["r5-1-identities.txt"].decode())
    out["identities"] = {"r5": len(r5), "r5_1": len(r51), "retained": len(r5 & r51),
                         "added": sorted(r51 - r5)}
    if not r5 <= r51 or len(r5) != 887 or len(r51) != 895:
        problems.append("R5 identities not fully retained")
    if any(not a.startswith("tests/realtime/test_phase_05c_r5_1_publication.py::") for a in r51 - r5):
        problems.append("unexpected added identities")
    out["problems"] = problems
    print(json.dumps(out, indent=1, sort_keys=True))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
