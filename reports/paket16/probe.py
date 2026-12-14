"""Synthetic diagnostic only. Run from repository root via python -m reports.paket16.probe."""
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __name__ == "__main__":
    t = runpy.run_path("tests/test_b19_2021_banding.py")
    tool = t["banding"]
    for label, kw in [
        ("missing 22:44", dict(bid=t["_seri"](hilang={t["MULAI"] + t["timedelta"](minutes=44)}))),
        ("symbol mismatch", dict(prov_ubah={"simbol": "EURUSD"})),
        ("resolution mismatch", dict(prov_ubah={"resolusi": "H1"})),
    ]:
        with TemporaryDirectory() as temp, patch.object(tool, "bukti_beku", return_value="0"*40):
            p = Path(temp)
            t["_siapkan"](p, **kw)
            result, code = tool.jalankan(t["_args"](p, t["_protokol"](p)))
            print(label, code, result["hasil"], result["kelengkapan"]["pembanding_bid"]["2021-08-08T22:30:00Z"])
