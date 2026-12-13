"""Mutasi terarah kode Cloud 2. Jalankan dari root repo: python reports/oa_nat_03_evidence_20261212/mutasi_n.py"""
import shutil, subprocess, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parents[2]
D, L = "scripts/low_storage/drive.py", "scripts/low_storage/drive_reliability.py"
M = [
 ("N1", D, 'raise VersionChanged("Remote object version differs from the pinned version")', 'raise RemoteError("Remote metadata conflicts with archive identity")', "match tanpa klasifikasi"),
 ("N2", D, 'raise VersionChanged("Remote object changed during readback")', 'raise RemoteError("Remote object changed during readback")', "readback akhir tanpa klasifikasi"),
 ("N3", D, 'if record.get("version") and not self.conflicts({**record, "version": None}, info):', 'if record.get("version"):', "drift menelan konflik identitas"),
 ("N4", L, '        elif info is not None:\n            roles[role] = "remote-unpinned"\n        elif record.get("session"):\n            roles[role] = "session-open"', '        elif record.get("session"):\n            roles[role] = "session-open"\n        elif info is not None:\n            roles[role] = "remote-unpinned"', "unconfirmed dianggap incomplete"),
 ("N5", L, '        return index == self.plan.chunk', '        return index == self.plan.chunk + 1', "chunk fault off-by-one"),
 ("N6", L, '        if after != "PUBLISHED":\n            return "FALSE_SUCCESS"', '        if False:\n            return "FALSE_SUCCESS"', "false success tak terdeteksi"),
 ("N7", L, '        published = state.get("published") and roles["publication"] == "pinned"', '        published = True', "published tanpa flag"),
 ("N8", L, '        return {"version": info.get("version"),', '        return {"id": info.get("id"), "version": info.get("version"),', "trace bocor ID"),
 ("N10", L, '            connection.sock.shutdown(socket.SHUT_WR)', '            connection.send(b"Y" * 10**7)', "send_partial mengirim sisa body"),
 ("N11", L, '            if plan.action == "kill":\n                self.tracer.record(kind="fault-exit", code=KILL_EXIT)\n                self.terminate(KILL_EXIT)', '            pass', "kill tidak menghentikan proses"),
]
for mid, path, old, new, desc in M:
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(f"git -C {R} ls-files -co --exclude-standard scripts xauusd | tar -C {R} -cf - -T - | tar -C {tmp} -xf -", shell=True, check=True)
    f = tmp / path; t = f.read_text()
    assert t.count(old) == 1, mid
    f.write_text(t.replace(old, new))
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "scripts/low_storage/test_oa_nat_03_transfer_recovery.py"], cwd=tmp, capture_output=True, text=True)
    print(mid, "KILLED" if r.returncode else "SURVIVED", "-", desc, "|", r.stdout.strip().splitlines()[-1])
    shutil.rmtree(tmp)
