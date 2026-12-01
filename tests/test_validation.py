"""Pytest suite for input validation rules in src.validation."""

from __future__ import annotations

from decimal import Decimal
import math
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.validation import (
    OfferParameters,
    ValidationError,
    validate_age,
    validate_dependant_count,
    validate_non_negative_deduction,
    validate_offer_parameters,
    validate_percentage_range,
    validate_positive_salary,
    validate_rent_input,
)


@pytest.mark.parametrize(
    ("raw_salary", "period", "expected"),
    [
        ("45000", "monthly", Decimal("45000.00")),
        (45000.50, "monthly", Decimal("45000.50")),
        (Decimal("540000"), "annual", Decimal("540000.00")),
        (Decimal("0.01"), "monthly", Decimal("0.01")),
    ],
)
def test_positive_salary_validation_accepts_valid_inputs(
    raw_salary: object,
    period: str,
    expected: Decimal,
) -> None:
    """Verify positive salary validation accepts valid numeric types and quantizes to cents."""
    assert validate_positive_salary(raw_salary, period=period) == expected


@pytest.mark.parametrize(
    "bad_salary",
    [
        None,
        "",
        "   ",
        "not-a-number",
        True,
        False,
        0,
        Decimal("0.00"),
        -1,
        Decimal("-45000.00"),
        math.nan,
        math.inf,
        -math.inf,
        Decimal("200000000.00"),
    ],
)
def test_positive_salary_validation_rejects_zero_negative_missing_or_invalid(
    bad_salary: object,
) -> None:
    """Verify zero, negative, missing, boolean, NaN, Infinite, and excessive salaries fail."""
    with pytest.raises(ValidationError):
        validate_positive_salary(bad_salary, period="annual")


def test_percentage_range_validation() -> None:
    """Verify percentage range checks [0, 100) and [0, 100]."""
    assert validate_percentage_range(0) == Decimal("0.00")
    assert validate_percentage_range("27.5") == Decimal("27.50")
    assert validate_percentage_range(100, allow_max=True) == Decimal("100.00")

    for invalid_pct in (-0.01, 100, 150, None, "abc", True, math.nan):
        with pytest.raises(ValidationError):
            validate_percentage_range(invalid_pct, allow_max=False)


def test_non_negative_deduction_and_dependant_validation() -> None:
    """Verify deduction >= 0 and whole-number dependant count bounds."""
    assert validate_non_negative_deduction(0) == Decimal("0.00")
    assert validate_non_negative_deduction("2800.75") == Decimal("2800.75")

    for bad_ded in (-1, Decimal("-0.01"), None, "", False, math.inf):
        with pytest.raises(ValidationError):
            validate_non_negative_deduction(bad_ded)

    assert validate_dependant_count(0) == 0
    assert validate_dependant_count(4) == 4
    for bad_dep in (-1, 16, 2.5, "2", None, True):
        with pytest.raises(ValidationError):
            validate_dependant_count(bad_dep)


def test_rent_input_validation_supports_zero_and_rejects_negative_or_missing() -> None:
    """Verify R0.00 rent is valid, None is allowed only when optional, and negatives fail."""
    assert validate_rent_input(0) == Decimal("0.00")
    assert validate_rent_input("10750.00") == Decimal("10750.00")
    assert validate_rent_input(None, allow_none=True) is None

    with pytest.raises(ValidationError):
        validate_rent_input(None, allow_none=False)
    for bad_rent in (-1, Decimal("-500.00"), "free", True, Decimal("2000000.00")):
        with pytest.raises(ValidationError):
            validate_rent_input(bad_rent)


def test_age_and_combined_offer_parameters_validation() -> None:
    """Verify full OfferParameters validation catches out-of-range age and excessive deductions."""
    assert validate_age(18) == 18
    assert validate_age(75) == 75
    for bad_age in (17, 101, None, True, 35.5):
        with pytest.raises(ValidationError):
            validate_age(bad_age)

    with pytest.raises(ValidationError):
        validate_offer_parameters(None)  # type: ignore[arg-type]

    # Deductions >= gross monthly salary rejected
    with pytest.raises(ValidationError):
        validate_offer_parameters(
            OfferParameters(
                gross_amount=Decimal("10000.00"),
                pension_mode="fixed_monthly",
                employee_pension_value=Decimal("6000.00"),
                employee_medical_monthly=Decimal("4000.00"),
            )
        )
