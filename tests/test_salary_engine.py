"""Pytest suite for src.salary_engine and src.calculations."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.calculations import (
    calculate_disposable_income_after_rent,
    calculate_effective_deduction_percentage,
    calculate_monthly_deductions,
    calculate_rent_to_net_percentage,
    calculate_total_monthly_deductions,
    calculate_uif_contribution,
    compare_offers,
    evaluate_offer,
    format_zar,
)
from src.salary_engine import (
    annual_to_monthly,
    calculate_employee_pension,
    calculate_medical_aid_deduction,
    calculate_net_monthly_salary,
    calculate_payslip,
    monthly_to_annual,
)
from src.validation import OfferParameters, ValidationError

ALLOWED_PDV_HEX = {"#0055FF", "#0A0A0A", "#525252", "#737373", "#A3A3A3", "#D4D4D4"}


def test_salary_conversions_monthly_and_annual() -> None:
    """Verify exact Decimal conversions between monthly and annual gross salary."""
    assert monthly_to_annual(Decimal("45000.00")) == Decimal("540000.00")
    assert annual_to_monthly(Decimal("540000.00")) == Decimal("45000.00")
    assert annual_to_monthly(Decimal("100000.00")) == Decimal("8333.33")
    assert monthly_to_annual(Decimal("0.00")) == Decimal("0.00")
    assert annual_to_monthly(Decimal("0.00")) == Decimal("0.00")


def test_pension_distinguishes_employee_vs_employer_without_double_counting() -> None:
    """Prove employee pension reduces cash pay once while employer pension is tax-neutral below S11F cap."""
    assert calculate_employee_pension(Decimal("40000.00"), Decimal("7.5"), "percentage") == Decimal(
        "3000.00"
    )
    assert calculate_employee_pension(
        Decimal("40000.00"), Decimal("2500.00"), "fixed_monthly"
    ) == Decimal("2500.00")
    assert calculate_medical_aid_deduction(Decimal("2400.00")) == Decimal("2400.00")

    base_offer = OfferParameters(
        gross_amount=Decimal("40000.00"),
        salary_period="monthly",
        pension_mode="percentage",
        employee_pension_value=Decimal("7.5"),  # R3,000/mo employee contribution
        employer_pension_monthly=Decimal("0.00"),
    )
    with_employer_pension = replace(
        base_offer,
        employer_pension_monthly=Decimal("3000.00"),  # Employer adds R3,000/mo on top
    )

    ps_base = calculate_payslip(base_offer)
    ps_er = calculate_payslip(with_employer_pension)

    # Employer pension increases gross remuneration by R36,000/yr AND increases Section 11F
    # deduction by R36,000/yr -> taxable income, PAYE, and employee net cash pay remain identical!
    assert ps_er.tax.gross_remuneration_annual == ps_base.tax.gross_remuneration_annual + Decimal(
        "36000.00"
    )
    assert (
        ps_er.tax.section_11f_deduction_annual
        == ps_base.tax.section_11f_deduction_annual + Decimal("36000.00")
    )
    assert ps_er.tax.taxable_income_annual == ps_base.tax.taxable_income_annual
    assert ps_er.tax.net_paye_monthly == ps_base.tax.net_paye_monthly
    assert ps_er.employee_pension_monthly == Decimal("3000.00")
    assert ps_er.employer_pension_monthly == Decimal("3000.00")
    assert ps_er.net_take_home_monthly == ps_base.net_take_home_monthly
    assert ps_er.annual_summary.total_employer_contributions_annual == Decimal("36000.00")


def test_calculations_standalone_functions_and_zero_rent() -> None:
    """Verify UIF, monthly deductions, disposable income, effective deduction %, and zero rent."""
    assert calculate_uif_contribution(Decimal("12000.00")) == Decimal("120.00")
    assert calculate_uif_contribution(Decimal("50000.00")) == Decimal("177.12")
    assert calculate_uif_contribution(Decimal("0.00")) == Decimal("0.00")

    ded = calculate_monthly_deductions(
        paye_monthly=Decimal("7436.50"),
        uif_monthly=Decimal("177.12"),
        employee_pension_monthly=Decimal("3375.00"),
        employee_medical_monthly=Decimal("2800.00"),
    )
    assert ded.total == Decimal("13788.62")
    assert (
        calculate_total_monthly_deductions(
            Decimal("7436.50"),
            Decimal("177.12"),
            Decimal("3375.00"),
            Decimal("2800.00"),
        )
        == Decimal("13788.62")
    )

    net = calculate_net_monthly_salary(
        Decimal("45000.00"),
        Decimal("7436.50"),
        Decimal("177.12"),
        Decimal("3375.00"),
        Decimal("2800.00"),
    )
    assert net == Decimal("31211.38")

    # Effective deduction %: 13788.62 / 45000 * 100 = 30.64%
    assert calculate_effective_deduction_percentage(ded.total, Decimal("45000.00")) == Decimal(
        "30.64"
    )
    assert calculate_effective_deduction_percentage(Decimal("0.00"), Decimal("0.00")) == Decimal(
        "0.00"
    )

    # Zero rent scenario
    assert calculate_disposable_income_after_rent(net, Decimal("0.00")) == net
    assert calculate_rent_to_net_percentage(Decimal("0.00"), net) == Decimal("0.00")

    zero_rent_eval = evaluate_offer(
        OfferParameters(
            gross_amount=Decimal("45000.00"),
            area_id="randburg",
            unit_type="one_bed",
            custom_rent_monthly=Decimal("0.00"),
        )
    )
    assert zero_rent_eval.rent.monthly_rent == Decimal("0.00")
    assert zero_rent_eval.remaining_after_rent_monthly == zero_rent_eval.payslip.net_take_home_monthly
    assert zero_rent_eval.rent_to_net_pct == Decimal("0.0")
    assert zero_rent_eval.affordability_band == "Comfortable"


def test_golden_graduate_and_mid_career_end_to_end() -> None:
    """Verify worked graduate and mid-career scenarios to the exact Decimal cent."""
    grad = calculate_payslip(
        OfferParameters(
            gross_amount=Decimal("18000.00"),
            salary_period="monthly",
            age=24,
            pension_mode="percentage",
            employee_pension_value=Decimal("5.0"),
            employee_medical_monthly=Decimal("0.00"),
            medical_beneficiaries=0,
        )
    )
    assert grad.tax.net_paye_monthly == Decimal("1593.00")
    assert grad.tax.employee_uif_monthly == Decimal("177.12")
    assert grad.total_deductions_monthly == Decimal("2670.12")
    assert grad.net_take_home_monthly == Decimal("15329.88")

    mid = evaluate_offer(
        OfferParameters(
            gross_amount=Decimal("45000.00"),
            salary_period="monthly",
            age=32,
            pension_mode="percentage",
            employee_pension_value=Decimal("7.5"),
            employee_medical_monthly=Decimal("2800.00"),
            medical_beneficiaries=2,
            area_id="randburg",
            unit_type="one_bed",
        )
    )
    assert mid.payslip.net_take_home_monthly == Decimal("31211.38")
    assert mid.effective_deduction_pct == Decimal("30.64")
    assert mid.remaining_after_rent_monthly == Decimal("24711.38")
    assert len(mid.formula_explanations) == 4
    for seg in mid.allocation_segments:
        assert seg.color_hex in ALLOWED_PDV_HEX


def test_high_salary_offer_evaluation() -> None:
    """Verify high-earner offer evaluation applies top bracket, S11F cap, and UIF ceiling."""
    high = evaluate_offer(
        OfferParameters(
            gross_amount=Decimal("300000.00"),
            salary_period="monthly",
            age=45,
            pension_mode="percentage",
            employee_pension_value=Decimal("20.0"),  # R60,000/mo = R720,000/yr (> R430k cap)
            employee_medical_monthly=Decimal("8500.00"),
            medical_beneficiaries=4,
            area_id="sandton",
            unit_type="two_bed",
        )
    )
    assert high.payslip.tax.section_11f_deduction_annual == Decimal("430000.00")
    assert high.payslip.tax.non_deductible_retirement_annual == Decimal("290000.00")
    assert high.payslip.tax.employee_uif_monthly == Decimal("177.12")
    assert (
        high.payslip.gross_monthly - high.payslip.total_deductions_monthly
        == high.payslip.net_take_home_monthly
    )


def test_offer_comparison_recommendation_branches() -> None:
    """Verify deterministic recommendation across all four mathematical quadrants."""
    base_a = OfferParameters(
        gross_amount=Decimal("45000.00"),
        area_id="randburg",
        unit_type="one_bed",
    )
    # 1. Offer B stronger on both net and disposable
    cmp_1 = compare_offers(base_a, replace(base_a, gross_amount=Decimal("55000.00")))
    assert cmp_1.recommended_offer == "Offer B"
    assert cmp_1.gross_annual_delta == Decimal("120000.00")
    assert cmp_1.paye_monthly_delta == (
        cmp_1.offer_b.payslip.tax.net_paye_monthly - cmp_1.offer_a.payslip.tax.net_paye_monthly
    )
    assert cmp_1.paye_annual_delta == (
        cmp_1.offer_b.payslip.tax.net_paye_annual - cmp_1.offer_a.payslip.tax.net_paye_annual
    )

    # 2. Location trap: Sandton +R3k gross leaves less disposable after rent
    cmp_2 = compare_offers(
        base_a,
        OfferParameters(gross_amount=Decimal("48000.00"), area_id="sandton", unit_type="one_bed"),
    )
    assert cmp_2.recommended_offer == "Offer A"
    assert cmp_2.net_monthly_delta > Decimal("0.00")
    assert cmp_2.remaining_after_rent_monthly_delta < Decimal("0.00")

    # 3. Lower rent offset
    cmp_3 = compare_offers(base_a, replace(base_a, area_id="roodepoort"))
    assert cmp_3.recommended_offer == "Offer B"

    # 4. Identical disposable income
    cmp_4 = compare_offers(base_a, base_a)
    assert cmp_4.recommended_offer == "Equal"


def test_negative_rent_rejected_in_disposable_calculation() -> None:
    """Verify negative rent raises ValidationError in standalone disposable calculation."""
    with pytest.raises(ValidationError):
        calculate_disposable_income_after_rent(Decimal("30000.00"), Decimal("-100.00"))


@pytest.mark.parametrize(
    ("gross_mo", "expected_paye", "expected_uif", "expected_net"),
    [
        (Decimal("10000.00"), Decimal("315.00"), Decimal("100.00"), Decimal("9585.00")),
        (Decimal("15000.00"), Decimal("1215.00"), Decimal("150.00"), Decimal("13635.00")),
        (Decimal("25000.00"), Decimal("3381.00"), Decimal("177.12"), Decimal("21441.88")),
        (Decimal("35000.00"), Decimal("6134.75"), Decimal("177.12"), Decimal("28688.13")),
        (Decimal("50000.00"), Decimal("11075.58"), Decimal("177.12"), Decimal("38747.30")),
        (Decimal("75000.00"), Decimal("20607.75"), Decimal("177.12"), Decimal("54215.13")),
    ],
)
def test_representative_salaries_without_pension_and_medical_2027(
    gross_mo: Decimal,
    expected_paye: Decimal,
    expected_uif: Decimal,
    expected_net: Decimal,
) -> None:
    """Independently verified SARS 2027 scenarios (Under 65, 0% pension, R0 medical aid)."""
    res = evaluate_offer(
        OfferParameters(
            gross_amount=gross_mo,
            salary_period="monthly",
            age=30,
            pension_mode="percentage",
            employee_pension_value=Decimal("0.0"),
            employee_medical_monthly=Decimal("0.00"),
            medical_beneficiaries=0,
            area_id="randburg",
            unit_type="one_bed",
        )
    )
    assert res.payslip.tax.net_paye_monthly == expected_paye
    assert res.payslip.tax.employee_uif_monthly == expected_uif
    assert res.payslip.net_take_home_monthly == expected_net
    assert res.remaining_after_rent_monthly == expected_net - Decimal("6500.00")


@pytest.mark.parametrize(
    ("gross_mo", "expected_pension", "expected_paye", "expected_uif", "expected_net", "expected_disp"),
    [
        (Decimal("10000.00"), Decimal("750.00"), Decimal("0.00"), Decimal("100.00"), Decimal("6350.00"), Decimal("-150.00")),
        (Decimal("15000.00"), Decimal("1125.00"), Decimal("260.50"), Decimal("150.00"), Decimal("10664.50"), Decimal("4164.50")),
        (Decimal("25000.00"), Decimal("1875.00"), Decimal("2141.50"), Decimal("177.12"), Decimal("18006.38"), Decimal("11506.38")),
        (Decimal("35000.00"), Decimal("2625.00"), Decimal("4569.00"), Decimal("177.12"), Decimal("24828.88"), Decimal("18328.88")),
        (Decimal("50000.00"), Decimal("3750.00"), Decimal("8973.58"), Decimal("177.12"), Decimal("34299.30"), Decimal("27799.30")),
        (Decimal("75000.00"), Decimal("5625.00"), Decimal("17640.33"), Decimal("177.12"), Decimal("48757.55"), Decimal("42257.55")),
    ],
)
def test_representative_salaries_with_pension_and_medical_2027(
    gross_mo: Decimal,
    expected_pension: Decimal,
    expected_paye: Decimal,
    expected_uif: Decimal,
    expected_net: Decimal,
    expected_disp: Decimal,
) -> None:
    """Independently verified SARS 2027 scenarios (7.5% pension, R2,800 medical, 2 members, R6,500 rent)."""
    res = evaluate_offer(
        OfferParameters(
            gross_amount=gross_mo,
            salary_period="monthly",
            age=30,
            pension_mode="percentage",
            employee_pension_value=Decimal("7.5"),
            employee_medical_monthly=Decimal("2800.00"),
            medical_beneficiaries=2,
            area_id="randburg",
            unit_type="one_bed",
        )
    )
    assert res.payslip.employee_pension_monthly == expected_pension
    assert res.payslip.tax.net_paye_monthly == expected_paye
    assert res.payslip.tax.employee_uif_monthly == expected_uif
    assert res.payslip.net_take_home_monthly == expected_net
    assert res.remaining_after_rent_monthly == expected_disp


def test_qa_regressions_rounding_deficit_label_and_negative_net_diagnostic() -> None:
    """Regression coverage for QA-01 (ROUND_HALF_UP), QA-02 (capped rent label), and QA-03 (net <= 0)."""
    # QA-01: format_zar(..., decimals=0) must use ROUND_HALF_UP, not banker's rounding
    assert format_zar(Decimal("100.50"), decimals=0) == "R 101"
    assert format_zar(Decimal("102.50"), decimals=0) == "R 103"
    assert format_zar(Decimal("-100.50"), decimals=0) == "-R 101"

    # QA-02: Rent exceeding net pay labels allocation segment transparently as capped
    deficit_res = evaluate_offer(
        OfferParameters(
            gross_amount=Decimal("10000.00"),
            employee_pension_value=Decimal("7.5"),
            employee_medical_monthly=Decimal("2800.00"),
            medical_beneficiaries=2,
            area_id="sandton",
            unit_type="two_bed",
        )
    )
    assert any(seg.label == "Rent (capped at net)" for seg in deficit_res.allocation_segments)

    # QA-03: Negative net salary emits explicit diagnostic and avoids 999.9% prose
    neg_net_res = evaluate_offer(
        OfferParameters(
            gross_amount=Decimal("25000.00"),
            pension_mode="fixed_monthly",
            employee_pension_value=Decimal("1000.00"),
            employee_medical_monthly=Decimal("23500.00"),
            medical_beneficiaries=1,
            area_id="randburg",
            unit_type="one_bed",
        )
    )
    assert neg_net_res.payslip.net_take_home_monthly < Decimal("0.00")
    assert any("Negative or zero net salary" in note for note in neg_net_res.diagnostics)
    assert any("N/A (net salary is R 0.00 or negative)" in note for note in neg_net_res.diagnostics)
    assert all("999.9%" not in note for note in neg_net_res.diagnostics)
