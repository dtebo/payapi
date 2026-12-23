"""Example to copy into your existing payroll backend."""
import os
import requests


def get_tax_rates(year, region="PA"):
    url = os.getenv("TAX_RATES_BASE_URL", "http://127.0.0.1:5001").rstrip("/")
    response = requests.get(f"{url}/v1/rates", params={"year": year, "region": region}, timeout=5)
    response.raise_for_status()
    return response.json()


def get_pa_eit(year, psd):
    url = os.getenv("TAX_RATES_BASE_URL", "http://127.0.0.1:5001").rstrip("/")
    response = requests.get(f"{url}/v1/pa/eit", params={"year": year, "psd": psd}, timeout=5)
    response.raise_for_status()
    return response.json()


def get_pa_lst(year, psd):
    url = os.getenv("TAX_RATES_BASE_URL", "http://127.0.0.1:5001").rstrip("/")
    response = requests.get(f"{url}/v1/pa/lst", params={"year": year, "psd": psd}, timeout=5)
    response.raise_for_status()
    return response.json()


if __name__ == "__main__":
    rates = get_tax_rates(2027)
    print("2027 federal Social Security wage base:", rates["federal"]["social_security"]["annual_wage_base_dollars"])
    print("Pennsylvania income tax rate:", rates["pennsylvania"]["income_tax"]["employee_rate"])

    eit = get_pa_eit(2027, "250201")
    lst = get_pa_lst(2027, "250201")
    print("Erie city 2027 EIT (resident, fraction):", eit["matches"][0]["resident_rate"])
    print("Erie city 2027 LST (annual dollars):", lst["matches"][0]["total_lst_dollars"])
