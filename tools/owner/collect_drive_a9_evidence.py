"""Read-only supplemental checksum evidence for the existing synthetic A9 restore.

No Drive access, upload, restore, deletion or file creation. Prints JSON only;
this is a new local observation, not the original 15 Dec transcript.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from datetime import datetime, timezone

EXPECTED_SIZES = [0, 1, 853, 26214400]
TARGET = 'restore-mas-a-a'


class Refused(Exception):
    pass


def checked_stat(path, kind):
    s = path.lstat()
    if (stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400
            or not kind(s.st_mode)):
        raise Refused('UNEXPECTED_FILE_TYPE')
    return s


def fingerprint(s):
    # A9-WIN-01: on Windows CPython 3.12, lstat() puts the creation time in st_ctime while
    # fstat() puts the change time there, so the two never agree after an overwrite.
    # st_birthtime_ns is consistent across both; dev/ino/size/mtime still catch changes.
    third_time = s.st_birthtime_ns if os.name == 'nt' else s.st_ctime_ns
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, third_time


def collect(target):
    # Refuse junctions/reparse points, symlinks, and anything beyond the exact fixture shape.
    if target.name != TARGET or not target.is_absolute():
        raise Refused('UNEXPECTED_TARGET')
    for parent in reversed(target.parents):
        checked_stat(parent, stat.S_ISDIR)
    checked_stat(target, stat.S_ISDIR)
    marker = target.with_name(TARGET + '.RESTORE_INCOMPLETE')
    if os.path.lexists(marker):
        raise Refused('INCOMPLETE_MARKER_PRESENT')
    entries = sorted(target.iterdir())
    planned = []
    for entry in entries:
        s = checked_stat(entry, stat.S_ISREG)
        if entry.name == '.capture.lock' and s.st_size == 1:
            continue  # existing tool lock, never read
        if not re.fullmatch(r'[0-9a-f]{64}', entry.name):
            raise Refused('UNEXPECTED_FILE_NAME')
        planned.append((entry, s))
    if sorted(s.st_size for _, s in planned) != EXPECTED_SIZES:
        raise Refused('UNEXPECTED_FIXTURE_SIZE_OR_COUNT')
    rows = []
    for entry, before in planned:
        digest = hashlib.sha256()
        with entry.open('rb') as stream:
            if fingerprint(os.fstat(stream.fileno())) != fingerprint(before):
                raise Refused('FILE_CHANGED')
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
            if fingerprint(os.fstat(stream.fileno())) != fingerprint(before):
                raise Refused('FILE_CHANGED')
        if fingerprint(checked_stat(entry, stat.S_ISREG)) != fingerprint(before):
            raise Refused('FILE_CHANGED')
        actual = digest.hexdigest()
        rows.append({'expected_sha256': entry.name, 'actual_sha256': actual,
                     'bytes': before.st_size, 'match': actual == entry.name})
    if sorted(target.iterdir()) != entries or os.path.lexists(marker):
        raise Refused('TARGET_CHANGED')
    return {'schema': 1, 'kind': 'A9_SUPPLEMENTAL_LOCAL_REHASH',
            'observed_utc_host_clock': datetime.now(timezone.utc).isoformat(),
            'clock_trust': 'UNVERIFIED_B22', 'original_transcript': False,
            'fixture_files': len(rows), 'total_bytes': sum(r['bytes'] for r in rows),
            'incomplete_marker': False, 'files': rows,
            'result': 'MATCH' if all(r['match'] for r in rows) else 'MISMATCH'}


def main():
    try:
        if os.name != 'nt' or len(sys.argv) != 1:
            raise Refused('WINDOWS_OWNER_HOST_ONLY_NO_ARGUMENTS')
        local = Path(os.environ['LOCALAPPDATA'])
        result = collect(local / 'QuantLab' / TARGET)
        print(json.dumps(result, sort_keys=True))
        return 0 if result['result'] == 'MATCH' else 1
    except Refused as exc:
        print(json.dumps({'result': 'REFUSED', 'reason': str(exc)}))
    except (KeyError, OSError):
        print(json.dumps({'result': 'REFUSED', 'reason': 'MISSING_OR_UNREADABLE_TARGET'}))
    return 2


if __name__ == '__main__':
    sys.exit(main())
