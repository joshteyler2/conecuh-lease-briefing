import sys
import unittest
from dataclasses import replace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from economic_model import Case, break_even_eur, lease_cost_proxy, npv10, risked_break_even_eur, risked_emv  # noqa: E402


class EconomicModelTests(unittest.TestCase):
    def setUp(self):
        import json

        payload = json.loads((ROOT / "config/economics.json").read_text())
        self.case = Case.from_dict(payload["baseline"])

    def test_production_fractions_sum_to_one(self):
        self.assertAlmostEqual(sum(self.case.production_fractions), 1.0)

    def test_value_increases_with_eur(self):
        self.assertGreater(npv10(2_000_000, self.case), npv10(1_000_000, self.case))

    def test_break_even_solves_zero(self):
        eur = break_even_eur(self.case)
        self.assertLess(abs(npv10(eur, self.case)), 0.01)
        self.assertGreater(eur, 800_000)
        self.assertLess(eur, 1_500_000)

    def test_current_general_lease_cost_proxy(self):
        proxy = lease_cost_proxy([960.0, 560.0, 560.0, 82.566, 100.0], 10.0, [3, 3, 5, 5, 5, 5, 5, 5, 15, 15])
        self.assertEqual(proxy["chargeable_acres"], 2263)
        self.assertEqual(proxy["minimum_bonus_usd"], 22_630)
        self.assertEqual(proxy["full_term_base_rent_usd"], 149_358)

    def test_risked_break_even_solves_zero(self):
        eur = risked_break_even_eur(0.20, self.case)
        self.assertLess(abs(risked_emv(eur, 0.20, self.case)), 0.01)
        self.assertGreater(eur, 3_000_000)
        self.assertLess(eur, 5_000_000)

    def test_delay_increases_break_even(self):
        year_two = break_even_eur(replace(self.case, first_production_year=2))
        year_six = break_even_eur(replace(self.case, first_production_year=6))
        self.assertGreater(year_six, year_two)


if __name__ == "__main__":
    unittest.main()
