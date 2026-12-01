"""South African SARS 2027 Tax Year (1 March 2026 – 28 February 2027) Decimal tax engine.

Authoritative Statutory Sources:
1. Progressive personal income tax brackets & rebates (Income Tax Act, Section 5 & Section 6):
   SARS Rates of Tax for Individuals (2027 Tax Year: 1 March 2026 – 28 February 2027),
   https://www.sars.gov.za/tax-rates/income-tax/rates-of-tax-for-individuals/
2. Medical Scheme Fees Tax Credits (Income Tax Act, Section 6A):
   SARS Medical Tax Credits (R376 main member, R376 first dependant, R254 each additional),
   https://www.sars.gov.za/types-of-tax/personal-income-tax/medical-credits/
3. Retirement Fund Contribution Deductions (Income Tax Act, Section 11F, amended 2026 Budget):
   Deductible up to min(27.5% of greater of remuneration or taxable income, R430,000/year).
4. Unemployment Insurance Fund (Unemployment Insurance Contributions Act, No. 4 of 2002):
   Employee contribution of 1% subject to the R17,712.00 monthly earnings ceiling (R177.12 max).

All parameters are loaded dynamically from versioned configuration (data/tax_tables_2027.json).
All monetary calculations use decimal.Decimal with ROUND_HALF_UP cent quantization.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Optional

from src.validation import (
    HUNDRED,
    TWELVE,
    ZERO,
    quantize_cents,
    quantize_tenths,
    to_decimal,
    validate_age,
    validate_dependant_count,
    validate_non_negative_deduction,
)

DEFAULT_TAX_TABLE_PATH = Path(__file__).resolve().parent.parent / "data" / "tax_tables_2027.json"


@dataclass(frozen=True)
class TaxBracketInfo:
    """Matched SARS progressive tax bracket parameters for transparent calculation reporting."""

    bracket_index: int
    min_taxable: Decimal
    max_taxable: Optional[Decimal]
    base_tax: Decimal
    excess_over: Decimal
    marginal_rate: Decimal


@dataclass(frozen=True)
class TaxCalculationResult:
    """Complete statutory SARS annual and monthly tax & UIF computation in exact Decimal ZAR."""

    tax_year: int
    gross_remuneration_annual: Decimal
    total_retirement_annual: Decimal
    section_11f_deduction_annual: Decimal
    non_deductible_retirement_annual: Decimal
    taxable_income_annual: Decimal
    matched_bracket: TaxBracketInfo
    gross_normal_tax_annual: Decimal
    age_rebate_annual: Decimal
    medical_credits_monthly: Decimal
    medical_credits_annual: Decimal
    net_paye_annual: Decimal
    net_paye_monthly: Decimal
    employee_uif_monthly: Decimal
    employee_uif_annual: Decimal
    marginal_tax_rate_pct: Decimal
    effective_paye_rate_pct: Decimal
    tax_threshold_annual: Decimal


@lru_cache(maxsize=4)
def load_tax_tables(path: Path | str = DEFAULT_TAX_TABLE_PATH) -> dict[str, Any]:
    """Load and cache versioned SARS tax rules from JSON."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def calculate_retirement_deduction(
    gross_remuneration_annual: Decimal,
    total_retirement_annual: Decimal,
    tax_tables: Optional[dict[str, Any]] = None,
) -> tuple[Decimal, Decimal]:
    """Calculate (deductible_retirement_annual, non_deductible_excess_annual) per SARS Section 11F.

    Section 11F limits total combined employee + employer retirement contributions (pension,
    provident, and retirement annuity funds) to the lesser of:
      - 27.5% of annual remuneration, or
      - the statutory annual monetary ceiling (R 430,000.00 for the 2027 tax year).
    """
    remuneration = validate_non_negative_deduction(
        gross_remuneration_annual, field_name="Annual gross remuneration"
    )
    contribution = validate_non_negative_deduction(
        total_retirement_annual, field_name="Annual retirement contribution"
    )

    tables = tax_tables or load_tax_tables()
    s11f = tables["retirement_deduction_s11f"]
    max_rate = to_decimal(s11f["max_remuneration_rate"], "Section 11F max rate")
    annual_cap = quantize_cents(to_decimal(s11f["annual_cap"], "Section 11F annual cap"))

    rate_limit = quantize_cents(remuneration * max_rate)
    deductible = min(contribution, rate_limit, annual_cap)
    excess = max(ZERO, quantize_cents(contribution - deductible))
    return deductible, excess


# Alias retained for explicit statutory naming
calculate_section_11f_deduction = calculate_retirement_deduction


def match_tax_bracket(
    taxable_income_annual: Decimal,
    tax_tables: Optional[dict[str, Any]] = None,
) -> TaxBracketInfo:
    """Locate the applicable SARS 2027 progressive income tax bracket (1-based index)."""
    income = validate_non_negative_deduction(
        taxable_income_annual, field_name="Annual taxable income"
    )
    tables = tax_tables or load_tax_tables()
    brackets = tables["brackets"]

    chosen_idx = 0
    if income > ZERO:
        for idx in range(len(brackets) - 1, -1, -1):
            excess_over = to_decimal(brackets[idx]["excess_over"], "Bracket excess_over")
            if income > excess_over:
                chosen_idx = idx
                break

    b = brackets[chosen_idx]
    max_raw = b["max_taxable"]
    return TaxBracketInfo(
        bracket_index=chosen_idx + 1,
        min_taxable=quantize_cents(to_decimal(b["min_taxable"], "Bracket min_taxable")),
        max_taxable=(
            quantize_cents(to_decimal(max_raw, "Bracket max_taxable"))
            if max_raw is not None
            else None
        ),
        base_tax=quantize_cents(to_decimal(b["base_tax"], "Bracket base_tax")),
        excess_over=quantize_cents(to_decimal(b["excess_over"], "Bracket excess_over")),
        marginal_rate=to_decimal(b["marginal_rate"], "Bracket marginal_rate"),
    )


def calculate_gross_normal_tax(
    taxable_income_annual: Decimal,
    tax_tables: Optional[dict[str, Any]] = None,
) -> tuple[Decimal, Decimal]:
    """Return (gross_normal_tax_annual, marginal_rate_decimal) before rebates and credits."""
    income = validate_non_negative_deduction(
        taxable_income_annual, field_name="Annual taxable income"
    )
    info = match_tax_bracket(income, tax_tables=tax_tables)
    if income <= ZERO:
        return ZERO, info.marginal_rate
    tax = quantize_cents(info.base_tax + (income - info.excess_over) * info.marginal_rate)
    return tax, info.marginal_rate


def calculate_progressive_annual_tax(
    taxable_income_annual: Decimal,
    tax_tables: Optional[dict[str, Any]] = None,
) -> Decimal:
    """Calculate progressive annual normal tax before rebates and medical credits."""
    gross_tax, _ = calculate_gross_normal_tax(taxable_income_annual, tax_tables=tax_tables)
    return gross_tax


def calculate_age_rebate_and_threshold(
    age: int,
    tax_tables: Optional[dict[str, Any]] = None,
) -> tuple[Decimal, Decimal]:
    """Return (annual_age_rebate, annual_tax_free_threshold) per SARS Section 6.

    - Primary rebate: all natural persons (< 65 and older)
    - Secondary rebate: cumulative addition for taxpayers aged 65 and older
    - Tertiary rebate: cumulative addition for taxpayers aged 75 and older
    """
    validated_age = validate_age(age)
    tables = tax_tables or load_tax_tables()
    rebates = tables["rebates"]
    thresholds = tables["thresholds"]

    rebate = quantize_cents(to_decimal(rebates["primary"], "Primary rebate"))
    threshold = quantize_cents(to_decimal(thresholds["under_65"], "Under-65 threshold"))

    if validated_age >= 65:
        rebate = quantize_cents(
            rebate + to_decimal(rebates["secondary_65_plus"], "Secondary rebate")
        )
        threshold = quantize_cents(to_decimal(thresholds["age_65_to_74"], "Age 65-74 threshold"))
    if validated_age >= 75:
        rebate = quantize_cents(
            rebate + to_decimal(rebates["tertiary_75_plus"], "Tertiary rebate")
        )
        threshold = quantize_cents(to_decimal(thresholds["age_75_plus"], "Age 75+ threshold"))

    return rebate, threshold


def calculate_annual_rebate(
    age: int,
    tax_tables: Optional[dict[str, Any]] = None,
) -> Decimal:
    """Return total applicable annual tax rebate (primary + age-eligible secondary/tertiary)."""
    rebate, _ = calculate_age_rebate_and_threshold(age, tax_tables=tax_tables)
    return rebate


def calculate_medical_tax_credits(
    medical_beneficiaries: int,
    has_medical_contribution: bool = True,
    tax_tables: Optional[dict[str, Any]] = None,
) -> tuple[Decimal, Decimal]:
    """Return (monthly_credit, annual_credit) under SARS Section 6A Medical Scheme Fees Tax Credits.

    Section 6A credits apply only when contributions are paid toward a registered medical scheme.
    For 2026/2027: R 376/month main member, R 376/month first dependant, R 254/month per additional.
    """
    count = validate_dependant_count(medical_beneficiaries)
    if count == 0 or not has_medical_contribution:
        return ZERO, ZERO

    tables = tax_tables or load_tax_tables()
    mtc = tables["medical_tax_credits_s6a_monthly"]
    main_credit = to_decimal(mtc["main_member"], "Main member MTC")
    first_dep = to_decimal(mtc["first_dependant"], "First dependant MTC")
    add_dep = to_decimal(mtc["additional_dependant"], "Additional dependant MTC")

    if count == 1:
        monthly = quantize_cents(main_credit)
    elif count == 2:
        monthly = quantize_cents(main_credit + first_dep)
    else:
        monthly = quantize_cents(main_credit + first_dep + Decimal(count - 2) * add_dep)

    return monthly, quantize_cents(monthly * TWELVE)


def calculate_employee_uif(
    monthly_uif_remuneration: Decimal,
    tax_tables: Optional[dict[str, Any]] = None,
) -> tuple[Decimal, Decimal]:
    """Return (monthly_employee_uif, annual_employee_uif) at 1% capped at R 17,712.00/month."""
    remuneration = validate_non_negative_deduction(
        monthly_uif_remuneration, field_name="Monthly UIF remuneration"
    )
    tables = tax_tables or load_tax_tables()
    uif_cfg = tables["uif"]
    rate = to_decimal(uif_cfg["employee_rate"], "UIF employee rate")
    ceiling = quantize_cents(to_decimal(uif_cfg["monthly_earnings_ceiling"], "UIF ceiling"))

    contributable = min(remuneration, ceiling)
    monthly_uif = quantize_cents(contributable * rate)
    return monthly_uif, quantize_cents(monthly_uif * TWELVE)


def calculate_monthly_paye(
    gross_remuneration_annual: Decimal,
    total_retirement_annual: Decimal = ZERO,
    age: int = 30,
    medical_beneficiaries: int = 0,
    has_medical_contribution: bool = False,
    tax_tables: Optional[dict[str, Any]] = None,
) -> Decimal:
    """Estimate monthly PAYE after Section 11F deduction, Section 6 age rebates, and Section 6A credits."""
    tables = tax_tables or load_tax_tables()
    remuneration = validate_non_negative_deduction(
        gross_remuneration_annual, field_name="Annual gross remuneration"
    )
    if remuneration == ZERO:
        return ZERO

    s11f_deduction, _ = calculate_retirement_deduction(
        remuneration, total_retirement_annual, tax_tables=tables
    )
    taxable_income = max(ZERO, quantize_cents(remuneration - s11f_deduction))
    gross_tax = calculate_progressive_annual_tax(taxable_income, tax_tables=tables)
    rebate = calculate_annual_rebate(age, tax_tables=tables)
    _, mtc_annual = calculate_medical_tax_credits(
        medical_beneficiaries,
        has_medical_contribution=has_medical_contribution,
        tax_tables=tables,
    )
    net_paye_annual = max(ZERO, quantize_cents(gross_tax - rebate - mtc_annual))
    return quantize_cents(net_paye_annual / TWELVE)


def calculate_tax(
    gross_remuneration_annual: Decimal,
    monthly_uif_remuneration: Decimal,
    total_retirement_annual: Decimal = ZERO,
    age: int = 30,
    medical_beneficiaries: int = 0,
    has_medical_contribution: bool = False,
    tax_tables: Optional[dict[str, Any]] = None,
) -> TaxCalculationResult:
    """Compute a complete SARS 2027 Tax Year breakdown in exact Decimal Rand."""
    tables = tax_tables or load_tax_tables()
    remuneration = validate_non_negative_deduction(
        gross_remuneration_annual, field_name="Annual gross remuneration"
    )

    s11f_deduction, excess_retirement = calculate_retirement_deduction(
        remuneration, total_retirement_annual, tax_tables=tables
    )
    taxable_income = max(ZERO, quantize_cents(remuneration - s11f_deduction))
    bracket_info = match_tax_bracket(taxable_income, tax_tables=tables)
    gross_tax, marginal_rate = calculate_gross_normal_tax(taxable_income, tax_tables=tables)
    age_rebate, threshold = calculate_age_rebate_and_threshold(age, tax_tables=tables)
    mtc_monthly, mtc_annual = calculate_medical_tax_credits(
        medical_beneficiaries,
        has_medical_contribution=has_medical_contribution,
        tax_tables=tables,
    )

    net_paye_annual = max(ZERO, quantize_cents(gross_tax - age_rebate - mtc_annual))
    net_paye_monthly = quantize_cents(net_paye_annual / TWELVE)
    uif_monthly, uif_annual = calculate_employee_uif(monthly_uif_remuneration, tax_tables=tables)

    effective_rate_pct = (
        quantize_tenths((net_paye_annual / remuneration) * HUNDRED)
        if remuneration > ZERO
        else Decimal("0.0")
    )
    marginal_rate_pct = quantize_tenths(marginal_rate * HUNDRED)

    return TaxCalculationResult(
        tax_year=int(tables["tax_year"]),
        gross_remuneration_annual=remuneration,
        total_retirement_annual=quantize_cents(
            validate_non_negative_deduction(total_retirement_annual, "Annual retirement")
        ),
        section_11f_deduction_annual=s11f_deduction,
        non_deductible_retirement_annual=excess_retirement,
        taxable_income_annual=taxable_income,
        matched_bracket=bracket_info,
        gross_normal_tax_annual=gross_tax,
        age_rebate_annual=age_rebate,
        medical_credits_monthly=mtc_monthly,
        medical_credits_annual=mtc_annual,
        net_paye_annual=net_paye_annual,
        net_paye_monthly=net_paye_monthly,
        employee_uif_monthly=uif_monthly,
        employee_uif_annual=uif_annual,
        marginal_tax_rate_pct=marginal_rate_pct,
        effective_paye_rate_pct=effective_rate_pct,
        tax_threshold_annual=threshold,
    )
