"""Financial ratios, monthly deductions, disposable income, and offer comparison calculations.

Implements reusable Decimal functions for:
- UIF employee contribution (1% capped at R 17,712.00/month = R 177.12 max)
- Itemised monthly deductions and total monthly deductions
- Disposable income after rent (Net Monthly Salary - Monthly Rent)
- Effective deduction percentage (Total Monthly Deductions / Gross Monthly Salary)
- Rent-to-net-income percentage (Monthly Rent / Net Monthly Salary)
- Full single-offer evaluation and two-offer factual comparison
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional

from src.rent_data import (
    JohannesburgRentEstimate,
    get_affordability_guidelines,
    get_rent_estimate,
    list_johannesburg_areas,
    list_unit_types,
    load_rent_estimates,
)
from src.salary_engine import PayslipBreakdown, calculate_payslip
from src.tax_engine import calculate_employee_uif, load_tax_tables
from src.validation import (
    HUNDRED,
    TWELVE,
    ZERO,
    OfferParameters,
    quantize_cents,
    quantize_tenths,
    to_decimal,
    validate_non_negative_deduction,
    validate_offer_parameters,
    validate_rent_input,
)

EXPLICIT_ASSUMPTIONS: tuple[str, ...] = (
    "Regular monthly payroll smoothing: annual SARS PAYE is divided evenly across 12 standard monthly pay periods.",
    "South African tax-resident natural person subject to SARS 2027 Tax Year (1 March 2026 – 28 February 2027) progressive brackets.",
    "Payroll pension/provident/RA contributions qualify immediately under SARS Section 11F up to min(27.5% of remuneration, R 430,000/year).",
    "Employer retirement and medical contributions are treated as Seventh Schedule taxable fringe benefits and are never subtracted from employee gross cash salary.",
    "Medical scheme credits reflect monthly SARS Section 6A rebates when medical aid contributions are active; annual ITR12 Section 6B out-of-pocket claims and travel allowances are excluded.",
    "Benchmark Johannesburg rents reflect unfurnished base monthly apartment rent and exclude metered electricity, water, effluent, fibre, and once-off deposits unless entered via Custom Rent.",
)


@dataclass(frozen=True)
class MonthlyDeductions:
    """Structured itemisation of employee monthly payroll deductions."""

    paye_monthly: Decimal
    uif_monthly: Decimal
    employee_pension_monthly: Decimal
    employee_medical_monthly: Decimal

    @property
    def total(self) -> Decimal:
        """Return exact quantized sum of all monthly employee deductions."""
        return quantize_cents(
            self.paye_monthly
            + self.uif_monthly
            + self.employee_pension_monthly
            + self.employee_medical_monthly
        )


@dataclass(frozen=True)
class LedgerRow:
    """Single structured row in a monthly/annual financial breakdown."""

    line_item: str
    share_of_gross_pct: Decimal
    monthly_zar: Decimal
    annual_zar: Decimal
    is_emphasis: bool = False


@dataclass(frozen=True)
class AllocationSegment:
    """Proportional slice of Gross Monthly Income for 100% allocation visualisations."""

    label: str
    monthly_zar: Decimal
    share_of_gross_pct: Decimal
    color_hex: str


@dataclass(frozen=True)
class FormulaExplanation:
    """Dynamic step-by-step statutory explanation populated with the user's actual numbers."""

    step_code: str
    title: str
    formula_expression: str
    explanation: str


@dataclass(frozen=True)
class OfferEvaluationResult:
    """Complete salary-to-post-rent evaluation for a single job offer."""

    parameters: OfferParameters
    payslip: PayslipBreakdown
    monthly_deductions: MonthlyDeductions
    effective_deduction_pct: Decimal
    rent: JohannesburgRentEstimate
    remaining_after_rent_monthly: Decimal
    remaining_after_rent_annual: Decimal
    disposable_to_gross_pct: Decimal
    rent_to_net_pct: Decimal
    rent_to_gross_pct: Decimal
    recommended_max_rent_monthly: Decimal
    comfortable_max_rent_monthly: Decimal
    affordability_band: str
    position_summary: str
    ledger_rows: tuple[LedgerRow, ...]
    allocation_segments: tuple[AllocationSegment, ...]
    formula_explanations: tuple[FormulaExplanation, ...]
    diagnostics: tuple[str, ...]
    assumptions: tuple[str, ...]


@dataclass(frozen=True)
class OfferComparisonResult:
    """Side-by-side financial comparison between Offer A and Offer B."""

    offer_a: OfferEvaluationResult
    offer_b: OfferEvaluationResult
    gross_monthly_delta: Decimal
    deductions_monthly_delta: Decimal
    net_monthly_delta: Decimal
    net_annual_delta: Decimal
    rent_monthly_delta: Decimal
    remaining_after_rent_monthly_delta: Decimal
    remaining_after_rent_annual_delta: Decimal
    parity_gross_monthly_for_b: Decimal
    recommended_offer: str  # "Offer A" | "Offer B" | "Equal"
    verdict: str

    @property
    def gross_annual_delta(self) -> Decimal:
        """Difference in annual gross salary (Offer B minus Offer A)."""
        return quantize_cents(
            self.offer_b.payslip.gross_annual - self.offer_a.payslip.gross_annual
        )

    @property
    def paye_monthly_delta(self) -> Decimal:
        """Difference in estimated monthly PAYE (Offer B minus Offer A)."""
        return quantize_cents(
            self.offer_b.payslip.tax.net_paye_monthly - self.offer_a.payslip.tax.net_paye_monthly
        )

    @property
    def paye_annual_delta(self) -> Decimal:
        """Difference in estimated annual PAYE (Offer B minus Offer A)."""
        return quantize_cents(
            self.offer_b.payslip.tax.net_paye_annual - self.offer_a.payslip.tax.net_paye_annual
        )


# ---------------------------------------------------------------------------
# Phase 3 Core Calculation Functions
# ---------------------------------------------------------------------------


def calculate_uif_contribution(
    monthly_uif_remuneration: Decimal,
    tax_tables: Optional[dict[str, Any]] = None,
) -> Decimal:
    """Calculate monthly UIF employee contribution (1% subject to R 17,712.00 ceiling)."""
    monthly_uif, _ = calculate_employee_uif(monthly_uif_remuneration, tax_tables=tax_tables)
    return monthly_uif


def calculate_monthly_deductions(
    paye_monthly: Decimal,
    uif_monthly: Decimal,
    employee_pension_monthly: Decimal = ZERO,
    employee_medical_monthly: Decimal = ZERO,
) -> MonthlyDeductions:
    """Construct validated itemised MonthlyDeductions."""
    return MonthlyDeductions(
        paye_monthly=validate_non_negative_deduction(paye_monthly, "Monthly PAYE"),
        uif_monthly=validate_non_negative_deduction(uif_monthly, "Monthly UIF"),
        employee_pension_monthly=validate_non_negative_deduction(
            employee_pension_monthly, "Employee pension"
        ),
        employee_medical_monthly=validate_non_negative_deduction(
            employee_medical_monthly, "Employee medical aid"
        ),
    )


def calculate_total_monthly_deductions(
    paye_monthly: Decimal,
    uif_monthly: Decimal,
    employee_pension_monthly: Decimal = ZERO,
    employee_medical_monthly: Decimal = ZERO,
) -> Decimal:
    """Return total monthly employee deductions (PAYE + UIF + employee pension + medical aid)."""
    return calculate_monthly_deductions(
        paye_monthly=paye_monthly,
        uif_monthly=uif_monthly,
        employee_pension_monthly=employee_pension_monthly,
        employee_medical_monthly=employee_medical_monthly,
    ).total


def calculate_disposable_income_after_rent(
    net_monthly_salary: Decimal,
    monthly_rent: Decimal,
) -> Decimal:
    """Return money remaining after subtracting validated monthly rent from net monthly salary."""
    net = quantize_cents(to_decimal(net_monthly_salary, "Net monthly salary"))
    rent = validate_rent_input(monthly_rent, allow_none=False)
    assert rent is not None
    return quantize_cents(net - rent)


def calculate_effective_deduction_percentage(
    total_monthly_deductions: Decimal,
    gross_monthly_salary: Decimal,
) -> Decimal:
    """Calculate total employee deductions as a percentage of gross monthly salary (2 d.p.)."""
    deductions = validate_non_negative_deduction(
        total_monthly_deductions, "Total monthly deductions"
    )
    gross = validate_non_negative_deduction(gross_monthly_salary, "Gross monthly salary")
    if gross == ZERO:
        return ZERO
    return quantize_cents((deductions / gross) * HUNDRED)


def calculate_rent_to_net_percentage(
    monthly_rent: Decimal,
    net_monthly_salary: Decimal,
) -> Decimal:
    """Calculate monthly rent as a percentage of net monthly salary (2 d.p.)."""
    rent = validate_rent_input(monthly_rent, allow_none=False)
    assert rent is not None
    net = quantize_cents(to_decimal(net_monthly_salary, "Net monthly salary"))
    if rent == ZERO:
        return ZERO
    if net <= ZERO:
        return Decimal("999.99")
    return quantize_cents((rent / net) * HUNDRED)


# ---------------------------------------------------------------------------
# Formatting & Presentation Model Builders
# ---------------------------------------------------------------------------


def format_zar(amount: Decimal, decimals: int = 2) -> str:
    """Format a Decimal Rand amount with explicit sign and thousands separators."""
    sign = "-" if amount < ZERO else ""
    abs_val = abs(amount)
    if decimals == 0:
        rounded = abs_val.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return f"{sign}R {rounded:,.0f}"
    q = quantize_cents(abs_val)
    return f"{sign}R {q:,.2f}"


def format_signed_zar(amount: Decimal, decimals: int = 2) -> str:
    """Format a Decimal delta with explicit + or - prefix."""
    if amount > ZERO:
        return f"+{format_zar(amount, decimals=decimals)}"
    if amount < ZERO:
        return format_zar(amount, decimals=decimals)
    return "R 0.00" if decimals == 2 else "R 0"


def _pct_of_gross(amount: Decimal, gross_monthly: Decimal, signed: bool = False) -> Decimal:
    if gross_monthly <= ZERO:
        return Decimal("0.0")
    target = amount if signed else abs(amount)
    return quantize_tenths((target / gross_monthly) * HUNDRED)


def _classify_affordability(
    rent_monthly: Decimal,
    net_monthly: Decimal,
    guidelines: dict[str, Decimal],
) -> tuple[str, Decimal]:
    if rent_monthly == ZERO:
        return "Comfortable", Decimal("0.0")
    if net_monthly <= ZERO:
        return "High Risk", Decimal("999.9")
    ratio_pct = quantize_tenths((rent_monthly / net_monthly) * HUNDRED)
    if ratio_pct <= guidelines["comfortable_max_pct"]:
        return "Comfortable", ratio_pct
    if ratio_pct <= guidelines["recommended_max_pct"]:
        return "Manageable", ratio_pct
    if ratio_pct <= guidelines["stretched_max_pct"]:
        return "Stretched", ratio_pct
    return "High Risk", ratio_pct


def _build_ledger_rows(
    payslip: PayslipBreakdown,
    rent_monthly: Decimal,
    remaining_monthly: Decimal,
    remaining_annual: Decimal,
    location_label: str,
) -> tuple[LedgerRow, ...]:
    gross = payslip.gross_monthly
    rent_annual = quantize_cents(rent_monthly * TWELVE)
    return (
        LedgerRow(
            "Gross Income",
            Decimal("100.0"),
            payslip.gross_monthly,
            payslip.gross_annual,
            is_emphasis=True,
        ),
        LedgerRow(
            "Estimated PAYE (Income Tax)",
            _pct_of_gross(payslip.tax.net_paye_monthly, gross),
            -payslip.tax.net_paye_monthly,
            -payslip.tax.net_paye_annual,
        ),
        LedgerRow(
            "Employee UIF",
            _pct_of_gross(payslip.tax.employee_uif_monthly, gross),
            -payslip.tax.employee_uif_monthly,
            -payslip.tax.employee_uif_annual,
        ),
        LedgerRow(
            "Pension / Retirement Contribution",
            _pct_of_gross(payslip.employee_pension_monthly, gross),
            -payslip.employee_pension_monthly,
            -payslip.employee_pension_annual,
        ),
        LedgerRow(
            "Medical Aid Contribution",
            _pct_of_gross(payslip.employee_medical_monthly, gross),
            -payslip.employee_medical_monthly,
            -payslip.employee_medical_annual,
        ),
        LedgerRow(
            "Estimated Net Salary",
            _pct_of_gross(payslip.net_take_home_monthly, gross, signed=True),
            payslip.net_take_home_monthly,
            payslip.net_take_home_annual,
            is_emphasis=True,
        ),
        LedgerRow(
            f"Monthly Rent ({location_label})",
            _pct_of_gross(rent_monthly, gross),
            -rent_monthly,
            -rent_annual,
        ),
        LedgerRow(
            "Disposable Income After Rent",
            _pct_of_gross(remaining_monthly, gross, signed=True),
            remaining_monthly,
            remaining_annual,
            is_emphasis=True,
        ),
    )


def _build_allocation_segments(
    payslip: PayslipBreakdown,
    rent_monthly: Decimal,
    remaining_monthly: Decimal,
) -> tuple[AllocationSegment, ...]:
    """Partition Gross Monthly Income into non-negative slices strictly in philldevoid greyscale + #0055FF."""
    gross = payslip.gross_monthly
    capped_rent = min(max(ZERO, payslip.net_take_home_monthly), rent_monthly)
    disposable_positive = max(ZERO, remaining_monthly)

    rent_label = (
        "Rent (capped at net)"
        if rent_monthly > payslip.net_take_home_monthly and capped_rent > ZERO
        else "Rent"
    )

    raw_slices = [
        ("PAYE", payslip.tax.net_paye_monthly, "#525252"),
        ("UIF", payslip.tax.employee_uif_monthly, "#737373"),
        ("Pension", payslip.employee_pension_monthly, "#A3A3A3"),
        ("Medical Aid", payslip.employee_medical_monthly, "#D4D4D4"),
        (rent_label, capped_rent, "#0A0A0A"),
        ("Disposable Income", disposable_positive, "#0055FF"),
    ]
    return tuple(
        AllocationSegment(
            label=lbl,
            monthly_zar=val,
            share_of_gross_pct=_pct_of_gross(val, gross),
            color_hex=color,
        )
        for lbl, val, color in raw_slices
        if val > ZERO
    )


def _build_formula_explanations(
    params: OfferParameters,
    payslip: PayslipBreakdown,
    rent: JohannesburgRentEstimate,
    remaining_monthly: Decimal,
    tax_tables: dict[str, Any],
) -> tuple[FormulaExplanation, ...]:
    """Construct live, step-by-step calculation explanations reading limits from versioned config."""
    t = payslip.tax
    b = t.matched_bracket
    s11f_cfg = tax_tables["retirement_deduction_s11f"]
    s11f_pct = quantize_tenths(to_decimal(s11f_cfg["max_remuneration_rate"], "S11F rate") * HUNDRED)
    s11f_cap = quantize_cents(to_decimal(s11f_cfg["annual_cap"], "S11F cap"))

    uif_cfg = tax_tables["uif"]
    uif_ceiling = quantize_cents(to_decimal(uif_cfg["monthly_earnings_ceiling"], "UIF ceiling"))
    uif_max = quantize_cents(to_decimal(uif_cfg["max_monthly_employee_contribution"], "UIF max"))

    fringe_note = ""
    if payslip.employer_pension_annual > ZERO or payslip.employer_medical_annual > ZERO:
        fringe_note = (
            f" (including {format_zar(payslip.employer_pension_annual + payslip.employer_medical_annual, 0)}/yr "
            "employer fringe benefits)"
        )
    step1 = FormulaExplanation(
        step_code="01 // TAXABLE INCOME & SECTION 11F",
        title="Annual Remuneration Less Deductible Retirement",
        formula_expression=(
            f"{format_zar(t.gross_remuneration_annual)} − {format_zar(t.section_11f_deduction_annual)} "
            f"= {format_zar(t.taxable_income_annual)} annual taxable income"
        ),
        explanation=(
            f"Annual remuneration is {format_zar(t.gross_remuneration_annual)}{fringe_note}. "
            f"Under SARS Section 11F, combined retirement contributions ({format_zar(t.total_retirement_annual)}/yr) "
            f"are deductible up to min({s11f_pct}% of remuneration, {format_zar(s11f_cap)}/yr), yielding a deduction "
            f"of {format_zar(t.section_11f_deduction_annual)}/yr."
        ),
    )

    upper_str = format_zar(b.max_taxable, 0) if b.max_taxable is not None else "and above"
    excess_amount = max(ZERO, t.taxable_income_annual - b.excess_over)
    step2 = FormulaExplanation(
        step_code="02 // SARS PAYE, REBATE & SECTION 6A",
        title=f"SARS {t.tax_year} Bracket {b.bracket_index} ({format_zar(b.min_taxable, 0)} – {upper_str} @ {t.marginal_tax_rate_pct}%)",
        formula_expression=(
            f"max(R 0.00, {format_zar(t.gross_normal_tax_annual)} − {format_zar(t.age_rebate_annual)} "
            f"− {format_zar(t.medical_credits_annual)}) ÷ 12 = {format_zar(t.net_paye_monthly)}/month"
        ),
        explanation=(
            f"Gross normal tax is {format_zar(b.base_tax)} base tax plus {t.marginal_tax_rate_pct}% on "
            f"{format_zar(excess_amount)} above {format_zar(b.excess_over, 0)} = {format_zar(t.gross_normal_tax_annual)}/yr. "
            f"Subtracting age-{params.age} statutory rebate ({format_zar(t.age_rebate_annual)}/yr) and "
            f"Section 6A medical scheme credits ({format_zar(t.medical_credits_annual)}/yr across "
            f"{params.medical_beneficiaries} covered member(s)) leaves {format_zar(t.net_paye_annual)}/yr "
            f"({format_zar(t.net_paye_monthly)}/month)."
        ),
    )

    uif_rem_monthly = quantize_cents(payslip.gross_monthly + payslip.employer_medical_monthly)
    capped_uif_base = min(uif_rem_monthly, uif_ceiling)
    step3 = FormulaExplanation(
        step_code="03 // UNEMPLOYMENT INSURANCE FUND (UIF)",
        title="1% Statutory Contribution Subject to Monthly Ceiling",
        formula_expression=(
            f"min({format_zar(uif_rem_monthly)}, {format_zar(uif_ceiling)}) × 1% "
            f"= {format_zar(t.employee_uif_monthly)}/month"
        ),
        explanation=(
            f"Employees contribute 1% of monthly UIF remuneration up to the statutory earnings ceiling of "
            f"{format_zar(uif_ceiling)}/month (maximum {format_zar(uif_max)}/month). "
            f"Contributable base is {format_zar(capped_uif_base)}."
        ),
    )

    rent_origin = "custom input" if rent.is_custom_rent else f"{rent.area_name} {rent.unit_label} benchmark"
    step4 = FormulaExplanation(
        step_code="04 // NET SALARY & DISPOSABLE INCOME",
        title="Gross Less Payroll Deductions, Less Monthly Rent",
        formula_expression=(
            f"{format_zar(payslip.gross_monthly)} − {format_zar(payslip.total_deductions_monthly)} "
            f"= {format_zar(payslip.net_take_home_monthly)} net  |  "
            f"{format_zar(payslip.net_take_home_monthly)} − {format_zar(rent.monthly_rent)} "
            f"= {format_zar(remaining_monthly)} disposable"
        ),
        explanation=(
            f"Subtracting PAYE ({format_zar(t.net_paye_monthly)}), UIF ({format_zar(t.employee_uif_monthly)}), "
            f"employee pension ({format_zar(payslip.employee_pension_monthly)}), and employee medical aid "
            f"({format_zar(payslip.employee_medical_monthly)}) yields {format_zar(payslip.net_take_home_monthly)}/month "
            f"estimated net salary. Subtracting {format_zar(rent.monthly_rent)}/month rent ({rent_origin}) leaves "
            f"{format_zar(remaining_monthly)}/month rent-adjusted disposable income."
        ),
    )

    return (step1, step2, step3, step4)


def _build_diagnostics(
    payslip: PayslipBreakdown,
    effective_deduction_pct: Decimal,
    rent: JohannesburgRentEstimate,
    rent_to_net_pct: Decimal,
    recommended_max_rent: Decimal,
    affordability_band: str,
    remaining_monthly: Decimal,
) -> tuple[str, ...]:
    notes: list[str] = []

    if payslip.net_take_home_monthly <= ZERO:
        notes.append(
            "Negative or zero net salary: Combined PAYE, UIF, pension, and medical aid deductions "
            "equal or exceed gross monthly salary."
        )

    notes.append(
        f"Take-home retention: {payslip.net_to_gross_pct}% of gross income reaches your bank account "
        f"({format_zar(payslip.net_take_home_monthly)} of {format_zar(payslip.gross_monthly)}/month; "
        f"total effective deduction rate is {effective_deduction_pct}%). "
        f"Effective PAYE rate is {payslip.tax.effective_paye_rate_pct}% (marginal rate: {payslip.tax.marginal_tax_rate_pct}%)."
    )

    if payslip.tax.non_deductible_retirement_annual > ZERO:
        notes.append(
            f"Section 11F cap reached: Combined annual retirement contributions exceed the SARS 2026/2027 "
            f"deduction limit by {format_zar(payslip.tax.non_deductible_retirement_annual, 0)}/year."
        )

    if payslip.unclaimed_medical_beneficiaries_warning:
        notes.append(
            "Medical beneficiaries entered with R 0.00 monthly medical aid contribution: SARS Section 6A "
            "tax credits only apply when active medical scheme contributions are paid."
        )

    rent_context = (
        f"Custom rent of {format_zar(rent.monthly_rent)}/month in {rent.area_name}"
        if rent.is_custom_rent
        else (
            f"{rent.area_name} ({rent.unit_label}) benchmark rent of {format_zar(rent.monthly_rent)}/month "
            f"(published range: {format_zar(rent.published_range_min, 0)} – {format_zar(rent.published_range_max, 0)}/month)"
        )
    )
    if payslip.net_take_home_monthly <= ZERO:
        notes.append(
            f"Housing ratio [{affordability_band.upper()}]: {rent_context} equals N/A "
            "(net salary is R 0.00 or negative)."
        )
    else:
        notes.append(
            f"Housing ratio [{affordability_band.upper()}]: {rent_context} equals {rent_to_net_pct}% of net salary "
            f"(30% net-salary guideline: {format_zar(recommended_max_rent)}/month)."
        )

    if remaining_monthly < ZERO:
        notes.append(
            f"Monthly deficit: Entered rent exceeds estimated net salary by {format_zar(abs(remaining_monthly))}/month."
        )

    return tuple(notes)


# ---------------------------------------------------------------------------
# High-Level Offer Evaluation & Comparison Orchestration
# ---------------------------------------------------------------------------


def evaluate_offer(
    params: OfferParameters,
    tax_tables: Optional[dict[str, Any]] = None,
    rent_data: Optional[dict[str, Any]] = None,
) -> OfferEvaluationResult:
    """Validate OfferParameters and compute payslip, deductions, ratios, formulas, and post-rent position."""
    tables = tax_tables or load_tax_tables()
    rents = rent_data or load_rent_estimates()

    validated = validate_offer_parameters(
        params,
        valid_areas=list_johannesburg_areas(rents).keys(),
        valid_unit_types=list_unit_types(rents).keys(),
    )

    payslip = calculate_payslip(validated, tax_tables=tables)
    deductions = calculate_monthly_deductions(
        paye_monthly=payslip.tax.net_paye_monthly,
        uif_monthly=payslip.tax.employee_uif_monthly,
        employee_pension_monthly=payslip.employee_pension_monthly,
        employee_medical_monthly=payslip.employee_medical_monthly,
    )
    effective_ded_pct = calculate_effective_deduction_percentage(
        total_monthly_deductions=deductions.total,
        gross_monthly_salary=payslip.gross_monthly,
    )

    rent_est = get_rent_estimate(
        area_id=validated.area_id,
        unit_type=validated.unit_type,
        custom_rent_monthly=validated.custom_rent_monthly,
        rent_data=rents,
    )

    remaining_monthly = calculate_disposable_income_after_rent(
        net_monthly_salary=payslip.net_take_home_monthly,
        monthly_rent=rent_est.monthly_rent,
    )
    remaining_annual = quantize_cents(
        payslip.net_take_home_annual - quantize_cents(rent_est.monthly_rent * TWELVE)
    )

    guidelines = get_affordability_guidelines(rents)
    band, rent_to_net_pct = _classify_affordability(
        rent_est.monthly_rent, payslip.net_take_home_monthly, guidelines
    )
    rent_to_gross_pct = _pct_of_gross(rent_est.monthly_rent, payslip.gross_monthly)
    disposable_to_gross_pct = _pct_of_gross(remaining_monthly, payslip.gross_monthly, signed=True)

    recommended_max = quantize_cents(
        max(ZERO, payslip.net_take_home_monthly * (guidelines["recommended_max_pct"] / HUNDRED))
    )
    comfortable_max = quantize_cents(
        max(ZERO, payslip.net_take_home_monthly * (guidelines["comfortable_max_pct"] / HUNDRED))
    )

    rent_label = (
        f"{rent_est.area_name} — Custom"
        if rent_est.is_custom_rent
        else f"{rent_est.area_name} — {rent_est.unit_label}"
    )
    ledger = _build_ledger_rows(
        payslip=payslip,
        rent_monthly=rent_est.monthly_rent,
        remaining_monthly=remaining_monthly,
        remaining_annual=remaining_annual,
        location_label=rent_label,
    )
    allocation_segments = _build_allocation_segments(
        payslip=payslip,
        rent_monthly=rent_est.monthly_rent,
        remaining_monthly=remaining_monthly,
    )
    formulas = _build_formula_explanations(
        params=validated,
        payslip=payslip,
        rent=rent_est,
        remaining_monthly=remaining_monthly,
        tax_tables=tables,
    )

    if remaining_monthly >= ZERO:
        summary = (
            f"From a gross monthly income of {format_zar(payslip.gross_monthly)}, statutory tax and "
            f"employment deductions total {format_zar(deductions.total)}, leaving an "
            f"estimated net salary of {format_zar(payslip.net_take_home_monthly)}. After "
            f"{format_zar(rent_est.monthly_rent)} rent in {rent_est.area_name}, your disposable income is "
            f"{format_zar(remaining_monthly)}/month."
        )
    else:
        summary = (
            f"From a gross monthly income of {format_zar(payslip.gross_monthly)}, estimated net salary is "
            f"{format_zar(payslip.net_take_home_monthly)}, which falls short of {format_zar(rent_est.monthly_rent)} "
            f"rent in {rent_est.area_name} by {format_zar(abs(remaining_monthly))}/month."
        )

    diagnostics = _build_diagnostics(
        payslip=payslip,
        effective_deduction_pct=effective_ded_pct,
        rent=rent_est,
        rent_to_net_pct=rent_to_net_pct,
        recommended_max_rent=recommended_max,
        affordability_band=band,
        remaining_monthly=remaining_monthly,
    )

    return OfferEvaluationResult(
        parameters=validated,
        payslip=payslip,
        monthly_deductions=deductions,
        effective_deduction_pct=effective_ded_pct,
        rent=rent_est,
        remaining_after_rent_monthly=remaining_monthly,
        remaining_after_rent_annual=remaining_annual,
        disposable_to_gross_pct=disposable_to_gross_pct,
        rent_to_net_pct=rent_to_net_pct,
        rent_to_gross_pct=rent_to_gross_pct,
        recommended_max_rent_monthly=recommended_max,
        comfortable_max_rent_monthly=comfortable_max,
        affordability_band=band,
        position_summary=summary,
        ledger_rows=ledger,
        allocation_segments=allocation_segments,
        formula_explanations=formulas,
        diagnostics=diagnostics,
        assumptions=EXPLICIT_ASSUMPTIONS,
    )


def _solve_parity_gross_monthly(
    target_remaining_monthly: Decimal,
    template_b: OfferParameters,
    rent_b_monthly: Decimal,
    tax_tables: dict[str, Any],
) -> Decimal:
    """Solve via Decimal binary search for the monthly gross salary in Offer B matching Offer A's disposable income."""
    required_net_monthly = max(Decimal("500.00"), target_remaining_monthly + rent_b_monthly)

    fixed_deductions = template_b.employee_medical_monthly + (
        template_b.employee_pension_value
        if template_b.pension_mode == "fixed_monthly"
        else ZERO
    )
    pct_factor = (
        max(Decimal("0.05"), Decimal("1") - (template_b.employee_pension_value / HUNDRED))
        if template_b.pension_mode == "percentage"
        else Decimal("1")
    )
    low = quantize_cents((fixed_deductions + Decimal("500.00")) / pct_factor)
    high = max(low * Decimal("2"), required_net_monthly * Decimal("3"))

    def net_at_gross(gross_mo: Decimal) -> Decimal:
        probe = replace(template_b, gross_amount=gross_mo, salary_period="monthly")
        return calculate_payslip(probe, tax_tables=tax_tables).net_take_home_monthly

    while net_at_gross(high) < required_net_monthly and high < Decimal("8000000.00"):
        high = quantize_cents(high * Decimal("1.8"))

    for _ in range(45):
        mid = quantize_cents((low + high) / Decimal("2"))
        if mid == low or mid == high:
            break
        if net_at_gross(mid) < required_net_monthly:
            low = mid
        else:
            high = mid

    return high


def _build_factual_recommendation(
    res_a: OfferEvaluationResult,
    res_b: OfferEvaluationResult,
    net_mo_delta: Decimal,
    rent_mo_delta: Decimal,
    rem_mo_delta: Decimal,
    rem_yr_delta: Decimal,
    parity_gross_b: Decimal,
) -> tuple[str, str]:
    """Produce a strictly data-driven recommendation based solely on entered financial inputs."""
    area_a = res_a.rent.area_name
    area_b = res_b.rent.area_name

    if rem_mo_delta > ZERO and net_mo_delta > ZERO:
        return (
            "Offer B",
            (
                f"Based strictly on the entered salaries, deductions, and rents: Offer B ({area_b}) "
                f"increases estimated net income by {format_signed_zar(net_mo_delta)}/month and increases "
                f"rent-adjusted disposable income by {format_signed_zar(rem_mo_delta)}/month "
                f"({format_signed_zar(rem_yr_delta, 0)}/year). On pure cash retention, Offer B is financially stronger."
            ),
        )

    if net_mo_delta > ZERO and rem_mo_delta < ZERO:
        return (
            "Offer A",
            (
                f"Based strictly on the entered figures: although Offer B ({area_b}) increases net monthly salary by "
                f"{format_signed_zar(net_mo_delta)}/month, higher entered rent ({format_signed_zar(rent_mo_delta)}/month) "
                f"outweighs the net pay gain and reduces rent-adjusted disposable income by "
                f"{format_zar(rem_mo_delta)}/month ({format_zar(rem_yr_delta, 0)}/year). "
                f"On post-rent cash retention, Offer A ({area_a}) leaves more disposable income — Offer B would need "
                f"{format_zar(parity_gross_b)}/month gross to break even."
            ),
        )

    if net_mo_delta <= ZERO and rem_mo_delta > ZERO:
        return (
            "Offer B",
            (
                f"Based strictly on the entered figures: although Offer B ({area_b}) yields "
                f"{format_signed_zar(net_mo_delta)}/month in net salary relative to Offer A ({area_a}), "
                f"lower entered rent ({format_signed_zar(rent_mo_delta)}/month) leaves "
                f"{format_signed_zar(rem_mo_delta)}/month ({format_signed_zar(rem_yr_delta, 0)}/year) more "
                f"rent-adjusted disposable income under Offer B."
            ),
        )

    if rem_mo_delta == ZERO:
        pen_a = res_a.payslip.employee_pension_monthly + res_a.payslip.employer_pension_monthly
        pen_b = res_b.payslip.employee_pension_monthly + res_b.payslip.employer_pension_monthly
        pen_note = (
            f" Note that monthly retirement contributions differ ({format_zar(pen_b)}/mo under Offer B vs "
            f"{format_zar(pen_a)}/mo under Offer A)."
            if pen_a != pen_b
            else ""
        )
        return (
            "Equal",
            (
                f"Based strictly on the entered figures: Offer A ({area_a}) and Offer B ({area_b}) produce "
                f"identical rent-adjusted disposable income of {format_zar(res_a.remaining_after_rent_monthly)}/month."
                f"{pen_note}"
            ),
        )

    return (
        "Offer A",
        (
            f"Based strictly on the entered salaries, deductions, and rents: Offer B ({area_b}) yields "
            f"{format_zar(net_mo_delta)}/month in net salary delta and reduces rent-adjusted disposable income by "
            f"{format_zar(rem_mo_delta)}/month ({format_zar(rem_yr_delta, 0)}/year). "
            f"Offer A ({area_a}) is financially stronger; Offer B would require {format_zar(parity_gross_b)}/month "
            f"gross to match Offer A's disposable income."
        ),
    )


def compare_offers(
    params_a: OfferParameters,
    params_b: OfferParameters,
    tax_tables: Optional[dict[str, Any]] = None,
    rent_data: Optional[dict[str, Any]] = None,
) -> OfferComparisonResult:
    """Evaluate two job offers side by side and compute exact Decimal deltas and factual recommendation."""
    tables = tax_tables or load_tax_tables()
    rents = rent_data or load_rent_estimates()

    res_a = evaluate_offer(params_a, tax_tables=tables, rent_data=rents)
    res_b = evaluate_offer(params_b, tax_tables=tables, rent_data=rents)

    gross_delta = quantize_cents(res_b.payslip.gross_monthly - res_a.payslip.gross_monthly)
    ded_delta = quantize_cents(
        res_b.payslip.total_deductions_monthly - res_a.payslip.total_deductions_monthly
    )
    net_mo_delta = quantize_cents(
        res_b.payslip.net_take_home_monthly - res_a.payslip.net_take_home_monthly
    )
    net_yr_delta = quantize_cents(
        res_b.payslip.net_take_home_annual - res_a.payslip.net_take_home_annual
    )
    rent_delta = quantize_cents(res_b.rent.monthly_rent - res_a.rent.monthly_rent)
    rem_mo_delta = quantize_cents(
        res_b.remaining_after_rent_monthly - res_a.remaining_after_rent_monthly
    )
    rem_yr_delta = quantize_cents(
        res_b.remaining_after_rent_annual - res_a.remaining_after_rent_annual
    )

    parity_gross_b = _solve_parity_gross_monthly(
        target_remaining_monthly=res_a.remaining_after_rent_monthly,
        template_b=res_b.parameters,
        rent_b_monthly=res_b.rent.monthly_rent,
        tax_tables=tables,
    )

    recommended_offer, verdict = _build_factual_recommendation(
        res_a=res_a,
        res_b=res_b,
        net_mo_delta=net_mo_delta,
        rent_mo_delta=rent_delta,
        rem_mo_delta=rem_mo_delta,
        rem_yr_delta=rem_yr_delta,
        parity_gross_b=parity_gross_b,
    )

    return OfferComparisonResult(
        offer_a=res_a,
        offer_b=res_b,
        gross_monthly_delta=gross_delta,
        deductions_monthly_delta=ded_delta,
        net_monthly_delta=net_mo_delta,
        net_annual_delta=net_yr_delta,
        rent_monthly_delta=rent_delta,
        remaining_after_rent_monthly_delta=rem_mo_delta,
        remaining_after_rent_annual_delta=rem_yr_delta,
        parity_gross_monthly_for_b=parity_gross_b,
        recommended_offer=recommended_offer,
        verdict=verdict,
    )


def build_payslip_dataframe(result: OfferEvaluationResult) -> Any:
    """Return a formatted pandas DataFrame with Share of Gross %, Monthly ZAR, and Annual ZAR."""
    import pandas as pd

    records = [
        {
            "Line Item": row.line_item,
            "% of Gross": f"{row.share_of_gross_pct:.1f}%",
            "Monthly (ZAR)": format_zar(row.monthly_zar, decimals=2),
            "Annual (ZAR)": format_zar(row.annual_zar, decimals=2),
        }
        for row in result.ledger_rows
    ]
    return pd.DataFrame(records)


def build_comparison_dataframe(comparison: OfferComparisonResult) -> Any:
    """Return a formatted pandas DataFrame comparing Offer A, Offer B, and Difference (B - A)."""
    import pandas as pd

    a = comparison.offer_a
    b = comparison.offer_b
    rows = [
        (
            "Gross Monthly Income",
            a.payslip.gross_monthly,
            b.payslip.gross_monthly,
            comparison.gross_monthly_delta,
        ),
        (
            "Estimated PAYE (Monthly)",
            -a.payslip.tax.net_paye_monthly,
            -b.payslip.tax.net_paye_monthly,
            quantize_cents(-b.payslip.tax.net_paye_monthly - (-a.payslip.tax.net_paye_monthly)),
        ),
        (
            "Employee UIF (Monthly)",
            -a.payslip.tax.employee_uif_monthly,
            -b.payslip.tax.employee_uif_monthly,
            quantize_cents(
                -b.payslip.tax.employee_uif_monthly - (-a.payslip.tax.employee_uif_monthly)
            ),
        ),
        (
            "Pension Contribution (Monthly)",
            -a.payslip.employee_pension_monthly,
            -b.payslip.employee_pension_monthly,
            quantize_cents(
                -b.payslip.employee_pension_monthly - (-a.payslip.employee_pension_monthly)
            ),
        ),
        (
            "Medical Aid Contribution (Monthly)",
            -a.payslip.employee_medical_monthly,
            -b.payslip.employee_medical_monthly,
            quantize_cents(
                -b.payslip.employee_medical_monthly - (-a.payslip.employee_medical_monthly)
            ),
        ),
        (
            "Estimated Net Salary (Monthly)",
            a.payslip.net_take_home_monthly,
            b.payslip.net_take_home_monthly,
            comparison.net_monthly_delta,
        ),
        (
            "Monthly Rent",
            -a.rent.monthly_rent,
            -b.rent.monthly_rent,
            quantize_cents(-b.rent.monthly_rent - (-a.rent.monthly_rent)),
        ),
        (
            "Disposable Income After Rent (Monthly)",
            a.remaining_after_rent_monthly,
            b.remaining_after_rent_monthly,
            comparison.remaining_after_rent_monthly_delta,
        ),
        (
            "Disposable Income After Rent (Annual)",
            a.remaining_after_rent_annual,
            b.remaining_after_rent_annual,
            comparison.remaining_after_rent_annual_delta,
        ),
    ]
    records = [
        {
            "Line Item": label,
            f"Offer A ({a.rent.area_name})": format_zar(val_a, decimals=2),
            f"Offer B ({b.rent.area_name})": format_zar(val_b, decimals=2),
            "Difference (B − A)": format_signed_zar(delta, decimals=2),
        }
        for label, val_a, val_b, delta in rows
    ]
    return pd.DataFrame(records)
