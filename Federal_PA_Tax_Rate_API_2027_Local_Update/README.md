# Federal + PA Tax Rate API (2027 local tax update)

A separate read-only Python/Flask service for Darren's payroll backend. It runs locally on port 5001, so you can call it from your existing application without a third-party API account, key, or subscription.

**Development reference, not production payroll calculation or tax advice.** This service returns rates and withholding tables; it does not compute final paycheck withholding, take money, file returns, determine taxable wages, apply credits or calculate local tax obligations. Consult the official publications and a qualified payroll professional before using it for live payroll. No employee names, SSNs, or bank details are needed. Do not expose the Flask development server to the Internet.

## Setup in VS Code (Windows)

1. Extract the ZIP into a new folder *alongside* your existing payroll project. Open the new folder in VS Code.
2. Open a terminal and run these commands (Python 3.10+):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest -v
.venv\Scripts\python.exe app.py
```

Leave the service running. In another terminal:

```powershell
curl.exe "http://127.0.0.1:5001/health"
curl.exe "http://127.0.0.1:5001/v1/rates?year=2027&region=PA"
curl.exe "http://127.0.0.1:5001/v1/pa/eit?year=2026&psd=530301"
curl.exe "http://127.0.0.1:5001/v1/pa/eit?year=2027&psd=250201"
curl.exe "http://127.0.0.1:5001/v1/pa/lst?year=2027&psd=250201"
```

On macOS/Linux the venv Python path is `.venv/bin/python` and use `curl` instead of `curl.exe`.

## Call from your existing Flask backend

Copy `client_example.py` into your existing project, install `requests` in that project's environment, and call:

```python
from client_example import get_tax_rates, get_pa_eit, get_pa_lst

rate_data = get_tax_rates(2027, "PA")
pa_income_tax_rate = rate_data["pennsylvania"]["income_tax"]["employee_rate"]

# Local reference: pass a real, validated six-digit PSD for the selected year.
eit_data = get_pa_eit(2027, "250201")
lst_data = get_pa_lst(2027, "250201")
# If there are multiple matches, resolve the correct jurisdiction before using.
# Erie city example: EIT resident 0.0165 (1.65%); annual LST 52 USD.
```

If the service runs on another trusted host, set `TAX_RATES_BASE_URL` in the calling backend's environment. Keep it on a trusted private network and add production server, TLS, and authentication controls before remote use. The client uses a timeout and raises on non-success responses; do not treat failed lookups as zero.

## Endpoint contract

| Method | Route | Purpose |
|---|---|---|
| GET | /health | Service status and supported years |
| GET | /v1/rates?year=2026&region=US | Federal payroll rates and income withholding schedules |
| GET | /v1/rates?year=2027&region=PA | Federal plus Pennsylvania state rates |
| GET | /v1/pa/eit?year=2026&psd=530301 | Pennsylvania 2026 local EIT reference rows from TaxLocus |
| GET | /v1/pa/eit?year=2027&psd=250201 | Pennsylvania 2027 local earned-income tax from official register |
| GET | /v1/pa/lst?year=2027&psd=250201 | Pennsylvania 2027 local services tax annual amounts and exemption thresholds |

Rates are fractional decimal **strings** (e.g. `"0.0307"` = 3.07%). Use Python's Decimal, not float, for money calculations. Dollar amounts are identified in the field names. Null means unavailable, employer-specific, or no wage cap as indicated in the associated field and notes. Unknown PSDs return HTTP 404; unsupported years or regions return 422; invalid inputs return 400. Compare both resident and workplace PSDs against the official register. Some PSDs appear in multiple county records; all matching rows are returned instead of an arbitrary selection.

## Data sources and coverage

Data checked Dec 21–22, 2026 (ET). Local 2027 data published December 15, 2026 for rates effective January 1, 2027.

- Federal 2026 and 2027: [IRS Pub 15-T 2026](https://www.irs.gov/pub/irs-prior/p15t--2026.pdf), [Pub 15-T 2027](https://www.irs.gov/publications/p15t), [Pub 15 2026](https://www.irs.gov/pub/irs-prior/p15--2026.pdf), [Pub 15 2027](https://www.irs.gov/pub/irs-prior/p15--2027.pdf). The schedules are the annual percentage-method tables for automated systems; apply the instructions in Worksheet 1A, including W-4 and pay-period adjustments, to calculate withholding. These are not general income-tax brackets. No withholding calculation is implemented in this release.
- Pennsylvania 2026 and 2027: [PA employer withholding](https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/employer-withholding) and [PA unemployment yearly highlights](https://www.pa.gov/agencies/dli/resources/for-employers-and-educators/how-to-file/uc-tax/yearly-tax-highlights). Employer-specific unemployment rates must be entered from an employer's official notice.
- Local EIT: `data/pa_eit_2026.csv` contains 2,627 Pennsylvania reference rows, filtered from the TaxLocus open payroll dataset published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribution: TaxLocus, [taxlocus-data](https://github.com/taxlocus/taxlocus-data) and [payroll coverage](https://taxlocus.com/payroll-tax). Source CSV: https://raw.githubusercontent.com/taxlocus/taxlocus-data/main/data/payroll_local_income_tax.csv ; filter restricted to Pennsylvania and 2026. Each row retains source date and citation. This is not an official government data export; use the [official PA register](https://appssyst.dced.pa.gov/Munstats-public/) and [address lookup](https://apps.dced.pa.gov/munstats-public/findlocaltax.aspx) to confirm before processing real payroll. **2026 LST is not bundled.**
- **2027 local EIT/LST**: official [PA DCED EIT/PIT/LST Tax Register](https://apps.dced.pa.gov/munstats-public/ReportInformation2.aspx?report=EitWithCollector_Dyn_Excel&type=O), December 15, 2026 publication, retrieved December 22, 2026 ET. All 2,624 reporting-year 2027 rows (2,617 unique PSDs across 67 counties) are included in normalized `data/pa_local_2027.csv`. The original state workbook `data/pa_dced_official_2027.xls` is included for audit. Source SHA-256: `4b85bbaca61303da07bb44c98c15d7f2aafc0640733f2980ec307d5a6610cc64`. Municipal nonresident and municipal resident EIT, school EIT and PIT, total resident income tax, municipal/school LST, total LST, exemption dollar thresholds, and published effective dates are retained. Blank effective dates and absent collector details are null in the API; a reported numeric zero is not missing. Percentages are divided by 100, while annual LST and exemption amounts remain USD decimal strings. These are reported reference values, not an opinion on whether a worker qualifies for an exemption or whether a specific withholding amount is owed.

### Refreshing local data
For an updated register, download the official statewide XLS, then run the standalone import helper (the Flask runtime itself does not require xlrd):

```powershell
.venv\Scripts\python.exe -m pip install "xlrd>=2,<3"
.venv\Scripts\python.exe scripts/import_pa_register.py data/pa_dced_official_2027.xls data/pa_local_2027.csv
```

Confirm the reporting year, check record counts against the official register, review any changed data and rerun tests before replacing your working copy. Use the current official register and actual home/work locations to validate payroll. The local withholding selection, Philadelphia's separate wage-tax rules, address-to-PSD resolution, local credits, exemption eligibility and proration are not implemented. LST is annual, not a percentage or a per-paycheck amount; a missing 2026 LST lookup returns 422 rather than zero.

Future releases should ingest verified new-year datasets, record effective dates and retain previous years. Do not automatically copy prior-year local rates into new years.

## Tests

```
python -m unittest -v
```

The included tests cover both years, representative IRS rows, the state tax and unknown employer rate, lookup validation, all 2,617 unique 2027 PSDs for both EIT and LST, duplicate PSD records, source dates, reported zeros, and health. These are API and data sanity tests, not validation of complete payroll compliance. Build verified test payroll calculations separately, including boundary cases, wage-base limits and local rules, before enabling actual payroll.
