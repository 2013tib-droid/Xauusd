"""Regresi Windows: folder tzdata (``America``) sebagai zona sumber (kwargs6 di test_iqa_adapters).

Di Windows membuka folder memunculkan ``PermissionError``, bukan ``IsADirectoryError``,
sehingga validasi receipt dulu bocor sebagai PermissionError alih-alih ValueError. Tes ini
meniru semantik Windows di semua OS dengan mengganti ``pinned_zone`` di adapter.
"""
import hashlib

import pytest

from tools.phase02b_int import adapters
from tools.phase02b_int.adapters import Source


def receipt(timezone):
    return Source("iqa", "iqa/feed", "GOLD", "m1-csv", "m1", hashlib.sha256(b"x").hexdigest(),
                  timestamp_evidence="IQA synthetic clock", timezone=timezone, stamp="open",
                  synthetic=True, precision=2, tick_size="0.01")


def windows_pinned_zone(real):
    def opener(key):
        from importlib import resources
        if resources.files("tzdata.zoneinfo").joinpath(*key.split("/")).is_dir():
            raise PermissionError(13, "Permission denied", key)
        return real(key)
    return opener


@pytest.mark.parametrize("zone", ["America", "Europe", "Etc"])
def test_tzdata_folder_refused_as_value_error_under_windows_semantics(monkeypatch, zone):
    monkeypatch.setattr(adapters, "pinned_zone", windows_pinned_zone(adapters.pinned_zone))
    with pytest.raises(ValueError, match="unknown source timezone"):
        receipt(zone)


@pytest.mark.parametrize("zone", ["America/New_York", "Europe/Athens", "Etc/GMT-2"])
def test_real_zones_still_accepted_under_windows_semantics(monkeypatch, zone):
    monkeypatch.setattr(adapters, "pinned_zone", windows_pinned_zone(adapters.pinned_zone))
    assert receipt(zone).timezone == zone


@pytest.mark.parametrize("zone", ["America", "No/Such_Zone"])
def test_native_platform_behaviour_unchanged(zone):
    with pytest.raises(ValueError, match="unknown source timezone"):
        receipt(zone)
