# Testing Plan — Offer Reality Check (Phase 3 Financial Engine)

## 1. Test Objectives
Verify every statutory calculation in `src/tax_engine.py`, `src/salary_engine.py`, `src/calculations.py`, `src/rent_data.py`, and `src/validation.py` using automated **`pytest`** suites before any UI integration change.

---

## 2. Automated Pytest Coverage Matrix (`tests/`)

| Requirement Category | Test Function(s) | Verification Details |
| :--- | :--- | :--- |
| **Every Tax Bracket** | `test_every_sars_2027_tax_bracket_midpoint` (`test_tax_engine.py`) | Parameterised across all 7 SARS 2027 brackets (`18%`, `26%`, `31%`, `36%`, `39%`, `41%`, `45%`). |
| **Income Immediately Below & Above Each Bracket** | `test_income_immediately_below_at_and_above_each_bracket`, `test_fractional_cent_continuity_across_bracket_threshold` (`test_tax_engine.py`) | Tests `threshold - R 1.00`, `threshold`, `threshold + R 1.00`, and fractional `R 245,100.50` across all 6 bracket transitions. |
| **Tax Rebate Application** | `test_tax_rebate_application_and_thresholds` (`test_tax_engine.py`) | Primary (`R 17,820` at `<65`), Secondary (`R 27,585` at `65–74`), Tertiary (`R 30,834` at `75+`), verifying `R 0.00` PAYE at exact tax-free thresholds and `+R 18.00/yr` at `threshold + R 100`. |
| **UIF Ceiling** | `test_uif_ceiling_boundaries` (`test_tax_engine.py`), `test_calculations_standalone_functions_and_zero_rent` (`test_salary_engine.py`) | Tests `R 0.00`, `R 8,500.00`, `R 17,711.00` (`R 177.11`), `R 17,712.00` (`R 177.12`), `R 17,713.00` (`R 177.12`), and `R 250,000.00` (`R 177.12`). |
| **Medical Aid Tax Credits** | `test_medical_aid_tax_credits_s6a` (`test_tax_engine.py`) | Tests `0, 1, 2, 3, 5` beneficiaries with active contributions and verifies `R 0.00` credit when medical contribution is `R 0.00`. |
| **Pension Contributions & No Double-Counting** | `test_retirement_deduction_s11f_percentage_and_430k_cap`, `test_pension_distinguishes_employee_vs_employer_without_double_counting` (`test_salary_engine.py`) | Verifies percentage vs. fixed-Rand employee pension, Section 11F `27.5%` and `R 430,000` caps, and proves employer pension is treated as a fringe benefit + Section 11F deduction without reducing employee cash take-home pay. |
| **Zero Salary** | `test_zero_salary_and_high_salary_tax_behaviour`, `test_positive_salary_validation_rejects_zero_negative_missing_or_invalid` | Verifies low-level engine functions return `R 0.00` and `0.0%` safely on `Decimal("0.00")` without division-by-zero, while `validate_positive_salary(0)` rejects zero gross salary inputs. |
| **High Salary** | `test_zero_salary_and_high_salary_tax_behaviour`, `test_high_salary_offer_evaluation` | Tests `R 3,600,000/year` (`R 300,000/month`) hitting the `45%` marginal bracket, the `R 430,000/year` Section 11F cap, and the `R 177.12/month` UIF ceiling. |
| **Zero Rent** | `test_calculations_standalone_functions_and_zero_rent`, `test_custom_rent_override_including_zero_rent` | Verifies `R 0.00` rent yields `Disposable Income == Net Salary`, `Rent-to-Net % == 0.0%`, and `"Comfortable"` status. |
| **Negative or Invalid Input** | `test_validation.py` (all parameterised cases), `test_negative_inputs_rejected_by_tax_engine`, `test_negative_rent_rejected_in_disposable_calculation` | Rejects `None`, empty strings, non-numeric strings, booleans, `NaN`, `Infinity`, negative salaries/deductions/rents, invalid percentages (`<0%`, `>=100%`), invalid dependant counts, and deductions `>=` gross salary. |

---

## 3. Execution Command

```bash
.venv/bin/pytest -v
```
