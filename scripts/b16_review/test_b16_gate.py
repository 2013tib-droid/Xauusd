"""B16 butir 2 dan 6: HIGH-1 (label SYNTHETIC) dan MED-5 (manifest), plus probe untuk M12, N07, N08.

Spesifikasi (docs/SMALL_CAPITAL_SIMULATOR.md, "Gerbang"):
- mode sintetis hanya menerima aliran dari synthetic.make_units yang bisa dibangkitkan ulang; data
  lain, termasuk aliran yang isinya diubah, ditolak (PermissionError); CLI menolak --synthetic
  bersama --units atau --manifest;
- jalur non-sintetis butuh TIGA hal sekaligus: spec qualified dengan source dan effective_date ISO,
  unit qualified, dan manifest yang hash unit dan spec-nya cocok, dengan field wajib;
- output sintetis SELALU berlabel SYNTHETIC; output qualified tidak pernah berlabel SYNTHETIC.
"""
from dataclasses import replace
from unittest.mock import patch
import json

import pytest

from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, SYNTHETIC_LABEL, evaluate, main
from xauusd.smallcap.synthetic import SyntheticStream, make_units
from xauusd.smallcap.units import units_digest, write_csv

from b16_fixtures import QSPEC, manifest, mk, stream, write_spec

PATHS = 8


# --- HIGH-1: mode sintetis ---------------------------------------------------------------------

def test_synthetic_rejects_plain_list_of_generator_units():
    # Isi sama persis dengan keluaran generator, tetapi tanpa bukti asal: tetap ditolak.
    with pytest.raises(PermissionError):
        evaluate(list(make_units(n=40)), ILLUSTRATIVE_SPEC, paths=PATHS, synthetic=True)


def test_synthetic_rejects_tampered_content_even_with_recomputed_digest():
    s = make_units(n=40)
    mod = list(s)
    mod[3] = replace(mod[3], exit_mid=mod[3].exit_mid + mod[3].side * 1.0)
    with pytest.raises(PermissionError):  # digest lama
        evaluate(SyntheticStream(mod, s.params, s.digest), ILLUSTRATIVE_SPEC, paths=PATHS, synthetic=True)
    with pytest.raises(PermissionError):  # digest dihitung ulang: pembangkitan ulang tidak cocok
        evaluate(SyntheticStream(mod, s.params, units_digest(mod)), ILLUSTRATIVE_SPEC, paths=PATHS,
                 synthetic=True)


def test_synthetic_rejects_market_stream_wrapped_with_generator_params():
    data = stream(40)
    fake = SyntheticStream(data, make_units(n=40).params, units_digest(data))
    with pytest.raises(PermissionError):
        evaluate(fake, ILLUSTRATIVE_SPEC, paths=PATHS, synthetic=True)


def test_synthetic_rejects_unknown_generator_params():
    s = make_units(n=40)
    params = dict(s.params, extra=1)
    with pytest.raises((PermissionError, TypeError)):
        evaluate(SyntheticStream(list(s), params, s.digest), ILLUSTRATIVE_SPEC, paths=PATHS, synthetic=True)


@pytest.mark.parametrize("extra", [["--units", "X.csv"], ["--manifest", "M.json"]])
def test_cli_synthetic_refuses_units_and_manifest(tmp_path, extra):
    data = tmp_path / "X.csv"
    write_csv(stream(40), data)
    (tmp_path / "M.json").write_text(json.dumps(manifest(stream(40), ILLUSTRATIVE_SPEC)), encoding="utf-8")
    extra = [str(tmp_path / e) if e.endswith((".csv", ".json")) else e for e in extra]
    out = tmp_path / "out"
    with pytest.raises(SystemExit):
        main(["--synthetic", *extra, "--paths", str(PATHS), "--out", str(out)])
    assert not (out / "smallcap.json").exists()


@pytest.mark.parametrize("extra", [[], ["--initial-equity", "500"], ["SPEC"]])
def test_synthetic_label_never_lost(tmp_path, extra):
    # Label harus ada di JSON dan Markdown, juga saat modal diubah atau spec "qualified" diberikan.
    if extra == ["SPEC"]:
        write_spec(QSPEC, tmp_path / "spec.json")
        extra = ["--spec", str(tmp_path / "spec.json")]
    main(["--synthetic", *extra, "--paths", str(PATHS), "--out", str(tmp_path / "o")])
    rep = json.loads((tmp_path / "o" / "smallcap.json").read_text(encoding="utf-8"))
    md = (tmp_path / "o" / "smallcap.md").read_text(encoding="utf-8")
    assert rep["label"] == SYNTHETIC_LABEL
    assert "SYNTHETIC" in rep["label"]
    assert any(SYNTHETIC_LABEL in line for line in md.splitlines()[:4])  # di kepala dokumen
    assert "synthetic" in rep and "qualification" not in rep
    assert "QUALIFIED INPUT" not in md


# --- MED-5 dan item 6: jalur non-sintetis ------------------------------------------------------

def _ok(units=None, spec=QSPEC, **kw):
    units = stream(40) if units is None else units
    # Kontrol mekanika sintetis dengan gerbang operasional diisolasi.
    with patch("xauusd.smallcap.run._require_historical_qualification"):
        return evaluate(units, spec, paths=PATHS, units_qualified=True, manifest=manifest(units, spec), **kw)


def test_qualified_path_positive_control():
    rep = _ok()
    assert rep["label"] == "QUALIFIED INPUT" and "SYNTHETIC" not in rep["label"]
    assert rep["qualification"]["units_sha256"] == units_digest(stream(40))
    assert "synthetic" not in rep


@pytest.mark.parametrize("spec", [
    replace(QSPEC, qualified=False),
    replace(QSPEC, source="  "),
    replace(QSPEC, effective_date=""),
    replace(QSPEC, effective_date="01/01/2031"),
], ids=["not-qualified", "no-source", "no-date", "non-iso-date"])
def test_unqualified_spec_refused_even_with_matching_manifest(spec):
    # Probe M12: manifest cocok dengan spec ini, jadi hanya pemeriksaan spec yang bisa menolak.
    units = stream(40)
    with pytest.raises(PermissionError):
        evaluate(units, spec, paths=PATHS, units_qualified=True, manifest=manifest(units, spec))


def test_units_not_declared_qualified_refused_even_with_matching_manifest():
    units = stream(40)
    with pytest.raises(PermissionError):
        evaluate(units, QSPEC, paths=PATHS, units_qualified=False, manifest=manifest(units, QSPEC))


def test_missing_manifest_refused():
    with pytest.raises(PermissionError):
        evaluate(stream(40), QSPEC, paths=PATHS, units_qualified=True, manifest=None)


def test_manifest_for_other_units_refused():
    # Probe N07: hash heksadesimal sah, spec cocok, tetapi untuk aliran lain.
    units = stream(40)
    other = list(units)
    other[5] = replace(other[5], exit_mid=other[5].exit_mid + other[5].side * 0.5)
    with pytest.raises(PermissionError):
        evaluate(units, QSPEC, paths=PATHS, units_qualified=True, manifest=manifest(other, QSPEC))


def test_manifest_for_other_spec_refused():
    units = stream(40)
    with pytest.raises(PermissionError):
        evaluate(units, QSPEC, paths=PATHS, units_qualified=True,
                 manifest=manifest(units, replace(QSPEC, commission_per_lot_side=3.5)))


@pytest.mark.parametrize("over", [
    {"reviewer": ""}, {"data_source": None}, {"phase04_authorization": "   "},
    {"reviewer_independent": False}, {"reviewer_independent": "true"}, {"reviewer_independent": 1},
    {"reviewed_at": "kemarin"}, {"effective_date": None}, {"units_sha256": "ABC"}, {"spec_sha256": 42},
], ids=lambda o: next(iter(o)) + "=" + repr(next(iter(o.values()))))
def test_incomplete_manifest_refused(over):
    # Probe N08: manifest yang hash-nya benar tetapi field wajibnya rusak.
    units = stream(40)
    with pytest.raises(PermissionError):
        evaluate(units, QSPEC, paths=PATHS, units_qualified=True, manifest=manifest(units, QSPEC, **over))


def test_cli_qualified_path_end_to_end(tmp_path):
    units = stream(40)
    write_csv(units, tmp_path / "u.csv")
    write_spec(QSPEC, tmp_path / "spec.json")
    from xauusd.smallcap.units import load_csv
    loaded = load_csv(tmp_path / "u.csv")
    (tmp_path / "m.json").write_text(json.dumps(manifest(loaded, QSPEC)), encoding="utf-8")
    base = ["--units", str(tmp_path / "u.csv"), "--spec", str(tmp_path / "spec.json"), "--paths", str(PATHS)]
    with pytest.raises(SystemExit):  # tanpa manifest
        main(base + ["--out", str(tmp_path / "a")])
    assert not (tmp_path / "a" / "smallcap.json").exists()
    # Kontrol mekanika sintetis dengan gerbang operasional diisolasi.
    with patch("xauusd.smallcap.run._require_historical_qualification"):
        main(base + ["--manifest", str(tmp_path / "m.json"), "--out", str(tmp_path / "b")])
    rep = json.loads((tmp_path / "b" / "smallcap.json").read_text(encoding="utf-8"))
    assert rep["label"] == "QUALIFIED INPUT"
    assert "SYNTHETIC" not in (tmp_path / "b" / "smallcap.md").read_text(encoding="utf-8")


def test_cli_rejects_spec_file_declaring_qualified_without_source(tmp_path):
    units = stream(40)
    write_csv(units, tmp_path / "u.csv")
    bad = replace(QSPEC, source="")
    write_spec(bad, tmp_path / "spec.json")
    (tmp_path / "m.json").write_text(json.dumps(manifest(units, bad)), encoding="utf-8")
    with pytest.raises((ValueError, PermissionError)):
        main(["--units", str(tmp_path / "u.csv"), "--spec", str(tmp_path / "spec.json"), "--manifest",
              str(tmp_path / "m.json"), "--paths", str(PATHS), "--out", str(tmp_path / "o")])


# --- temuan baru (GAGAL di 933cce5 = temuan terbuka) ------------------------------------------

@pytest.mark.parametrize("flag", ["false", "no", 0])
def test_NEW_spec_qualified_must_be_boolean_true(flag):
    # Spec JSON dengan "qualified": "false" (string) diperlakukan qualified karena string tak kosong
    # bernilai benar. Gerbang harus menerima hanya boolean True.
    spec = replace(QSPEC, qualified=flag)
    assert spec.qualification_problems(), f"qualified={flag!r} lolos sebagai qualified"
