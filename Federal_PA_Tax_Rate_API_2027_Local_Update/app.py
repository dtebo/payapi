"""Read-only federal and Pennsylvania payroll tax reference service."""
from collections import defaultdict
from csv import DictReader
from pathlib import Path
import re

from flask import Flask, jsonify, request

app = Flask(__name__)
ROOT = Path(__file__).resolve().parent
RATES = ("0", "0.10", "0.12", "0.22", "0.24", "0.32", "0.35", "0.37")
FEDERAL = {
    2026: {
        "social_security_wage_base": 184500,
        "standard": {
            "married_joint": ([0,19300,44100,120100,230700,422850,531750,788000], ["0","0","2480","11600","35932","82048","116896","206583.50"]),
            "single_or_married_separate": ([0,7500,19900,57900,113200,209275,263725,648100], ["0","0","1240","5800","17966","41024","58448","192979.25"]),
            "head_of_household": ([0,15550,33250,83000,121250,217300,271750,656150], ["0","0","1770","7740","16155","39207","56631","191171"]),
        },
        "step2_checked": {
            "married_joint": ([0,16100,28500,66500,121800,217875,272325,400450], ["0","0","1240","5800","17966","41024","58448","103291.75"]),
            "single_or_married_separate": ([0,8050,14250,33250,60900,108938,136163,328350], ["0","0","620","2900","8983","20512","29224","96489.63"]),
            "head_of_household": ([0,12075,20925,45800,64925,112950,140175,332375], ["0","0","885","3870","8077.50","19603.50","28315.50","95585.50"]),
        },
    },
    2027: {
        "social_security_wage_base": 192300,
        "standard": {
            "married_joint": ([0,20300,45900,124350,238550,436950,549400,813950], ["0","0","2560","11974","37098","84714","120698","213290.50"]),
            "single_or_married_separate": ([0,8000,20800,60025,117125,216325,272550,669375], ["0","0","1280","5987","18549","42357","60349","199237.75"]),
            "head_of_household": ([0,16325,34575,85975,125425,224625,280875,677675], ["0","0","1825","7993","16672","40480","58480","197360"]),
        },
        "step2_checked": {
            "married_joint": ([0,16600,29400,68625,125725,224925,281150,413425], ["0","0","1280","5987","18549","42357","60349","106645.25"]),
            "single_or_married_separate": ([0,8300,14700,34313,62863,112463,140575,338988], ["0","0","640","2993.50","9274.50","21178.50","30174.50","99618.88"]),
            "head_of_household": ([0,12463,21588,47288,67013,116613,144738,343138], ["0","0","912.50","3996.50","8336","20240","29240","98680"]),
        },
    },
}
PA_INCOME_SOURCE = "https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/employer-withholding"
PA_UC_SOURCE = "https://www.pa.gov/agencies/dli/resources/for-employers-and-educators/how-to-file/uc-tax/yearly-tax-highlights"
PA_EIT_SOURCE = "https://dced.pa.gov/local-government/local-income-tax-information/psd-codes-and-eit-rates/"
PA_LOCAL_REGISTER = "https://appssyst.dced.pa.gov/Munstats-public/"
PA_OFFICIAL_2027 = "https://apps.dced.pa.gov/munstats-public/ReportInformation2.aspx?report=EitWithCollector_Dyn_Excel&type=O"
PA_OFFICIAL_SNAPSHOT_DATE = "2026-12-15"
DATASET_SOURCE = "https://github.com/taxlocus/taxlocus-data"
EIT = defaultdict(list)
with (ROOT / "data" / "pa_eit_2026.csv").open(encoding="utf-8", newline="") as f:
    for row in DictReader(f):
        EIT[(int(row["year"]),row["geoid"])].append(row)
LOCAL_2027 = defaultdict(list)
with (ROOT / "data" / "pa_local_2027.csv").open(encoding="utf-8", newline="") as f:
    for row in DictReader(f):
        if row["year"] != "2027":
            raise ValueError("Unexpected reporting year in PA 2027 snapshot")
        LOCAL_2027[row["psd"]].append(row)
LOCAL_EIT_YEARS = [2026, 2027]
LOCAL_LST_YEARS = [2027]


def error(code, message, status, **details):
    return jsonify(error={"code": code, "message": message, **details}), status


def parse_year():
    value = request.args.get("year", "")
    return int(value) if re.fullmatch(r"[0-9]{4}", value) else None


def schedule_rows(data):
    lower, base = data
    return [
        {"lower_dollars_inclusive": x,
         "upper_dollars_exclusive": lower[i+1] if i+1 < len(lower) else None,
         "base_tax_dollars": base[i],
         "marginal_rate": RATES[i]}
        for i,x in enumerate(lower)
    ]


@app.get("/health")
def health():
    return jsonify(status="ok", api_version="1", supported_years=sorted(FEDERAL), pa_local_reference_years=LOCAL_EIT_YEARS, pa_lst_reference_years=LOCAL_LST_YEARS)


@app.get("/v1/rates")
def rates():
    year = parse_year()
    if year is None:
        return error("INVALID_YEAR", "Supply a four-digit year.", 400)
    if year not in FEDERAL:
        return error("UNSUPPORTED_YEAR", "No verified federal or state rate table for that year.", 422, supported_years=sorted(FEDERAL))
    region = request.args.get("region", "PA").upper()
    if region not in {"US","PA"}:
        return error("UNSUPPORTED_REGION", "Supported regions: US and PA.", 422)
    federal = FEDERAL[year]
    pub15 = f"https://www.irs.gov/pub/irs-prior/p15--{year}.pdf"
    pub15t = f"https://www.irs.gov/pub/irs-prior/p15t--{year}.pdf"
    payload = {
        "tax_year": year, "region": region, "rate_format": "decimal_string_fraction",
        "currency": "USD", "reference_only": True,
        "federal": {
            "income_withholding": {
                "method": "IRS Publication 15-T Section 1, adjusted annual wage schedules",
                "worksheet_required": "1A; apply W-4 adjustments and pay-period conversion separately",
                "source": pub15t,
                "schedules": {key: {status:schedule_rows(rows) for status, rows in federal[key].items()}
                              for key in ("standard", "step2_checked")},
            },
            "social_security": {"employee_rate":"0.062", "employer_rate":"0.062", "annual_wage_base_dollars":federal["social_security_wage_base"], "source":pub15},
            "medicare":{"employee_rate":"0.0145","employer_rate":"0.0145","annual_wage_base_dollars":None,"source":pub15},
            "additional_medicare":{"employee_rate":"0.009","employer_rate":"0","employer_withholding_threshold_dollars":200000,"source":pub15},
            "futa":{"employer_gross_rate":"0.06","maximum_regular_state_credit":"0.054","annual_wage_base_dollars":7000,"note":"Determine actual credit eligibility and any credit reduction separately.","source":pub15},
        },
        "limitations": ["Rates and withholding tables only; not paycheck calculations, filings, or payments.",
                        "Validate taxable wage definitions, special cases, and effective dates before live payroll."],
    }
    if region == "PA":
        payload["pennsylvania"] = {
            "income_tax":{"employee_rate":"0.0307","source":PA_INCOME_SOURCE,"note":"Apply taxable compensation, residency and reciprocity rules."},
            "employee_unemployment":{"employee_rate":"0.0007","annual_wage_base_dollars":None,"source":PA_UC_SOURCE},
            "employer_unemployment":{"employer_rate":None,"annual_wage_base_dollars":10000,"source":PA_UC_SOURCE,"note":"Employer-specific rate required from annual contribution notice."},
            "local_earned_income_tax":{
                "endpoint":f"/v1/pa/eit?year={year}&psd=530301",
                "reference_years":LOCAL_EIT_YEARS,
                "source":PA_OFFICIAL_2027 if year == 2027 else PA_EIT_SOURCE,
            },
            "local_services_tax":{
                "rate":None, "status":"available_by_psd" if year == 2027 else "not_included",
                "endpoint":"/v1/pa/lst?year=2027&psd=250201" if year == 2027 else None,
                "reference_years":LOCAL_LST_YEARS,
                "source":PA_OFFICIAL_2027 if year == 2027 else PA_LOCAL_REGISTER,
                "note":"Look up annual work-location dollar amount, low-income exemptions and rules; not a percentage rate.",
            },
        }
    return jsonify(payload)


@app.get("/v1/pa/eit")
def local_eit():
    year = parse_year()
    psd = request.args.get("psd", "")
    if year is None or not re.fullmatch(r"[0-9]{6}", psd):
        return error("INVALID_INPUT","Provide a four-digit year and six-digit PSD code.",400)
    if year not in LOCAL_EIT_YEARS:
        return error("LOCAL_YEAR_UNAVAILABLE","No EIT snapshot for that year. Do not reuse prior-year rates.",422,available_years=LOCAL_EIT_YEARS,official_register=PA_LOCAL_REGISTER)
    if year == 2027:
        return official_local(psd, "eit")
    matches = EIT.get((year,psd))
    if not matches:
        return error("PSD_NOT_IN_SNAPSHOT","Local rate unavailable; verify directly in the official register.",404,official_register=PA_LOCAL_REGISTER)
    variants = []
    for row in matches:
        variants.append({ "jurisdiction": row["jurisdiction_name"], "resident_rate":row["resident_rate"] or None,
                          "nonresident_rate":row["non_resident_rate"] or None, "source_date":row["as_of"], "source":row["citation_url"] })
    return jsonify(tax_year=year, psd=psd, reference_only=True, confirmation_required=True,
                   rate_format="decimal_string_fraction", matches=variants, dataset=DATASET_SOURCE,
                   dataset_license="CC-BY-4.0", official_register=PA_LOCAL_REGISTER,
                   limitations=["Confirm rates and jurisdiction using the official register before live payroll.",
                                "Both home and work PSD codes may be needed; this endpoint does not select the applicable withholding.",
                                "Local Services Tax is not covered. Missing and zero are different."])


def official_local(psd, category):
    rows = LOCAL_2027.get(psd)
    if not rows:
        return error("PSD_NOT_IN_SNAPSHOT", "Local rate unavailable; verify directly in the official register.", 404, official_register=PA_OFFICIAL_2027)
    matches = []
    for row in rows:
        result = {
            "jurisdiction": f"{row['municipality']} ({row['school_district']}, {row['county']} County)",
            "source": PA_OFFICIAL_2027,
            "source_date": PA_OFFICIAL_SNAPSHOT_DATE,
            "county": row["county"],
            "municipality": row["municipality"],
            "municipality_id": row["municipality_id"],
            "school_district": row["school_district"],
            "school_district_id": row["school_district_id"],
            "tax_collection_district": row["tax_collection_district"],
        }
        if category == "eit":
            fields = ("resident_rate", "nonresident_rate", "municipal_resident_rate", "school_eit_rate",
                      "school_pit_rate", "nonresident_effective_date", "municipal_resident_effective_date",
                      "school_eit_effective_date", "municipal_eit_exemption_dollars",
                      "school_eit_exemption_dollars", "eit_collector")
        else:
            fields = ("municipal_lst_dollars", "school_lst_dollars", "total_lst_dollars",
                      "municipal_lst_effective_date", "school_lst_effective_date",
                      "municipal_lst_exemption_dollars", "school_lst_exemption_dollars",
                      "municipal_lst_collector", "school_lst_collector")
        result.update({field: row[field] or None for field in fields})
        matches.append(result)
    limitations = [
        "Official December 15, 2026 register for tax year 2027; confirm changes and jurisdiction before live payroll.",
        "A blank effective date is null, not a newly inferred effective date. Zero is a reported zero, not missing.",
        "Some PSDs match multiple rows. Resolve by actual municipality, school district and county.",
        "Philadelphia has separate wage-tax rules; do not apply Act 32 mechanically.",
    ]
    if category == "eit":
        limitations.append("Resident_rate is the reported total resident income tax; nonresident_rate is municipal nonresident EIT. Both home and work PSDs may be needed; this service does not select applicable withholding.")
    else:
        limitations.append("LST amounts and exemption thresholds are annual dollars, not fractions or per-paycheck withholding. Apply work-location, income, exemption and multiple-employer rules separately.")
    return jsonify(tax_year=2027, psd=psd, reference_only=True, confirmation_required=True,
                   rate_format="decimal_string_fraction" if category == "eit" else "annual_usd_decimal_string",
                   matches=matches, dataset=PA_OFFICIAL_2027, official_register=PA_OFFICIAL_2027,
                   snapshot_published=PA_OFFICIAL_SNAPSHOT_DATE,
                   register_effective_from="2027-01-01", limitations=limitations)


@app.get("/v1/pa/lst")
def local_lst():
    year = parse_year()
    psd = request.args.get("psd", "")
    if year is None or not re.fullmatch(r"[0-9]{6}", psd):
        return error("INVALID_INPUT", "Provide a four-digit year and six-digit PSD code.", 400)
    if year not in LOCAL_LST_YEARS:
        return error("LOCAL_YEAR_UNAVAILABLE", "No LST snapshot for that year. Do not reuse a different year's rates.", 422,
                     available_years=LOCAL_LST_YEARS, official_register=PA_OFFICIAL_2027)
    return official_local(psd, "lst")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
