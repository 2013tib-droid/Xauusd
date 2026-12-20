"""Reject tracked dataset containers and oversized additions to the repository."""

from pathlib import Path
from subprocess import check_output

ALLOWED = {"data/.gitkeep", "web/tests/fixture.csv.gz"}
DATA_SUFFIXES = {".bi5", ".parquet", ".zip", ".tsv", ".arrow", ".feather", ".duckdb", ".gz", ".zst", ".bz2", ".xz"}
MAX_BYTES = 2_000_000

tracked = check_output(["git", "ls-files", "--cached", "-z"]).decode().split("\0")
violations = []
for item in filter(None, tracked):
    path = Path(item)
    if item in ALLOWED:
        continue
    allowed_csv = (
        item == "journal/template.csv" or
        item in {
            "reports/PHASE_02B_COVERAGE_REPORT.csv",
            "reports/phase_02b_alt/coverage.csv",
            "reports/phase_02b_alt/cost_estimate.csv",
            "reports/phase_02b_alt/provider_scoring.csv",
            "reports/phase_02b_alt2/monthly_coverage.csv",
            "reports/phase_02b_alt2/download_benchmark.csv",
            "reports/phase_02b_alt2/provider_scoring.csv",
            # PAKET-4-20261214: aritmetika spesifikasi kontrak, bukan data pasar.
            "reports/small_capital_feasibility_20261214/feasibility_matrix.csv",
            "reports/small_capital_feasibility_20261214/capital_tiers.csv",
            "reports/small_capital_feasibility_20261214/adaptive_effective_rates.csv",
            "reports/small_capital_feasibility_20261214/swap_sensitivity.csv",
            "reports/small_capital_feasibility_20261214/breakeven_winrate.csv",
            # Diagnostik VPS 20261218: sinkronisasi jam dan beban CPU.
            "reports/vps_deploy_20261218/clk01-config-penyedia.csv",
            "reports/vps_deploy_20261218/clock-series-diag.csv",
            "reports/vps_deploy_20261218/dpc-counters.csv",
            "reports/vps_deploy_20261218/ronde3/clk01a-seri-6menit.csv",
            "reports/vps_deploy_20261218/sched-probe-counters.csv",
            # Fase 6 Helipod 20261219: seri offset jam B22 dan cek silang NTP (bukan data pasar).
            "reports/fase6_20261219/bukti/b22-clock-series-awal.csv",
            "reports/fase6_20261219/bukti/b22-clock-series-0728.csv",
            "reports/fase6_20261219/bukti/b22-clock-series-0935.csv",
            "reports/fase6_20261219/bukti/b22-clock-crosscheck-0935.csv",
            "reports/fase6_20261219/bukti/b22-clock-crosscheck-awal.csv",
            "reports/fase6_20261219/bukti/probe-bersih-20261219-121306/counter.csv",
            "reports/fase6_20261219/bukti/probe-bersih-20261219-123706/counter.csv",
            # Penilaian B22 20 Des 2026 (AUTO-FAIL, #178): salinan bukti tanpa koreksi untuk IQA.
            "reports/fase6_20261219/bukti/b22-penilaian-20261220T033326Z/b22-clock-series.csv",
            "reports/fase6_20261219/bukti/b22-penilaian-20261220T033326Z/b22-clock-crosscheck.csv",
            "reports/fase6_20261219/bukti/b22-penilaian-20261220T033326Z/hash.csv",
            # B3 Dev 20261218: manifest provenans jadwal rilis makro (URL, SHA-256,
            # kutipan header), bukan data harga pasar.
            "reports/b3_dev/census.csv",
            "reports/b3_dev/index.csv",
            "reports/b3_dev/matrix.csv",
            "reports/b3_dev/releases.csv",
        } or
        item.startswith("tests/data_pipeline/fixtures/")
    )
    if (item.startswith("data/") or DATA_SUFFIXES.intersection(path.suffixes)
            or (".csv" in path.suffixes and not allowed_csv)
            or (path.is_file() and path.stat().st_size > MAX_BYTES)):
        violations.append(item)
if violations:
    raise SystemExit("Dataset or oversized files tracked:\n" + "\n".join(violations))
