# Official Tax & Rental Data Sources

Every statutory constant and rental benchmark in **Offer Reality Check** traces to a published source recorded below.

---

## 1. South African Statutory Tax & Payroll Rules (2027 Tax Year)

1. **Personal Income Tax Brackets, Rebates & Thresholds (`1 March 2026 – 28 February 2027`):**
   - **Authority:** South African Revenue Service (SARS) / National Treasury (2026 Budget Review — `3.4%` inflation adjustment).
   - **Parameters:** 7 brackets (`18%` up to `45%` above `R 1,878,600`); Primary rebate `R 17,820` (`<65` threshold `R 99,000`), Secondary rebate `R 9,765` (`65–74` threshold `R 153,250`), Tertiary rebate `R 3,249` (`75+` threshold `R 171,300`).
   - **Source:** https://www.sars.gov.za/tax-rates/income-tax/rates-of-tax-for-individuals/ (Verified `2026-11-30`).
2. **Medical Scheme Fees Tax Credits — Section 6A (`2026/2027`):**
   - **Authority:** South African Revenue Service (SARS).
   - **Parameters:** `R 376/month` for main member, `R 376/month` for first dependant, `R 254/month` for each additional dependant.
   - **Source:** https://www.sars.gov.za/types-of-tax/personal-income-tax/medical-credits/ (Verified `2026-11-30`).
3. **Retirement Fund Contribution Deduction — Section 11F (`2026/2027`):**
   - **Authority:** South African Revenue Service (SARS) / Income Tax Act Section 11F (amended per 2026 Budget Speech).
   - **Parameters:** Deductible up to `27.5%` of the greater of remuneration or taxable income, subject to an annual monetary cap of `R 430,000` (increased from `R 350,000` effective 1 March 2026).
   - **Source:** https://www.sars.gov.za/types-of-tax/personal-income-tax/tax-on-retirement-lump-sum-benefits/ (Verified `2026-11-30`).
4. **Unemployment Insurance Fund (UIF) Contributions:**
   - **Authority:** Department of Employment and Labour / Unemployment Insurance Contributions Act.
   - **Parameters:** `1%` employee contribution capped at the monthly earnings ceiling of `R 17,712.00` (`R 177.12/month` maximum employee deduction).
   - **Source:** https://www.sars.gov.za/types-of-tax/unemployment-insurance-fund/ (Verified `2026-11-30`).

---

## 2. Greater Johannesburg Rental Market Benchmarks

1. **Provincial Transactional Reference (Gauteng):**
   - **Source:** PayProp Rental Index (Q2 2026).
   - **Benchmarks:** Gauteng provincial average monthly rent `R 9,646.00`; South Africa national average `R 9,715.00`.
   - **URL:** https://www.payprop.com/south-africa/rental-index (Verified `2026-11-30`).
2. **Greater Johannesburg Suburb & Node Asking-Rent Bands:**
   - Benchmark midpoints and published asking-rent ranges (`min`–`max`) stored in `data/rent_estimates.json` are sourced from public Johannesburg residential rental portals (verified `2026-11-30`):
     - **Sandton:** https://www.property24.com/for-rent/sandton/gauteng/109 (`1-Bed: R 7,500–R 14,000`, `2-Bed: R 12,000–R 25,000`)
     - **Rosebank:** https://www.property24.com/for-rent/rosebank/johannesburg/gauteng/5904 (`1-Bed: R 8,400–R 14,000`, `2-Bed: R 18,000–R 28,000`)
     - **Bryanston:** https://www.property24.com/for-rent/bryanston/sandton/gauteng/5199 (`1-Bed: R 7,500–R 11,000`, `2-Bed: R 11,000–R 16,000`)
     - **Bedfordview:** https://www.privateproperty.co.za/to-rent/gauteng/east-rand/bedfordview/46 (`1-Bed: R 6,500–R 11,000`, `2-Bed: R 12,000–R 18,000`)
     - **Fourways:** https://www.property24.com/for-rent/fourways/sandton/gauteng/5215 (`Studio: R 4,500–R 5,500`, `1-Bed: R 6,500–R 9,500`, `2-Bed: R 8,500–R 14,000`)
     - **Midrand:** https://www.property24.com/for-rent/midrand/gauteng/105 (`1-Bed: R 6,000–R 8,300`, `2-Bed: R 8,000–R 11,500`)
     - **Braamfontein:** https://www.property24.com/for-rent/braamfontein/johannesburg/gauteng/5833 (`Studio: R 4,000–R 6,500`, `1-Bed: R 6,000–R 8,500`)
     - **Randburg:** https://www.property24.com/for-rent/randburg/gauteng/103 (`1-Bed: R 5,500–R 8,000`, `2-Bed: R 7,500–R 12,000`)
     - **Roodepoort:** https://www.property24.com/for-rent/roodepoort/gauteng/104 (`1-Bed: R 4,500–R 7,000`, `2-Bed: R 7,000–R 10,500`)

---

## 3. Disclaimer
*Offer Reality Check provides deterministic financial estimates for informational and planning purposes only. Actual monthly payslips may vary due to employer-specific pensionable salary definitions, group risk benefits, travel allowances, or directive adjustments, and actual rentals vary by building security, backup power/water infrastructure, and metered utilities.*
