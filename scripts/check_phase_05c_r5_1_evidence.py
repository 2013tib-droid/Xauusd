"""Check test retention, historical skips and the expected comparison failures."""

from pathlib import Path
from subprocess import check_output
import sys
from xml.etree import ElementTree

from check_phase_05c_r5_freeze import identities


BASE = "4bd69794a792ead5ed370f341908aa7bd6c6b0c4"
ALLOWED = {
    ".github/workflows/phase-05c-r5-1.yml",
    "scripts/check_phase_05c_r5_1_evidence.py",
    "tests/realtime/test_phase_05c_r5_1_publication.py",
    "xauusd/realtime/market_data/tick_capture.py",
    "xauusd/realtime/market_data/tick_journal.py",
    *(f"reports/PHASE_05C_R5_1_{name}" for name in (
        "FINDING_RESOLUTION.json", "REMEDIATION_REPORT.md", "TEST_REPORT.md",
    )),
}
ORIGINAL_VARIANTS = {
    f"test_publication_after_watchdog_expires[{point}]": "assert bounds(path)"
    for point in ("before_transaction", "during_transaction")
}
R5_FAILURES = {
    **{f"test_foreground_transaction_deadline[{point}]": "assert bounds(path) == before"
       for point in ("begin", "lock", "staged", "precommit", "equal")},
    "test_in_flight_commit_overrun_is_ineligible": "assert before_fault == []",
}
HISTORICAL = {
    "test_backward_500ms_step_during_poll_sleep_is_accepted_limitation",
    "test_cumulative_sub_tolerance_forward_steps_are_unbounded_limitation",
    "test_self_attestation_from_wrong_local_clock_is_accepted_limitation",
    "test_capture_cli_requires_trusted_utc_and_evidence",
    "test_in_process_restart_without_attestation_accepts_stepped_clock_limitation",
}


def cases(path):
    return ElementTree.parse(path).findall(".//testcase")


def check_probes(path, count, expected):
    results = cases(path)
    assert len(results) == count, path
    failures = {}
    for case in results:
        assert case.find("skipped") is None and case.find("error") is None, (path, case.attrib)
        failure = case.find("failure")
        if failure is not None:
            failures[case.attrib["name"]] = failure.text
    assert failures.keys() == expected.keys(), (path, failures.keys())
    for name, fragment in expected.items():
        assert fragment in failures[name], (path, name)


def main(mode, directory):
    root = Path(directory)
    if mode == "identities":
        changed = set(check_output(["git", "diff", "--name-only", BASE, "HEAD"], text=True).splitlines())
        assert not {name for name in changed - ALLOWED if not name.startswith("qa/phase_05c_r5/")}
        baseline = identities(root / "r5-identities.txt")
        candidate = identities(root / "r5-1-identities.txt")
        assert len(baseline) == 887 and baseline <= candidate, sorted(baseline - candidate)
        print(f"Retained {len(baseline)} R5 identities and added {len(candidate - baseline)}")
    elif mode == "probes":
        check_probes(root / "r5-independent.xml", 19, {})
        check_probes(root / "r5-1-independent.xml", 19, ORIGINAL_VARIANTS)
        check_probes(root / "r5-publication.xml", 8, R5_FAILURES)
        check_probes(root / "r5-1-publication.xml", 8, {})
    elif mode == "skips":
        historical = cases(root / "phase-05c-r3-characterizations.xml")
        assert {case.attrib["name"] for case in historical} == HISTORICAL
        assert all(len(case) == 0 for case in historical)
        regression = cases(root / "phase-05c-r5-1-regression.xml")
        skipped = [case for case in regression if case.find("skipped") is not None]
        assert {case.attrib["name"] for case in skipped} == HISTORICAL
        assert len(skipped) == len(HISTORICAL)
        assert all("R3 " in case.find("skipped").attrib["message"] for case in skipped)
    else:
        raise SystemExit(f"Unknown verification mode {mode}")


if __name__ == "__main__":
    main(*sys.argv[1:])
