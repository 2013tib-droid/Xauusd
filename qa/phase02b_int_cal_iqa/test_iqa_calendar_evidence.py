"""IQA-CAL: adversarial calendar-evidence tests (original, audit-authored)."""
import copy
import json
from datetime import timedelta

import pytest

from iqa_support import (CAL_SOURCE, M, Cal, build, h, handoff, iso, schedule, t,
                         write_publication, open_minutes, flat_prices)
from tools.phase02b_int_cal.calendar import CalendarError

T0 = t("2024-01-09 07:00")  # Tuesday
PATTERN = [(60, "open", "session"), (60, "closed", "early_close"), (60, "open", "session")]


@pytest.fixture
def base(tmp_path):
    spans = schedule(T0, PATTERN)
    pub, cal, ho = build(tmp_path, spans)
    assert ho.audit["exported_bars"] == 8
    return pub, spans


def reject(pub, cal, code, **kw):
    with pytest.raises(CalendarError) as err:
        handoff(pub, cal, **kw)
    assert err.value.code == code, str(err.value)
    return err.value


def mutated(spans, fn, **kw):
    cal = Cal(spans, **kw)
    fn(cal.doc)
    return cal


# ------------------------------------------------------------ status forgery
@pytest.mark.parametrize("status,code", [
    ("verified", "production_calendar_not_verified"),
    ("production", "ambiguous_calendar_evidence"),
    ("VERIFIED", "ambiguous_calendar_evidence"),
    ("qualified", "ambiguous_calendar_evidence"),
    ("synthetic ", "ambiguous_calendar_evidence"),
    ("", "ambiguous_calendar_evidence"),
])
def test_self_asserted_status_never_admitted(base, status, code):
    pub, spans = base
    reject(pub, Cal(spans, status=status), code)


@pytest.mark.parametrize("mode", ["production", "PRODUCTION", "live", None])
def test_non_research_modes_rejected(base, mode):
    pub, spans = base
    with pytest.raises(CalendarError) as err:
        handoff(pub, Cal(spans), mode=mode)
    assert err.value.code in {"production_calendar_not_verified", "ambiguous_calendar_evidence"}


def test_verified_status_rejected_even_in_research_mode_with_valid_pin(base):
    pub, spans = base
    reject(pub, Cal(spans, status="verified"), "production_calendar_not_verified", mode="research")


# ------------------------------------------------------------- hash binding
def test_pin_of_a_different_valid_calendar_rejected(base):
    pub, spans = base
    other = Cal(spans, available_at=T0 - timedelta(days=3))
    reject(pub, Cal(spans), "ambiguous_calendar_evidence", pin=h(other.payload()))


@pytest.mark.parametrize("pin", ["UPPER", "", "0" * 64, "short"])
def test_malformed_or_wrong_pins_rejected(base, pin):
    pub, spans = base
    cal = Cal(spans)
    if pin == "UPPER":
        pin = h(cal.payload()).upper()
    with pytest.raises(CalendarError):
        handoff(pub, cal, pin=pin or "x")


def test_embedded_self_hash_field_is_an_unexpected_field(base):
    pub, spans = base
    cal = Cal(spans, extra={"sha256": "0" * 64})
    reject(pub, cal, "ambiguous_calendar_evidence")


def test_source_bytes_must_match_receipt(base):
    pub, spans = base
    reject(pub, Cal(spans), "ambiguous_calendar_evidence", source=CAL_SOURCE + b"x")
    reject(pub, Cal(spans), "ambiguous_calendar_evidence", source=b"")


def test_whitespace_reencoding_changes_pin(base):
    pub, spans = base
    cal = Cal(spans)
    payload = json.dumps(cal.doc).encode()  # same content, different bytes
    from tools.phase02b_int_cal.adapter import prepare
    with pytest.raises(CalendarError):
        prepare(pub, expected_dataset_version=pub.name, evidence=payload, source=CAL_SOURCE,
                expected_calendar_sha256=h(cal.payload()))


# --------------------------------------------------------- identity binding
@pytest.mark.parametrize("field,value", [
    ("provider", "other-provider"), ("provider", "iqa-synthetic "), ("feed", "iqa/other"),
    ("instrument", "XAGUSD"), ("instrument", "xauusd"), ("instrument", "XAUUSD.iqa"),
])
def test_identity_mismatch_rejected(base, field, value):
    pub, spans = base
    with pytest.raises(CalendarError) as err:
        handoff(pub, Cal(spans, **{field: value}))
    assert err.value.code == "ambiguous_calendar_evidence"


# --------------------------------------------------------------- coverage
def test_expired_coverage_rejected(tmp_path):
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    reject(pub, Cal(spans[:-1] + [(spans[-1][0], spans[-1][1] - M, "open", "session")]),
           "unknown_calendar_coverage")


def test_calendar_starting_after_window_rejected(tmp_path):
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    late = [(T0 + M, spans[0][1], "open", "session")] + spans[1:]
    reject(pub, Cal(late), "unknown_calendar_coverage")


def test_incomplete_partition_rejected(base):
    pub, spans = base
    reject(pub, mutated(spans, lambda d: d["spans"].pop(1)), "unknown_calendar_coverage")
    reject(pub, mutated(spans, lambda d: d["coverage"].update(end=iso(spans[-1][1] + M))),
           "unknown_calendar_coverage")
    reject(pub, mutated(spans, lambda d: d["spans"].clear()), "unknown_calendar_coverage")


@pytest.mark.parametrize("delta,ok", [(0, True), (-1, True), (1, False), (60 * 24 * 30, False)])
def test_calendar_availability_vs_window_start(base, delta, ok):
    pub, spans = base
    cal = Cal(spans, available_at=T0 + delta * M)
    if ok:
        handoff(pub, cal)
    else:
        reject(pub, cal, "unknown_calendar_coverage")


def test_availability_is_self_asserted_and_any_backdate_is_admitted(base):
    """Characterization (finding IQA-F05): nothing anchors source.available_at."""
    pub, spans = base
    handoff(pub, Cal(spans, available_at=t("1970-01-01 00:00")))


# ------------------------------------------------------ conflicts/overlaps
def _swap(d):
    d["spans"][0], d["spans"][1] = d["spans"][1], d["spans"][0]


@pytest.mark.parametrize("name,fn", [
    ("overlap", lambda d: d["spans"][1].update(start=iso(T0 + 59 * M))),
    ("duplicate", lambda d: d["spans"].insert(1, copy.deepcopy(d["spans"][0]))),
    ("reordered", _swap),
    ("zero_length", lambda d: d["spans"].insert(1, {**d["spans"][1], "end": d["spans"][1]["start"]})),
    ("reversed", lambda d: d["spans"][1].update(start=d["spans"][1]["end"], end=d["spans"][1]["start"])),
    ("open_with_holiday_reason", lambda d: d["spans"][0].update(reason="holiday")),
    ("closed_with_session_reason", lambda d: d["spans"][1].update(reason="session")),
    ("unknown_reason", lambda d: d["spans"][1].update(reason="maintenance")),
    ("capitalised_kind", lambda d: d["spans"][0].update(kind="Open")),
    ("extra_span_field", lambda d: d["spans"][0].update(note="x")),
    ("span_past_coverage", lambda d: d["spans"][-1].update(end=iso(T0 + 181 * M))),
])
def test_conflicting_or_malformed_spans_rejected(base, name, fn):
    pub, spans = base
    with pytest.raises(CalendarError) as err:
        handoff(pub, mutated(spans, fn))
    assert err.value.code in {"ambiguous_calendar_evidence", "unknown_calendar_coverage"}, name


@pytest.mark.parametrize("value", [
    "2024-01-09T08:00:00+07:00", "2024-01-09T08:00:00z", "2024-01-09T08:00:30Z",
    "2024-01-09 08:00:00Z", "2024-01-09T08:00Z", "2024-01-09", 1704787200,
])
def test_only_explicit_utc_minute_stamps(base, value):
    pub, spans = base
    reject(pub, mutated(spans, lambda d: d["spans"][1].update(start=value)),
           "ambiguous_calendar_evidence")


@pytest.mark.parametrize("name,fn", [
    ("nan_offset", lambda d: d["transitions"].append({"at": d["spans"][0]["start"],
                                                       "before_seconds": float("nan"),
                                                       "after_seconds": 0})),
    ("bool_offset", lambda d: d["transitions"].append({"at": d["spans"][0]["start"],
                                                        "before_seconds": True,
                                                        "after_seconds": 0})),
    ("missing_field", lambda d: d.pop("transitions")),
    ("unknown_contract", lambda d: d.update(contract="phase02b-int-cal/v2")),
])
def test_json_hardening(base, name, fn):
    pub, spans = base
    reject(pub, mutated(spans, fn), "ambiguous_calendar_evidence")


def test_nested_duplicate_json_key_rejected(base):
    pub, spans = base
    cal = Cal(spans)
    raw = cal.payload().replace(b'"kind": "closed"', b'"kind": "open", "kind": "closed"', 1)
    assert raw != cal.payload()
    from tools.phase02b_int_cal.adapter import prepare
    with pytest.raises(CalendarError, match="duplicate JSON key"):
        prepare(pub, expected_dataset_version=pub.name, evidence=raw, source=CAL_SOURCE,
                expected_calendar_sha256=h(raw))


# ------------------------------------------------------------- timezone/DST
NY_SPRING = t("2024-03-10 07:00")   # 02:00 EST -> 03:00 EDT
LON_AUTUMN = t("2024-10-27 01:00")  # 02:00 BST -> 01:00 GMT


def dst_case(tmp_path, at):
    spans = schedule(at - 60 * M, [(60, "open", "session"), (60, "open", "session")])
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), spans[0][0], spans[-1][1])
    return pub, spans


def test_ny_spring_forward_exact_transition_required(tmp_path):
    pub, spans = dst_case(tmp_path, NY_SPRING)
    good = [(NY_SPRING, -18000, -14400)]
    ho = handoff(pub, Cal(spans, key="America/New_York", transitions=good))
    assert ho.audit["exported_bars"] == 8
    for bad in ([], [(NY_SPRING + M, -18000, -14400)], [(NY_SPRING, -18000, -18000)],
                good + [(NY_SPRING + 30 * M, -14400, -18000)]):
        reject(pub, Cal(spans, key="America/New_York", transitions=bad),
               "ambiguous_calendar_evidence")


def test_london_autumn_fold(tmp_path):
    pub, spans = dst_case(tmp_path, LON_AUTUMN)
    handoff(pub, Cal(spans, key="Europe/London", transitions=[(LON_AUTUMN, 3600, 0)]))
    # A zone whose rules do not change here cannot carry the London transition.
    reject(pub, Cal(spans, key="Asia/Jakarta", transitions=[(LON_AUTUMN, 3600, 0)]),
           "ambiguous_calendar_evidence")
    # Transitions of the right instant but declared for the wrong zone's offsets.
    reject(pub, Cal(spans, key="Europe/London", transitions=[(LON_AUTUMN, 7200, 3600)]),
           "ambiguous_calendar_evidence")


@pytest.mark.parametrize("key", ["../tzdata", "America", "Nowhere/City", "America/New York",
                                 "/etc/passwd", "UTC/../UTC"])
def test_invalid_timezone_keys(base, key):
    pub, spans = base
    reject(pub, Cal(spans, key=key, tzif_sha256="0" * 64), "ambiguous_calendar_evidence")


def test_tzif_hash_of_another_zone_rejected(base):
    from iqa_support import tzif_bytes
    pub, spans = base
    reject(pub, Cal(spans, key="UTC", tzif_sha256=h(tzif_bytes("Europe/London"))),
           "ambiguous_calendar_evidence")


def test_timezone_does_not_constrain_utc_spans(tmp_path):
    """Characterization (finding IQA-F04): spans are pure UTC; a NY-keyed calendar
    whose daily closure ignores the DST shift is admitted when data agrees with it,
    and rejected when data follows the true (DST-shifted) schedule."""
    # Closure fixed at 22:00-23:00 UTC on both sides of the 2024-03-10 NY transition.
    start = t("2024-03-08 21:00")
    pattern = [(60, "open", "session"), (60, "closed", "scheduled"),
               (60 * 24 * 2 - 60, "open", "session"), (60, "closed", "scheduled"),
               (60, "open", "session")]
    spans = schedule(start, pattern)
    pub = write_publication(tmp_path / "a", open_minutes(spans), flat_prices(), start, spans[-1][1])
    ny = dict(key="America/New_York", transitions=[(NY_SPRING, -18000, -14400)])
    handoff(pub, Cal(spans, **ny))  # admitted: timezone is only a declared-transition check
    # Data that actually follows an EDT schedule (closure one hour earlier) is caught.
    shifted = schedule(start, [(60, "open", "session"), (60, "closed", "scheduled"),
                               (60 * 24 * 2 - 120, "open", "session"), (60, "closed", "scheduled"),
                               (120, "open", "session")])
    pub2 = write_publication(tmp_path / "b", open_minutes(shifted), flat_prices(), start,
                             shifted[-1][1])
    with pytest.raises(CalendarError) as err:
        handoff(pub2, Cal(spans, **ny))
    assert err.value.code in {"ambiguous_calendar_evidence", "unexpected_missing_market_data"}


# ------------------------------------------------- holidays and early close
def test_holiday_early_close_and_weekend_in_one_window(tmp_path):
    start = t("2024-12-23 07:00")  # Monday
    pattern = [(60, "open", "session"), (30, "closed", "early_close"), (90, "open", "session"),
               (60 * 24 - 180, "closed", "scheduled"),       # to Tue 07:00
               (60 * 24, "closed", "holiday"),               # Tue 07:00 -> Wed 07:00
               (120, "open", "session"), (60, "closed", "scheduled"), (60, "open", "session")]
    spans = schedule(start, pattern)
    pub, cal, ho = build(tmp_path, spans)
    reasons = [c["reason"] for c in ho.audit["closures"]]
    assert reasons == ["early_close", "scheduled", "holiday", "scheduled"]
    assert all(c["classification"] == "synthetic_scheduled_closure" for c in ho.audit["closures"])
    a = ho.audit
    assert a["observed_open_m1"] == a["expected_open_m1"] == 60 + 90 + 120 + 60
    assert a["closed_m1"] + a["expected_open_m1"] == sum(p[0] for p in pattern)


# ---------------------------------------------------- partial closure cover
def test_closure_shorter_than_data_gap_reports_first_missing_open_minute(tmp_path):
    spans = schedule(T0, PATTERN)
    data_spans = schedule(T0, [(60, "open", "session"), (75, "closed", "x"), (45, "open", "session")])
    pub = write_publication(tmp_path, open_minutes(data_spans), flat_prices(), T0, spans[-1][1])
    err = reject(pub, Cal(spans), "unexpected_missing_market_data")
    assert "09:00" in str(err)


def test_closure_longer_than_data_gap_is_contradicted_by_observations(tmp_path):
    spans = schedule(T0, [(60, "open", "session"), (75, "closed", "early_close"), (45, "open", "session")])
    data_spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(data_spans), flat_prices(), T0, spans[-1][1])
    reject(pub, Cal(spans), "ambiguous_calendar_evidence")


def test_closure_boundary_shift_into_observed_interval_cannot_drop_minutes(tmp_path):
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    for shift in (-1, 1):
        moved = [(spans[0][0], spans[0][1] + shift * M, "open", "session"),
                 (spans[1][0] + shift * M, spans[1][1], "closed", "early_close"), spans[2]]
        with pytest.raises(CalendarError) as err:
            handoff(pub, Cal(moved))
        assert err.value.code in {"ambiguous_calendar_evidence", "unexpected_missing_market_data"}


# ------------------------------------------------ synthetic masquerading
def test_production_looking_locator_stays_synthetic_research(base):
    pub, spans = base
    cal = Cal(spans)
    cal.doc["source"]["locator"] = "https://provider.example/official-calendar"
    cal.doc["version"] = "PRODUCTION-2024"
    ho = handoff(pub, cal)
    assert ho.audit["mode"] == "research" and ho.audit["calendar_status"] == "synthetic"
    assert {c["classification"] for c in ho.audit["closures"]} == {"synthetic_scheduled_closure"}


def test_non_synthetic_publication_rejected(tmp_path):
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1],
                            synthetic=False)
    reject(pub, Cal(spans), "production_calendar_not_verified")


def test_closure_reason_plausibility_not_checked(tmp_path):
    """Characterization (finding IQA-F03): a one-minute 'weekend' closure on a
    Wednesday that exactly matches a data hole is accepted as a scheduled closure."""
    start = t("2024-01-10 07:00")  # Wednesday
    spans = schedule(start, [(37, "open", "session"), (1, "closed", "weekend"), (22, "open", "session")])
    with pytest.raises(CalendarError) as err:  # M15: hole is mid-frame -> internal partial
        build(tmp_path / "m15", spans)
    assert err.value.code == "partial_session_boundary"
    spans = schedule(start, [(45, "open", "session"), (15, "closed", "weekend"), (60, "open", "session")])
    _, _, ho = build(tmp_path / "frame", spans)
    assert ho.audit["closures"][0]["reason"] == "weekend"
    assert ho.audit["closures"][0]["classification"] == "synthetic_scheduled_closure"
