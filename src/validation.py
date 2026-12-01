"""Input validation and Decimal coercion utilities for Offer Reality Check.

Implements defensive validation for:
- Positive gross salary inputs (monthly or annual)
- Percentage ranges (0% to 100%)
- Non-negative employment deductions (pension, medical aid)
- Valid medical aid dependant / beneficiary counts
- Valid monthly rental inputs (including R 0.00 zero-rent scenarios)
- Missing, null, boolean, NaN, Infinite, or non-numeric data handling
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Iterable, Optional

ZERO = Decimal("0.00")
ONE_CENT = Decimal("0.01")
ONE_TENTH = Decimal("0.1")
HUNDRED = Decimal("100")
TWELVE = Decimal("12")
MAX_ANNUAL_SALARY = Decimal("100000000.00")
MAX_MONTHLY_RENT = Decimal("1000000.00")

VALID_SALARY_PERIODS = ("monthly", "annual")
VALID_PENSION_MODES = ("percentage", "fixed_monthly")


class ValidationError(ValueError):
    """Raised when user salary, deduction, dependant, or rental inputs are invalid."""


def quantize_cents(value: Decimal) -> Decimal:
    """Round a Decimal monetary figure to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(ONE_CENT, rounding=ROUND_HALF_UP)


def quantize_tenths(value: Decimal) -> Decimal:
    """Round a Decimal percentage figure to 1 decimal place using ROUND_HALF_UP."""
    return value.quantize(ONE_TENTH, rounding=ROUND_HALF_UP)


def to_decimal(raw: Any, field_name: str = "Value") -> Decimal:
    """Convert numeric or string input to an exact finite Decimal, rejecting missing or invalid types."""
    if raw is None or isinstance(raw, bool):
        raise ValidationError(f"{field_name} is required and must be a valid number.")

    try:
        if isinstance(raw, Decimal):
            dec = raw
        elif isinstance(raw, int):
            dec = Decimal(raw)
        elif isinstance(raw, float):
            dec = Decimal(str(raw))
        elif isinstance(raw, str):
            cleaned = raw.strip()
            if not cleaned:
                raise ValidationError(f"{field_name} cannot be empty.")
            dec = Decimal(cleaned)
        else:
            raise ValidationError(f"{field_name} must be a numeric value.")
    except InvalidOperation as exc:
        raise ValidationError(f"{field_name} must be a valid numeric value.") from exc

    if not dec.is_finite():
        raise ValidationError(f"{field_name} must be a finite number.")
    return dec


def validate_positive_salary(value: Any, period: str = "monthly") -> Decimal:
    """Validate that gross salary is strictly positive (> R 0.00) and within supported bounds."""
    if period not in VALID_SALARY_PERIODS:
        raise ValidationError(
            f"Salary period must be one of {VALID_SALARY_PERIODS}, got '{period}'."
        )

    amount = quantize_cents(to_decimal(value, "Gross salary"))
    if amount <= ZERO:
        raise ValidationError("Gross salary must be greater than R 0.00.")

    annual_equiv = amount if period == "annual" else quantize_cents(amount * TWELVE)
    if annual_equiv > MAX_ANNUAL_SALARY:
        raise ValidationError(
            f"Annual gross salary exceeds maximum supported limit (R {MAX_ANNUAL_SALARY:,.2f})."
        )
    return amount


def validate_percentage_range(
    value: Any,
    field_name: str = "Percentage",
    min_pct: Decimal = ZERO,
    max_pct: Decimal = HUNDRED,
    allow_max: bool = False,
) -> Decimal:
    """Validate that a percentage lies within [min_pct, max_pct) or [min_pct, max_pct]."""
    pct = quantize_cents(to_decimal(value, field_name))
    if pct < min_pct:
        raise ValidationError(f"{field_name} cannot be less than {min_pct}%.")
    if allow_max and pct > max_pct:
        raise ValidationError(f"{field_name} cannot exceed {max_pct}%.")
    if not allow_max and pct >= max_pct:
        raise ValidationError(f"{field_name} must be less than {max_pct}%.")
    return pct


def validate_non_negative_deduction(value: Any, field_name: str = "Deduction") -> Decimal:
    """Validate that a monetary deduction or contribution is finite and >= R 0.00."""
    deduction = quantize_cents(to_decimal(value, field_name))
    if deduction < ZERO:
        raise ValidationError(f"{field_name} cannot be negative.")
    return deduction


def validate_dependant_count(
    value: Any,
    field_name: str = "Medical scheme beneficiaries",
    max_count: int = 15,
) -> int:
    """Validate non-negative whole-number dependant / beneficiary count."""
    if value is None or isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field_name} must be a whole number.")
    if value < 0 or value > max_count:
        raise ValidationError(f"{field_name} must be between 0 and {max_count}.")
    return value


def validate_age(value: Any, min_age: int = 18, max_age: int = 100) -> int:
    """Validate taxpayer age as a whole number within [min_age, max_age]."""
    if value is None or isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("Age must be a whole number.")
    if not (min_age <= value <= max_age):
        raise ValidationError(f"Age must be between {min_age} and {max_age}.")
    return value


def validate_rent_input(
    value: Any,
    allow_none: bool = False,
) -> Optional[Decimal]:
    """Validate monthly rental input (allowing R 0.00 for zero-rent scenarios, rejecting negatives)."""
    if value is None:
        if allow_none:
            return None
        raise ValidationError("Monthly rent is required.")

    rent = quantize_cents(to_decimal(value, "Monthly rent"))
    if rent < ZERO:
        raise ValidationError("Monthly rent cannot be negative.")
    if rent > MAX_MONTHLY_RENT:
        raise ValidationError(
            f"Monthly rent exceeds maximum supported limit (R {MAX_MONTHLY_RENT:,.2f})."
        )
    return rent


@dataclass(frozen=True)
class OfferParameters:
    """Validated, Decimal-backed input configuration for a single job offer."""

    gross_amount: Decimal
    salary_period: str = "monthly"  # "monthly" | "annual"
    age: int = 30
    pension_mode: str = "percentage"  # "percentage" | "fixed_monthly"
    employee_pension_value: Decimal = Decimal("7.5")
    employer_pension_monthly: Decimal = ZERO
    employee_medical_monthly: Decimal = ZERO
    employer_medical_monthly: Decimal = ZERO
    medical_beneficiaries: int = 0
    area_id: str = "randburg"
    unit_type: str = "one_bed"
    custom_rent_monthly: Optional[Decimal] = None

    @property
    def gross_monthly(self) -> Decimal:
        """Return monthly gross salary quantized to cents."""
        if self.salary_period == "monthly":
            return quantize_cents(self.gross_amount)
        return quantize_cents(self.gross_amount / TWELVE)

    @property
    def gross_annual(self) -> Decimal:
        """Return annual gross salary quantized to cents."""
        if self.salary_period == "annual":
            return quantize_cents(self.gross_amount)
        return quantize_cents(quantize_cents(self.gross_amount) * TWELVE)


def validate_offer_parameters(
    params: OfferParameters,
    valid_areas: Optional[Iterable[str]] = None,
    valid_unit_types: Optional[Iterable[str]] = None,
) -> OfferParameters:
    """Validate and normalize all fields on OfferParameters, returning a clean frozen instance."""
    if params is None or not isinstance(params, OfferParameters):
        raise ValidationError("Offer parameters are required.")

    gross_amount = validate_positive_salary(params.gross_amount, period=params.salary_period)
    gross_monthly = (
        gross_amount
        if params.salary_period == "monthly"
        else quantize_cents(gross_amount / TWELVE)
    )

    age = validate_age(params.age)

    if params.pension_mode not in VALID_PENSION_MODES:
        raise ValidationError(
            f"Pension mode must be one of {VALID_PENSION_MODES}, got '{params.pension_mode}'."
        )

    if params.pension_mode == "percentage":
        ee_pension_val = validate_percentage_range(
            params.employee_pension_value,
            field_name="Employee pension percentage",
            min_pct=ZERO,
            max_pct=HUNDRED,
            allow_max=False,
        )
        ee_pension_monthly = quantize_cents(gross_monthly * (ee_pension_val / HUNDRED))
    else:
        ee_pension_val = validate_non_negative_deduction(
            params.employee_pension_value, field_name="Employee pension contribution"
        )
        ee_pension_monthly = ee_pension_val

    er_pension_monthly = validate_non_negative_deduction(
        params.employer_pension_monthly, field_name="Employer pension contribution"
    )
    ee_medical_monthly = validate_non_negative_deduction(
        params.employee_medical_monthly, field_name="Employee medical aid contribution"
    )
    er_medical_monthly = validate_non_negative_deduction(
        params.employer_medical_monthly, field_name="Employer medical aid subsidy"
    )
    beneficiaries = validate_dependant_count(params.medical_beneficiaries)

    if ee_pension_monthly + ee_medical_monthly >= gross_monthly:
        raise ValidationError(
            "Combined employee pension and medical aid deductions equal or exceed monthly gross salary."
        )

    if not params.area_id or not isinstance(params.area_id, str):
        raise ValidationError("Johannesburg area selection must be a non-empty string.")
    if valid_areas is not None:
        allowed_areas = set(valid_areas)
        if params.area_id not in allowed_areas:
            raise ValidationError(
                f"Unknown Johannesburg area '{params.area_id}'. Valid areas: {sorted(allowed_areas)}."
            )

    if not params.unit_type or not isinstance(params.unit_type, str):
        raise ValidationError("Apartment unit type must be a non-empty string.")
    if valid_unit_types is not None:
        allowed_units = set(valid_unit_types)
        if params.unit_type not in allowed_units:
            raise ValidationError(
                f"Unknown unit type '{params.unit_type}'. Valid unit types: {sorted(allowed_units)}."
            )

    custom_rent = validate_rent_input(params.custom_rent_monthly, allow_none=True)

    return OfferParameters(
        gross_amount=gross_amount,
        salary_period=params.salary_period,
        age=age,
        pension_mode=params.pension_mode,
        employee_pension_value=ee_pension_val,
        employer_pension_monthly=er_pension_monthly,
        employee_medical_monthly=ee_medical_monthly,
        employer_medical_monthly=er_medical_monthly,
        medical_beneficiaries=beneficiaries,
        area_id=params.area_id,
        unit_type=params.unit_type,
        custom_rent_monthly=custom_rent,
    )
