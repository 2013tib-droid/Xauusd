"""Verify a locally downloaded GitHub Actions archive without extracting it."""
import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


SHA = "4bd69794a792ead5ed370f341908aa7bd6c6b0c4"
DIGEST = "b9d394bb921dbe095ea94817bad8f2251f1fd03460361e4543ce2bcd97794f14"
JUNIT = {
    "phase-05c-r5-regression.xml": (882, 5, 0),
    "phase-05c-r3-characterizations.xml": (5, 0, 0),
    "phase-05c-r4-delta.xml": (0, 0, 5),
}
COMPARISONS = {
    "test_blocked_recovery_does_not_put_capture_in_worker_cooldown": "assert None is False",
    "test_quarter_second_configuration_is_rejected_before_connection": "DID NOT RAISE",
    "test_open_legacy_handle_cannot_publish_after_policy_activation": "DID NOT RAISE",
    "test_worker_exposes_latency_segments": "StopIteration",
    "test_bad_payload_does_not_latch_supervisor_clock[future]": "UNTRUSTED",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify(path):
    assert sha256(path.read_bytes()) == DIGEST
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert archive.read("phase-05c-r5-head.txt").decode().strip() == SHA
        sums = dict(line.split()[::-1] for line in
                    archive.read("phase-05c-r5-junit.sha256").decode().splitlines())
        assert set(sums) == set(JUNIT)
        summary = {}
        for name, expected in JUNIT.items():
            contents = archive.read(name)
            assert sha256(contents) == sums[name]
            cases = ET.fromstring(contents).findall(".//testcase")
            assert len(cases) == len({(c.attrib["classname"], c.attrib["name"]) for c in cases})
            failures = {case.attrib["name"]: case.find("failure").text
                        for case in cases if case.find("failure") is not None}
            skipped = [case for case in cases if case.find("skipped") is not None]
            assert not any(case.find("error") is not None for case in cases)
            assert (len(cases)-len(skipped)-len(failures), len(skipped), len(failures)) == expected
            if expected[1]:
                assert all("R3 " in case.find("skipped").attrib["message"] for case in skipped)
            if expected[2]:
                assert failures.keys() == COMPARISONS.keys()
                assert all(fragment in failures[test] for test, fragment in COMPARISONS.items())
            summary[name] = {"pass": expected[0], "skip": expected[1], "fail": expected[2],
                             "sha256": sums[name]}
        identities = []
        for revision in ("r4", "r5"):
            ids = [line for line in archive.read(f"{revision}-identities.txt").decode().splitlines()
                   if line.startswith(("tests/", "scripts/")) and "::" in line]
            assert len(ids) == len(set(ids))
            identities.append(set(ids))
        baseline, candidate = identities
        assert len(baseline) == 873 and baseline <= candidate
        added = sorted(candidate-baseline)
        assert len(added) == 14 and all("test_phase_05c_r5_isolation.py::" in item for item in added)
        assert len(candidate) == sum(JUNIT["phase-05c-r5-regression.xml"])
        return {"candidate": SHA, "archive_sha256": DIGEST, "junit": summary,
                "retained_r4_identities": len(baseline), "added_identities": added,
                "archive_member_sha256": {name: sha256(archive.read(name)) for name in archive.namelist()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.archive), indent=2, sort_keys=True))
