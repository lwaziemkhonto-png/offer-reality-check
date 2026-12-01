# Financial Calculation Methodology — Offer Reality Check (Phase 3 Engine)

All calculations implement official statutory rules for the **South African SARS 2027 Tax Year (`1 March 2026 – 28 February 2027`)** using Python's `decimal.Decimal` type with `ROUND_HALF_UP` cent quantization (`Decimal("0.01")`). All rates, thresholds, rebates, medical credits, and UIF parameters live in versioned configuration (`data/tax_tables_2027.json`).

---

## 1. Module Architecture & Authoritative Sources

| Module | Functions Implemented | Authoritative Statutory / Data Source |
| :--- | :--- | :--- |
| `src/tax_engine.py` | `calculate_progressive_annual_tax`, `calculate_annual_rebate`, `calculate_medical_tax_credits`, `calculate_retirement_deduction`, `calculate_monthly_paye`, `calculate_employee_uif`, `calculate_tax` | Income Tax Act (No. 58 of 1962) Sections 5, 6, 6A, 11F & Seventh Schedule; SARS 2027 Tax Year Pocket Guide (`1 Mar 2026 – 28 Feb 2027`); Unemployment Insurance Contributions Act (No. 4 of 2002). |
| `src/salary_engine.py` | `monthly_to_annual`, `annual_to_monthly`, `calculate_employee_pension`, `calculate_medical_aid_deduction`, `calculate_net_monthly_salary`, `calculate_annual_financial_summary`, `calculate_payslip` | SARS Employers Guide to PAYE (EMP201 / Seventh Schedule fringe benefit reconciliation). |
| `src/calculations.py` | `calculate_uif_contribution`, `calculate_monthly_deductions`, `calculate_total_monthly_deductions`, `calculate_disposable_income_after_rent`, `calculate_effective_deduction_percentage`, `calculate_rent_to_net_percentage`, `evaluate_offer`, `compare_offers` | SARS statutory payroll rules + Greater Johannesburg rental dataset (`data/rent_estimates.json`). |
| `src/validation.py` | `validate_positive_salary`, `validate_percentage_range`, `validate_non_negative_deduction`, `validate_dependant_count`, `validate_rent_input`, `validate_age`, `validate_offer_parameters` | Defensive domain boundary guards (`Decimal` exact coercion). |

---

## 2. Step-by-Step Mathematical Specification

### 2.1 Gross Salary Conversions (`salary_engine.py`)
- **Monthly to Annual:** `monthly_to_annual(G_monthly) = quantize_cents(G_monthly × 12)`
- **Annual to Monthly:** `annual_to_monthly(G_annual) = quantize_cents(G_annual / 12)`

### 2.2 Employee vs. Employer Contributions — Zero Double-Counting (`salary_engine.py`)
1. **Employee Pension Contribution ($P_{\text{ee, monthly}}$):**
   $$P_{\text{ee, monthly}} = \begin{cases} \text{quantize\_cents}\left(G_{\text{monthly}} \times \frac{p}{100}\right) & \text{if percentage mode} \\ \text{quantize\_cents}(P_{\text{fixed}}) & \text{if fixed monthly ZAR mode} \end{cases}$$
2. **Employee Medical Aid Deduction ($M_{\text{ee, monthly}}$):**
   Paid out of employee gross cash salary.
3. **Employer Contributions ($P_{\text{er, monthly}}, M_{\text{er, monthly}}$):**
   Paid by the employer *on top of* gross cash salary. Under the Seventh Schedule of the Income Tax Act, employer contributions are added to annual gross remuneration for tax calculation:
   $$R_{\text{annual}} = G_{\text{annual}} + 12 \times P_{\text{er, monthly}} + 12 \times M_{\text{er, monthly}}$$
   Crucially, employer contributions are **never** subtracted from $G_{\text{monthly}}$ when calculating net cash take-home pay, preventing double-counting.

### 2.3 Section 11F Retirement Deduction (`tax_engine.py`)
Total combined annual retirement contributions $P_{\text{total, annual}} = 12 \times (P_{\text{ee, monthly}} + P_{\text{er, monthly}})$ are deductible up to the lesser of **27.5%** of annual remuneration or **R 430,000.00/year** (2026 Budget limit for the 2027 tax year):
$$D_{11\text{F}} = \min\left(P_{\text{total, annual}},\; \text{quantize\_cents}(0.275 \times R_{\text{annual}}),\; \text{R }430{,}000.00\right)$$
$$\text{TaxableIncome}_{\text{annual}} = \max\left(\text{R }0.00,\; R_{\text{annual}} - D_{11\text{F}}\right)$$

### 2.4 Progressive Annual Normal Tax (`tax_engine.py`)
Evaluated against the 7 SARS 2027 brackets in `data/tax_tables_2027.json`:

| Bracket | Taxable Income (Annual ZAR) | Base Tax (ZAR) | Marginal Rate | Excess Over (ZAR) |
| :--- | :--- | ---: | ---: | ---: |
| **1** | `R 0 – R 245,100` | `R 0` | `18%` | `R 0` |
| **2** | `R 245,101 – R 383,100` | `R 44,118` | `26%` | `R 245,100` |
| **3** | `R 383,101 – R 530,200` | `R 79,998` | `31%` | `R 383,100` |
| **4** | `R 530,201 – R 695,800` | `R 125,599` | `36%` | `R 530,200` |
| **5** | `R 695,801 – R 887,000` | `R 185,215` | `39%` | `R 695,800` |
| **6** | `R 887,001 – R 1,878,600` | `R 259,783` | `41%` | `R 887,000` |
| **7** | `R 1,878,601 and above` | `R 666,339` | `45%` | `R 1,878,600` |

$$\text{Tax}_{\text{gross}} = \text{quantize\_cents}\left(\text{BaseTax} + r_{\text{marginal}} \times (\text{TaxableIncome}_{\text{annual}} - \text{ExcessOver})\right)$$

### 2.5 Annual Rebates, Section 6A Medical Credits & Monthly PAYE (`tax_engine.py`)
1. **Section 6 Age Rebates:**
   - Under 65: Primary = `R 17,820.00` (Tax-free threshold: `R 99,000.00`)
   - 65 to 74: Primary + Secondary = `R 17,820.00 + R 9,765.00 = R 27,585.00` (Threshold: `R 153,250.00`)
   - 75 and older: Primary + Secondary + Tertiary = `R 27,585.00 + R 3,249.00 = R 30,834.00` (Threshold: `R 171,300.00`)
2. **Section 6A Medical Scheme Fees Tax Credits (when medical contributions $> \text{R }0.00$):**
   - $1$ member: `R 376.00/month` (`R 4,512.00/year`)
   - $2$ members: `R 752.00/month` (`R 9,024.00/year`)
   - $n \ge 3$ members: `R 752.00 + R 254.00 × (n - 2)` per month
3. **Net Annual & Monthly PAYE:**
   $$\text{PAYE}_{\text{annual}} = \max\left(\text{R }0.00,\; \text{Tax}_{\text{gross}} - \text{Rebate}_{\text{annual}} - \text{MTC}_{\text{annual}}\right)$$
   $$\text{PAYE}_{\text{monthly}} = \text{quantize\_cents}\left(\frac{\text{PAYE}_{\text{annual}}}{12}\right)$$

### 2.6 UIF, Deductions, Net Salary & Post-Rent Ratios (`calculations.py`)
1. **UIF Employee Contribution (`1%` subject to `R 17,712.00/month` ceiling):**
   $$\text{UIF}_{\text{monthly}} = \text{quantize\_cents}\left(\min\left(G_{\text{monthly}} + M_{\text{er, monthly}},\; \text{R }17{,}712.00\right) \times 0.01\right) \le \text{R }177.12$$
2. **Total Monthly Deductions & Effective Deduction Percentage:**
   $$D_{\text{monthly}} = \text{PAYE}_{\text{monthly}} + \text{UIF}_{\text{monthly}} + P_{\text{ee, monthly}} + M_{\text{ee, monthly}}$$
   $$\text{EffectiveDeduction\%} = \text{quantize\_cents}\left(\frac{D_{\text{monthly}}}{G_{\text{monthly}}} \times 100\right)$$
3. **Net Monthly Salary & Disposable Income After Rent:**
   $$\text{Net}_{\text{monthly}} = G_{\text{monthly}} - D_{\text{monthly}}$$
   $$\text{Disposable}_{\text{monthly}} = \text{Net}_{\text{monthly}} - \text{Rent}_{\text{monthly}}$$
   $$\text{RentToNet\%} = \text{quantize\_cents}\left(\frac{\text{Rent}_{\text{monthly}}}{\text{Net}_{\text{monthly}}} \times 100\right)$$
