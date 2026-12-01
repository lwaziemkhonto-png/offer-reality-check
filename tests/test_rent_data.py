"""Pytest suite for Greater Johannesburg rental benchmarks in src.rent_data."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.rent_data import (
    get_rent_estimate,
    list_johannesburg_areas,
    list_unit_types,
    load_rent_estimates,
)


def test_johannesburg_areas_and_provenance_integrity() -> None:
    """Verify all 9 Greater Johannesburg locations carry Decimal bands and source citations."""
    raw = load_rent_estimates()
    areas = list_johannesburg_areas(raw)
    units = list_unit_types(raw)

    assert set(areas.keys()) == {
        "sandton",
        "rosebank",
        "bryanston",
        "bedfordview",
        "fourways",
        "midrand",
        "braamfontein",
        "randburg",
        "roodepoort",
    }
    assert set(units.keys()) == {"studio", "one_bed", "two_bed"}

    for area_id in areas:
        for unit_key in units:
            est = get_rent_estimate(area_id, unit_key, rent_data=raw)
            assert isinstance(est.monthly_rent, Decimal)
            assert est.benchmark_rent > Decimal("0.00")
            assert est.published_range_min <= est.benchmark_rent <= est.published_range_max
            assert est.source_name
            assert est.source_url.startswith("https://")
            assert est.retrieved_date


def test_custom_rent_override_including_zero_rent() -> None:
    """Verify custom rent override supports positive and R 0.00 zero-rent scenarios."""
    zero_rent = get_rent_estimate("sandton", "one_bed", custom_rent_monthly=Decimal("0.00"))
    assert zero_rent.is_custom_rent is True
    assert zero_rent.monthly_rent == Decimal("0.00")
    assert zero_rent.benchmark_rent == Decimal("10750.00")

    custom = get_rent_estimate("randburg", "two_bed", custom_rent_monthly=Decimal("9100.00"))
    assert custom.is_custom_rent is True
    assert custom.monthly_rent == Decimal("9100.00")


def test_unknown_location_or_unit_raises_key_error() -> None:
    """Verify invalid area or unit keys fail fast with KeyError."""
    with pytest.raises(KeyError):
        get_rent_estimate("durban", "one_bed")
    with pytest.raises(KeyError):
        get_rent_estimate("sandton", "penthouse")
