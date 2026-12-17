"""Small synthetic regression for the read-only A9 evidence helper."""
import hashlib
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('collect_a9', Path(__file__).resolve().parents[1] / 'collect_drive_a9_evidence.py')
a9 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a9)


@pytest.fixture
def target(tmp_path):
    p = tmp_path / a9.TARGET
    p.mkdir()
    for size in a9.EXPECTED_SIZES:
        data = bytes(size)
        (p / hashlib.sha256(data).hexdigest()).write_bytes(data)
    (p / '.capture.lock').write_bytes(b'0')
    return p


def test_match_without_writes(target):
    before = {p.name: p.stat().st_mtime_ns for p in target.iterdir()}
    r = a9.collect(target)
    assert r['result'] == 'MATCH' and r['fixture_files'] == 4 and r['total_bytes'] == 26215254
    assert r['original_transcript'] is False and r['clock_trust'] == 'UNVERIFIED_B22'
    assert {p.name: p.stat().st_mtime_ns for p in target.iterdir()} == before


def test_mismatch_not_pass(target):
    p = next(p for p in target.iterdir() if p.stat().st_size == 853)
    p.write_bytes(b'x' * 853)
    assert a9.collect(target)['result'] == 'MISMATCH'


@pytest.mark.parametrize('kind', ['extra', 'marker', 'link'])
def test_refuse_before_hash(target, kind, monkeypatch):
    if kind == 'extra':
        (target / 'unrelated.txt').write_text('not fixture')
    elif kind == 'marker':
        target.with_name(a9.TARGET + '.RESTORE_INCOMPLETE').mkdir()
    else:
        p = next(p for p in target.iterdir() if p.stat().st_size == 853)
        moved = target.parent / 'outside'
        p.rename(moved)
        try:
            p.symlink_to(moved)
        except OSError:
            pytest.skip('symlink not permitted on host')
    monkeypatch.setattr(a9.hashlib, 'sha256', lambda: pytest.fail('unexpected hash read'))
    with pytest.raises(a9.Refused):
        a9.collect(target)
