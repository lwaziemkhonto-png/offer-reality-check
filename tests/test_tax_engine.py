"""Pytest suite for SARS 2027 Tax Year (2026/2027) calculations in src.tax_engine."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.tax_engine import (
    calculate_age_rebate_and_threshold,
    calculate_annual_rebate,
    calculate_employee_uif,
    calculate_gross_normal_tax,
    calculate_medical_tax_credits,
    calculate_monthly_paye,
    calculate_progressive_annual_tax,
    calculate_retirement_deduction,
    calculate_tax,
    load_tax_tables,
    match_tax_bracket,
)
from src.validation import ValidationError


def test_tax_tables_version_and_official_sources() -> None:
    """Ensure 2027 tax configuration carries authoritative SARS source citations."""
    tables = load_tax_tables()
    assert tables["tax_year"] == 2027
    assert tables["effective_from"] == "2026-03-01"
    assert tables["effective_to"] == "2027-02-28"
    assert len(tables["brackets"]) == 7
    assert len(tables["sources"]) >= 3
    for src in tables["sources"]:
        assert src["authority"]
        assert src["url"].startswith("https://")


@pytest.mark.parametrize(
    ("income", "expected_bracket", "expected_rate", "expected_tax"),
    [
        # Mid-points across all 7 SARS 2027 brackets
        (Decimal("150000.00"), 1, Decimal("0.18"), Decimal("27000.00")),
        (Decimal("300000.00"), 2, Decimal("0.26"), Decimal("58392.00")),
        (Decimal("450000.00"), 3, Decimal("0.31"), Decimal("100737.00")),
        (Decimal("600000.00"), 4, Decimal("0.36"), Decimal("150727.00")),
        (Decimal("800000.00"), 5, Decimal("0.39"), Decimal("225853.00")),
        (Decimal("1200000.00"), 6, Decimal("0.41"), Decimal("388113.00")),
        (Decimal("2500000.00"), 7, Decimal("0.45"), Decimal("945969.00")),
    ],
)
def test_every_sars_2027_tax_bracket_midpoint(
    income: Decimal,
    expected_bracket: int,
    expected_rate: Decimal,
    expected_tax: Decimal,
) -> None:
    """Verify progressive tax math inside every single one of the 7 SARS 2027 brackets."""
    bracket = match_tax_bracket(income)
    gross_tax, rate = calculate_gross_normal_tax(income)
    assert bracket.bracket_index == expected_bracket
    assert rate == expected_rate
    assert gross_tax == expected_tax
    assert calculate_progressive_annual_tax(income) == expected_tax


@pytest.mark.parametrize(
    ("below_income", "at_boundary", "above_income", "boundary_tax", "lower_rate", "upper_rate"),
    [
        (
            Decimal("245099.00"),
            Decimal("245100.00"),
            Decimal("245101.00"),
            Decimal("44118.00"),
            Decimal("0.18"),
            Decimal("0.26"),
        ),
        (
            Decimal("383099.00"),
            Decimal("383100.00"),
            Decimal("383101.00"),
            Decimal("79998.00"),
            Decimal("0.26"),
            Decimal("0.31"),
        ),
        (
            Decimal("530199.00"),
            Decimal("530200.00"),
            Decimal("530201.00"),
            Decimal("125599.00"),
            Decimal("0.31"),
            Decimal("0.36"),
        ),
        (
            Decimal("695799.00"),
            Decimal("695800.00"),
            Decimal("695801.00"),
            Decimal("185215.00"),
            Decimal("0.36"),
            Decimal("0.39"),
        ),
        (
            Decimal("886999.00"),
            Decimal("887000.00"),
            Decimal("887001.00"),
            Decimal("259783.00"),
            Decimal("0.39"),
            Decimal("0.41"),
        ),
        (
            Decimal("1878599.00"),
            Decimal("1878600.00"),
            Decimal("1878601.00"),
            Decimal("666339.00"),
            Decimal("0.41"),
            Decimal("0.45"),
        ),
    ],
)
def test_income_immediately_below_at_and_above_each_bracket(
    below_income: Decimal,
    at_boundary: Decimal,
    above_income: Decimal,
    boundary_tax: Decimal,
    lower_rate: Decimal,
    upper_rate: Decimal,
) -> None:
    """Verify exact R 1.00 transitions immediately below, at, and above every bracket threshold."""
    tax_below, rate_below = calculate_gross_normal_tax(below_income)
    tax_at, rate_at = calculate_gross_normal_tax(at_boundary)
    tax_above, rate_above = calculate_gross_normal_tax(above_income)

    assert rate_below == lower_rate
    assert rate_at == lower_rate
    assert rate_above == upper_rate

    assert tax_at == boundary_tax
    assert tax_at - tax_below == lower_rate
    assert tax_above - tax_at == upper_rate


def test_fractional_cent_continuity_across_bracket_threshold() -> None:
    """Ensure fractional Rand amounts between R245,100.00 and R245,101.00 have no gap."""
    tax, rate = calculate_gross_normal_tax(Decimal("245100.50"))
    assert tax == Decimal("44118.13")
    assert rate == Decimal("0.26")


@pytest.mark.parametrize(
    ("age", "expected_rebate", "expected_threshold"),
    [
        (18, Decimal("17820.00"), Decimal("99000.00")),
        (64, Decimal("17820.00"), Decimal("99000.00")),
        (65, Decimal("27585.00"), Decimal("153250.00")),
        (74, Decimal("27585.00"), Decimal("153250.00")),
        (75, Decimal("30834.00"), Decimal("171300.00")),
        (90, Decimal("30834.00"), Decimal("171300.00")),
    ],
)
def test_tax_rebate_application_and_thresholds(
    age: int,
    expected_rebate: Decimal,
    expected_threshold: Decimal,
) -> None:
    """Verify primary, secondary, and tertiary rebates and R0 PAYE at exact thresholds."""
    rebate, threshold = calculate_age_rebate_and_threshold(age)
    assert rebate == expected_rebate
    assert calculate_annual_rebate(age) == expected_rebate
    assert threshold == expected_threshold

    at_threshold = calculate_tax(
        gross_remuneration_annual=expected_threshold,
        monthly_uif_remuneration=expected_threshold / Decimal("12"),
        age=age,
    )
    assert at_threshold.net_paye_annual == Decimal("0.00")
    assert at_threshold.net_paye_monthly == Decimal("0.00")

    above_threshold = calculate_tax(
        gross_remuneration_annual=expected_threshold + Decimal("100.00"),
        monthly_uif_remuneration=expected_threshold / Decimal("12"),
        age=age,
    )
    assert above_threshold.net_paye_annual == Decimal("18.00")


@pytest.mark.parametrize(
    ("monthly_rem", "expected_monthly_uif", "expected_annual_uif"),
    [
        (Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
        (Decimal("8500.00"), Decimal("85.00"), Decimal("1020.00")),
        (Decimal("17711.00"), Decimal("177.11"), Decimal("2125.32")),
        (Decimal("17712.00"), Decimal("177.12"), Decimal("2125.44")),
        (Decimal("17713.00"), Decimal("177.12"), Decimal("2125.44")),
        (Decimal("250000.00"), Decimal("177.12"), Decimal("2125.44")),
    ],
)
def test_uif_ceiling_boundaries(
    monthly_rem: Decimal,
    expected_monthly_uif: Decimal,
    expected_annual_uif: Decimal,
) -> None:
    """Verify 1% UIF rate below, immediately around, and far above the R17,712 ceiling."""
    monthly_uif, annual_uif = calculate_employee_uif(monthly_rem)
    assert monthly_uif == expected_monthly_uif
    assert annual_uif == expected_annual_uif


@pytest.mark.parametrize(
    ("beneficiaries", "has_contribution", "expected_monthly", "expected_annual"),
    [
        (0, True, Decimal("0.00"), Decimal("0.00")),
        (3, False, Decimal("0.00"), Decimal("0.00")),
        (1, True, Decimal("376.00"), Decimal("4512.00")),
        (2, True, Decimal("752.00"), Decimal("9024.00")),
        (3, True, Decimal("1006.00"), Decimal("12072.00")),
        (5, True, Decimal("1514.00"), Decimal("18168.00")),
    ],
)
def test_medical_aid_tax_credits_s6a(
    beneficiaries: int,
    has_contribution: bool,
    expected_monthly: Decimal,
    expected_annual: Decimal,
) -> None:
    """Verify SARS Section 6A medical scheme fees tax credits across beneficiary counts."""
    mo, yr = calculate_medical_tax_credits(
        beneficiaries, has_medical_contribution=has_contribution
    )
    assert mo == expected_monthly
    assert yr == expected_annual


def test_retirement_deduction_s11f_percentage_and_430k_cap() -> None:
    """Verify Section 11F 27.5% limit and R430,000 annual cap."""
    # Fully deductible below 27.5% and R430k
    assert calculate_retirement_deduction(Decimal("600000.00"), Decimal("90000.00")) == (
        Decimal("90000.00"),
        Decimal("0.00"),
    )
    # Capped at 27.5% of R600,000 = R165,000
    assert calculate_retirement_deduction(Decimal("600000.00"), Decimal("200000.00")) == (
        Decimal("165000.00"),
        Decimal("35000.00"),
    )
    # Capped at R430,000 monetary ceiling on high salary
    assert calculate_retirement_deduction(Decimal("2400000.00"), Decimal("600000.00")) == (
        Decimal("430000.00"),
        Decimal("170000.00"),
    )


def test_zero_salary_and_high_salary_tax_behaviour() -> None:
    """Verify zero salary produces R0 tax safely and high salary applies top 45% bracket + caps."""
    zero_res = calculate_tax(
        gross_remuneration_annual=Decimal("0.00"),
        monthly_uif_remuneration=Decimal("0.00"),
    )
    assert zero_res.gross_normal_tax_annual == Decimal("0.00")
    assert zero_res.net_paye_annual == Decimal("0.00")
    assert zero_res.net_paye_monthly == Decimal("0.00")
    assert zero_res.employee_uif_monthly == Decimal("0.00")
    assert zero_res.effective_paye_rate_pct == Decimal("0.0")
    assert calculate_monthly_paye(Decimal("0.00")) == Decimal("0.00")

    # High earner: R3,600,000/yr gross, R600,000/yr pension -> S11F capped at R430,000
    # Taxable = R3,170,000 -> Bracket 7: 666,339 + 0.45 * (3,170,000 - 1,878,600) = 1,247,469.00
    # Less primary rebate 17,820 -> Annual PAYE = 1,229,649.00 -> Monthly PAYE = 102,470.75
    high_res = calculate_tax(
        gross_remuneration_annual=Decimal("3600000.00"),
        monthly_uif_remuneration=Decimal("300000.00"),
        total_retirement_annual=Decimal("600000.00"),
        age=40,
    )
    assert high_res.section_11f_deduction_annual == Decimal("430000.00")
    assert high_res.non_deductible_retirement_annual == Decimal("170000.00")
    assert high_res.taxable_income_annual == Decimal("3170000.00")
    assert high_res.gross_normal_tax_annual == Decimal("1247469.00")
    assert high_res.net_paye_annual == Decimal("1229649.00")
    assert high_res.net_paye_monthly == Decimal("102470.75")
    assert high_res.employee_uif_monthly == Decimal("177.12")
    assert high_res.marginal_tax_rate_pct == Decimal("45.0")


def test_negative_inputs_rejected_by_tax_engine() -> None:
    """Ensure negative monetary or dependant inputs raise ValidationError."""
    with pytest.raises(ValidationError):
        calculate_progressive_annual_tax(Decimal("-1.00"))
    with pytest.raises(ValidationError):
        calculate_employee_uif(Decimal("-500.00"))
    with pytest.raises(ValidationError):
        calculate_medical_tax_credits(-1)
    with pytest.raises(ValidationError):
        calculate_annual_rebate(15)
