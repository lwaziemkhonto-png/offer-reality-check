"""Salary conversion, deduction separation, net pay, and annual summary engine.

Payroll Accounting Rules (South African SARS Seventh Schedule & Section 11F):
- Employee pension and medical aid contributions are deducted directly from the employee's
  gross cash salary to arrive at net cash take-home pay.
- Employer pension and medical aid contributions are paid on top of gross cash salary:
  they constitute taxable fringe benefits included in annual gross remuneration for PAYE
  and Section 11F purposes, and are NEVER subtracted from the employee's gross cash salary
  (preventing double-counting).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional

from src.tax_engine import TaxCalculationResult, calculate_tax, load_tax_tables
from src.validation import (
    HUNDRED,
    TWELVE,
    VALID_PENSION_MODES,
    ZERO,
    OfferParameters,
    ValidationError,
    quantize_cents,
    quantize_tenths,
    validate_non_negative_deduction,
    validate_percentage_range,
)


@dataclass(frozen=True)
class AnnualFinancialSummary:
    """Annualised view of gross income, employer benefits, statutory tax, deductions, and net pay."""

    gross_annual_salary: Decimal
    employer_pension_annual: Decimal
    employer_medical_annual: Decimal
    total_employer_contributions_annual: Decimal
    gross_remuneration_annual: Decimal
    deductible_retirement_annual: Decimal
    taxable_income_annual: Decimal
    paye_annual: Decimal
    uif_annual: Decimal
    employee_pension_annual: Decimal
    employee_medical_annual: Decimal
    total_employee_deductions_annual: Decimal
    net_annual_salary: Decimal


@dataclass(frozen=True)
class PayslipBreakdown:
    """Itemised monthly and annual payslip breakdown with exact Decimal cent conservation."""

    gross_monthly: Decimal
    gross_annual: Decimal
    employee_pension_monthly: Decimal
    employee_pension_annual: Decimal
    employer_pension_monthly: Decimal
    employer_pension_annual: Decimal
    employee_medical_monthly: Decimal
    employee_medical_annual: Decimal
    employer_medical_monthly: Decimal
    employer_medical_annual: Decimal
    tax: TaxCalculationResult
    total_deductions_monthly: Decimal
    total_deductions_annual: Decimal
    net_take_home_monthly: Decimal
    net_take_home_annual: Decimal
    net_to_gross_pct: Decimal
    annual_summary: AnnualFinancialSummary
    unclaimed_medical_beneficiaries_warning: bool


def monthly_to_annual(monthly_amount: Decimal) -> Decimal:
    """Convert a monthly Decimal monetary amount to an annual 12-month figure."""
    monthly = validate_non_negative_deduction(monthly_amount, field_name="Monthly amount")
    return quantize_cents(monthly * TWELVE)


def annual_to_monthly(annual_amount: Decimal) -> Decimal:
    """Convert an annual Decimal monetary amount to an equal 12-month monthly figure."""
    annual = validate_non_negative_deduction(annual_amount, field_name="Annual amount")
    return quantize_cents(annual / TWELVE)


def calculate_employee_pension(
    gross_monthly: Decimal,
    pension_value: Decimal,
    pension_mode: str = "percentage",
) -> Decimal:
    """Calculate the employee's monthly pension/retirement deduction without double-counting.

    Supports either a percentage of monthly gross salary ('percentage') or a fixed monthly
    Rand contribution ('fixed_monthly'). Employer contributions are handled separately.
    """
    gross = validate_non_negative_deduction(gross_monthly, field_name="Monthly gross salary")
    if pension_mode not in VALID_PENSION_MODES:
        raise ValidationError(
            f"Pension mode must be one of {VALID_PENSION_MODES}, got '{pension_mode}'."
        )

    if pension_mode == "percentage":
        pct = validate_percentage_range(
            pension_value,
            field_name="Employee pension percentage",
            min_pct=ZERO,
            max_pct=HUNDRED,
            allow_max=False,
        )
        return quantize_cents(gross * (pct / HUNDRED))

    fixed = validate_non_negative_deduction(
        pension_value, field_name="Employee pension contribution"
    )
    if gross > ZERO and fixed >= gross:
        raise ValidationError("Employee pension contribution cannot equal or exceed gross salary.")
    return fixed


def calculate_medical_aid_deduction(employee_medical_monthly: Decimal) -> Decimal:
    """Validate and return the employee's monthly medical aid cash deduction."""
    return validate_non_negative_deduction(
        employee_medical_monthly, field_name="Employee medical aid contribution"
    )


def calculate_net_monthly_salary(
    gross_monthly: Decimal,
    paye_monthly: Decimal,
    uif_monthly: Decimal,
    employee_pension_monthly: Decimal = ZERO,
    employee_medical_monthly: Decimal = ZERO,
) -> Decimal:
    """Calculate net monthly cash take-home pay after statutory and employee deductions.

    Only employee-funded deductions (PAYE, employee UIF, employee pension, employee medical aid)
    reduce gross cash salary; employer-funded fringe benefits are never subtracted here.
    """
    gross = validate_non_negative_deduction(gross_monthly, field_name="Gross monthly salary")
    paye = validate_non_negative_deduction(paye_monthly, field_name="Monthly PAYE")
    uif = validate_non_negative_deduction(uif_monthly, field_name="Monthly UIF")
    pension = validate_non_negative_deduction(
        employee_pension_monthly, field_name="Employee pension"
    )
    medical = validate_non_negative_deduction(
        employee_medical_monthly, field_name="Employee medical aid"
    )

    total_deductions = quantize_cents(paye + uif + pension + medical)
    return quantize_cents(gross - total_deductions)


def calculate_annual_financial_summary(
    gross_annual: Decimal,
    employee_pension_annual: Decimal,
    employer_pension_annual: Decimal,
    employee_medical_annual: Decimal,
    employer_medical_annual: Decimal,
    tax: TaxCalculationResult,
) -> AnnualFinancialSummary:
    """Assemble a reconciled 12-month AnnualFinancialSummary distinguishing employee vs employer items."""
    total_er_annual = quantize_cents(employer_pension_annual + employer_medical_annual)
    total_ee_deductions_annual = quantize_cents(
        tax.net_paye_annual
        + tax.employee_uif_annual
        + employee_pension_annual
        + employee_medical_annual
    )
    net_annual = quantize_cents(gross_annual - total_ee_deductions_annual)

    return AnnualFinancialSummary(
        gross_annual_salary=gross_annual,
        employer_pension_annual=employer_pension_annual,
        employer_medical_annual=employer_medical_annual,
        total_employer_contributions_annual=total_er_annual,
        gross_remuneration_annual=tax.gross_remuneration_annual,
        deductible_retirement_annual=tax.section_11f_deduction_annual,
        taxable_income_annual=tax.taxable_income_annual,
        paye_annual=tax.net_paye_annual,
        uif_annual=tax.employee_uif_annual,
        employee_pension_annual=employee_pension_annual,
        employee_medical_annual=employee_medical_annual,
        total_employee_deductions_annual=total_ee_deductions_annual,
        net_annual_salary=net_annual,
    )


def calculate_payslip(
    params: OfferParameters,
    tax_tables: Optional[dict[str, Any]] = None,
) -> PayslipBreakdown:
    """Compute PAYE, UIF, pension, medical aid, net monthly salary, and annual financial summary."""
    tables = tax_tables or load_tax_tables()

    if params.salary_period == "monthly":
        gross_monthly = quantize_cents(params.gross_amount)
        gross_annual = monthly_to_annual(gross_monthly)
    else:
        gross_annual = quantize_cents(params.gross_amount)
        gross_monthly = annual_to_monthly(gross_annual)

    ee_pension_monthly = calculate_employee_pension(
        gross_monthly=gross_monthly,
        pension_value=params.employee_pension_value,
        pension_mode=params.pension_mode,
    )
    ee_pension_annual = monthly_to_annual(ee_pension_monthly)

    er_pension_monthly = validate_non_negative_deduction(
        params.employer_pension_monthly, field_name="Employer pension contribution"
    )
    er_pension_annual = monthly_to_annual(er_pension_monthly)

    ee_medical_monthly = calculate_medical_aid_deduction(params.employee_medical_monthly)
    ee_medical_annual = monthly_to_annual(ee_medical_monthly)

    er_medical_monthly = validate_non_negative_deduction(
        params.employer_medical_monthly, field_name="Employer medical aid subsidy"
    )
    er_medical_annual = monthly_to_annual(er_medical_monthly)

    # Employer retirement & medical contributions are Seventh Schedule taxable fringe benefits
    gross_remuneration_annual = quantize_cents(
        gross_annual + er_pension_annual + er_medical_annual
    )
    monthly_uif_remuneration = quantize_cents(gross_monthly + er_medical_monthly)

    # Section 11F pools employee + employer retirement once against gross_remuneration_annual
    total_retirement_annual = quantize_cents(ee_pension_annual + er_pension_annual)

    has_medical = (ee_medical_monthly + er_medical_monthly) > ZERO
    unclaimed_warning = params.medical_beneficiaries > 0 and not has_medical

    tax = calculate_tax(
        gross_remuneration_annual=gross_remuneration_annual,
        monthly_uif_remuneration=monthly_uif_remuneration,
        total_retirement_annual=total_retirement_annual,
        age=params.age,
        medical_beneficiaries=params.medical_beneficiaries,
        has_medical_contribution=has_medical,
        tax_tables=tables,
    )

    total_deductions_monthly = quantize_cents(
        tax.net_paye_monthly
        + tax.employee_uif_monthly
        + ee_pension_monthly
        + ee_medical_monthly
    )
    net_take_home_monthly = calculate_net_monthly_salary(
        gross_monthly=gross_monthly,
        paye_monthly=tax.net_paye_monthly,
        uif_monthly=tax.employee_uif_monthly,
        employee_pension_monthly=ee_pension_monthly,
        employee_medical_monthly=ee_medical_monthly,
    )

    annual_summary = calculate_annual_financial_summary(
        gross_annual=gross_annual,
        employee_pension_annual=ee_pension_annual,
        employer_pension_annual=er_pension_annual,
        employee_medical_annual=ee_medical_annual,
        employer_medical_annual=er_medical_annual,
        tax=tax,
    )

    net_to_gross_pct = (
        quantize_tenths((net_take_home_monthly / gross_monthly) * HUNDRED)
        if gross_monthly > ZERO
        else Decimal("0.0")
    )

    return PayslipBreakdown(
        gross_monthly=gross_monthly,
        gross_annual=gross_annual,
        employee_pension_monthly=ee_pension_monthly,
        employee_pension_annual=ee_pension_annual,
        employer_pension_monthly=er_pension_monthly,
        employer_pension_annual=er_pension_annual,
        employee_medical_monthly=ee_medical_monthly,
        employee_medical_annual=ee_medical_annual,
        employer_medical_monthly=er_medical_monthly,
        employer_medical_annual=er_medical_annual,
        tax=tax,
        total_deductions_monthly=total_deductions_monthly,
        total_deductions_annual=annual_summary.total_employee_deductions_annual,
        net_take_home_monthly=net_take_home_monthly,
        net_take_home_annual=annual_summary.net_annual_salary,
        net_to_gross_pct=net_to_gross_pct,
        annual_summary=annual_summary,
        unclaimed_medical_beneficiaries_warning=unclaimed_warning,
    )
