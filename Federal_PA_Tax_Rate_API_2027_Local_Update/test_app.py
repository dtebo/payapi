import unittest
from collections import Counter
from decimal import Decimal
from csv import DictReader
from pathlib import Path
from app import app


class RateServiceTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_rate_years(self):
        for year, cap in ((2026,184500),(2027,192300)):
            response = self.client.get(f"/v1/rates?year={year}&region=PA")
            self.assertEqual(response.status_code,200)
            body=response.get_json()
            self.assertEqual(body["tax_year"],year)
            self.assertEqual(body["federal"]["social_security"]["annual_wage_base_dollars"],cap)
            self.assertEqual(body["pennsylvania"]["income_tax"]["employee_rate"],"0.0307")
            self.assertEqual(body["pennsylvania"]["employee_unemployment"]["employee_rate"],"0.0007")
            self.assertIsNone(body["pennsylvania"]["employer_unemployment"]["employer_rate"])
            tables=body["federal"]["income_withholding"]["schedules"]
            for table in tables.values():
                for rows in table.values():
                    self.assertEqual(len(rows),8)
                    for first,second in zip(rows, rows[1:]):
                        self.assertEqual(first["upper_dollars_exclusive"],second["lower_dollars_inclusive"])
                    self.assertIsNone(rows[-1]["upper_dollars_exclusive"])

    def test_irs_known_rows(self):
        body=self.client.get("/v1/rates?year=2027&region=US").get_json()
        self.assertNotIn("pennsylvania",body)
        a=body["federal"]["income_withholding"]["schedules"]["standard"]["married_joint"][3]
        self.assertEqual(a,{"lower_dollars_inclusive":124350,"upper_dollars_exclusive":238550,"base_tax_dollars":"11974","marginal_rate":"0.22"})
        b=self.client.get("/v1/rates?year=2026").get_json()["federal"]["income_withholding"]["schedules"]["step2_checked"]["single_or_married_separate"][-1]
        self.assertEqual(b["base_tax_dollars"],"96489.63")

    def test_validation(self):
        for path,status in [("/v1/rates",400),("/v1/rates?year=2028",422),("/v1/rates?year=2026&region=NY",422),("/v1/pa/eit?year=2026&psd=1",400),("/v1/pa/eit?year=2026&psd=999999",404),("/v1/pa/eit?year=2028&psd=530301",422),("/v1/pa/lst?year=2026&psd=530301",422),("/v1/pa/lst?year=2027&psd=1",400),("/v1/pa/lst?year=2027&psd=999999",404)]:
            self.assertEqual(self.client.get(path).status_code,status)

    def test_pa_snapshot(self):
        data=self.client.get("/v1/pa/eit?year=2026&psd=530301").get_json()
        self.assertTrue(data["confirmation_required"])
        self.assertEqual(data["matches"][0]["resident_rate"],"0.01")
        self.assertEqual(data["matches"][0]["nonresident_rate"],"0.0")
        duplicate=self.client.get("/v1/pa/eit?year=2026&psd=480202").get_json()
        self.assertEqual(len(duplicate["matches"]),2)

    def test_local_2027_official_rates(self):
        data = self.client.get("/v1/pa/eit?year=2027&psd=250201").get_json()
        self.assertEqual(data["register_effective_from"],"2027-01-01")
        self.assertTrue(data["confirmation_required"])
        row = data["matches"][0]
        self.assertEqual(row["county"],"ERIE")
        self.assertEqual(Decimal(row["resident_rate"]),Decimal("0.0165"))
        self.assertEqual(Decimal(row["nonresident_rate"]),Decimal("0.0165"))
        lst = self.client.get("/v1/pa/lst?year=2027&psd=250201").get_json()
        self.assertEqual(lst["rate_format"],"annual_usd_decimal_string")
        self.assertEqual(lst["matches"][0]["total_lst_dollars"],"52")
        self.assertEqual(lst["matches"][0]["municipal_lst_exemption_dollars"],"12000")

    def test_local_blank_zero_duplicate_and_coverage(self):
        row = self.client.get("/v1/pa/eit?year=2027&psd=530301").get_json()["matches"][0]
        self.assertEqual(Decimal(row["nonresident_rate"]), Decimal("0"))
        self.assertIsNone(row["nonresident_effective_date"])
        row = self.client.get("/v1/pa/lst?year=2027&psd=530301").get_json()["matches"][0]
        self.assertEqual(row["total_lst_dollars"],"0")
        self.assertIsNone(row["municipal_lst_effective_date"])
        for endpoint in ("eit","lst"):
            duplicate = self.client.get(f"/v1/pa/{endpoint}?year=2027&psd=480202").get_json()
            self.assertEqual(len(duplicate["matches"]),2)
            self.assertEqual(len({r["county"] for r in duplicate["matches"]}),2)
        with (Path(__file__).resolve().parent / "data" / "pa_local_2027.csv").open(encoding="utf-8", newline="") as f:
            rows=list(DictReader(f))
        self.assertEqual(len(rows),2624)
        self.assertEqual(len({r["county"] for r in rows}),67)
        for psd, count in Counter(r["psd"] for r in rows).items():
            for endpoint in ("eit","lst"):
                matches=self.client.get(f"/v1/pa/{endpoint}?year=2027&psd={psd}").get_json()["matches"]
                self.assertEqual(len(matches),count)

    def test_local_discovery_by_year(self):
        for year in (2026, 2027):
            data = self.client.get(f"/v1/rates?year={year}&region=PA").get_json()["pennsylvania"]
            self.assertEqual(data["local_earned_income_tax"]["reference_years"],[2026,2027])
            lst=data["local_services_tax"]
            self.assertEqual(lst["status"],"available_by_psd" if year==2027 else "not_included")
            if year==2027:
                self.assertEqual(self.client.get(lst["endpoint"]).status_code,200)
            else:
                self.assertIsNone(lst["endpoint"])

    def test_health(self):
        self.assertEqual(self.client.get("/health").get_json()["status"],"ok")


if __name__=="__main__":
    unittest.main()
