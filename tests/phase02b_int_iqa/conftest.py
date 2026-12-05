"""Fixture suite IQA Phase 02B-INT."""
import pytest
from _iqa_common import make_receipt


@pytest.fixture
def receipt():
    return make_receipt
