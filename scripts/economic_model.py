#!/usr/bin/env python3
"""Transparent screening DCF; not a substitute for a sale notice or operator AFE."""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass, replace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/economics.json"
OUTDIR = ROOT / "outputs/generated"


@dataclass(frozen=True)
class Case:
    wti_per_bbl: float
    transport_differential_per_bbl: float
    federal_royalty_fraction: float
    alabama_tax_fraction_placeholder: float
    oil_variable_opex_per_bbl: float
    water_oil_ratio: float
    water_cost_per_bbl: float
    fixed_opex_per_year: float
    successful_case_capex: float
    dry_hole_total_cost: float
    plugging_abandonment_cost: float
    discount_rate: float
    first_production_year: int
    production_fractions: tuple[float, ...]

    @classmethod
    def from_dict(cls, values: dict) -> "Case":
        data = dict(values)
        data["production_fractions"] = tuple(data["production_fractions"])
        return cls(**data)


def npv10(eur_bbl: float, case: Case) -> float:
    if abs(sum(case.production_fractions) - 1) > 1e-9:
        raise ValueError("production_fractions must sum to 1")
    net = -case.successful_case_capex
    realized = case.wti_per_bbl - case.transport_differential_per_bbl
    for index, fraction in enumerate(case.production_fractions):
        year = case.first_production_year + index
        oil = eur_bbl * fraction
        gross_revenue = oil * realized
        royalty = gross_revenue * case.federal_royalty_fraction
        tax = gross_revenue * case.alabama_tax_fraction_placeholder
        opex = (
            oil * case.oil_variable_opex_per_bbl
            + oil * case.water_oil_ratio * case.water_cost_per_bbl
            + case.fixed_opex_per_year
        )
        net += (gross_revenue - royalty - tax - opex) / ((1 + case.discount_rate) ** year)
    abandonment_year = case.first_production_year + len(case.production_fractions)
    net -= case.plugging_abandonment_cost / ((1 + case.discount_rate) ** abandonment_year)
    return net


def break_even_eur(case: Case, low: float = 0, high: float = 10_000_000) -> float:
    if npv10(high, case) < 0:
        raise ValueError("break-even exceeds search range")
    for _ in range(80):
        midpoint = (low + high) / 2
        if npv10(midpoint, case) < 0:
            low = midpoint
        else:
            high = midpoint
    return high


def risked_emv(success_eur_bbl: float, commercial_probability: float, case: Case) -> float:
    success_value = npv10(success_eur_bbl, case)
    return commercial_probability * success_value - (1 - commercial_probability) * case.dry_hole_total_cost


def risked_break_even_eur(commercial_probability: float, case: Case, high: float = 100_000_000) -> float:
    if not 0 < commercial_probability <= 1:
        raise ValueError("commercial_probability must be above zero and no more than one")
    low = 0.0
    if risked_emv(high, commercial_probability, case) < 0:
        raise ValueError("risked break-even exceeds search range")
    for _ in range(100):
        midpoint = (low + high) / 2
        if risked_emv(midpoint, commercial_probability, case) < 0:
            low = midpoint
        else:
            high = midpoint
    return high


def lease_cost_proxy(
    parcel_acres: list[float], minimum_bonus_per_acre: float, annual_rent_per_acre: list[float]
) -> dict[str, float]:
    chargeable_acres = sum(math.ceil(acres) for acres in parcel_acres)
    minimum_bonus = chargeable_acres * minimum_bonus_per_acre
    full_term_base_rent = chargeable_acres * sum(annual_rent_per_acre)
    return {
        "chargeable_acres": chargeable_acres,
        "minimum_bonus_usd": minimum_bonus,
        "full_term_base_rent_usd": full_term_base_rent,
        "minimum_bonus_plus_full_term_base_rent_usd": minimum_bonus + full_term_base_rent,
    }


def main() -> None:
    payload = json.loads(CONFIG.read_text(encoding="utf-8"))
    baseline = Case.from_dict(payload["baseline"])
    lease_inputs = payload["current_general_leasing_proxy"]
    lease_proxy = lease_cost_proxy(
        lease_inputs["stated_parcel_acres"],
        lease_inputs["minimum_bonus_per_chargeable_acre"],
        lease_inputs["annual_rent_per_chargeable_acre_by_lease_year"],
    )
    cases = {
        "baseline_wor_1_1": baseline,
        "no_water": replace(baseline, water_oil_ratio=0.0),
        "high_water": replace(baseline, water_oil_ratio=1.9, water_cost_per_bbl=6.0),
    }
    eurs = [100_000, 175_000, 440_000, 800_000, 1_000_000, 1_500_000, 2_000_000, 3_000_000, 5_000_000]
    OUTDIR.mkdir(parents=True, exist_ok=True)

    scenario_rows = []
    for name, case in cases.items():
        for eur in eurs:
            scenario_rows.append({"case": name, "eur_bbl": eur, "npv10_usd": round(npv10(eur, case), 2)})
        scenario_rows.append(
            {"case": name, "eur_bbl": round(break_even_eur(case), 2), "npv10_usd": 0, "row_type": "break_even"}
        )
    fields = ["case", "eur_bbl", "npv10_usd", "row_type"]
    with (OUTDIR / "economic_scenarios.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(scenario_rows)

    sensitivity_rows = []
    for wti in range(45, 101, 5):
        for eur in eurs:
            case = replace(baseline, wti_per_bbl=float(wti))
            sensitivity_rows.append({"wti_per_bbl": wti, "eur_bbl": eur, "npv10_usd": round(npv10(eur, case), 2)})
    with (OUTDIR / "economic_sensitivity.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(sensitivity_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(sensitivity_rows)

    break_even_price_rows = []
    for wti in [45.0, 50.0, 55.0, 60.0, baseline.wti_per_bbl, 70.0, 75.0, 80.0, 85.0, 90.0, 95.0, 100.0]:
        case = replace(baseline, wti_per_bbl=wti)
        break_even_price_rows.append(
            {
                "wti_per_bbl": wti,
                "break_even_eur_bbl": round(break_even_eur(case), 2),
            }
        )
    with (OUTDIR / "economic_break_even_by_wti.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(break_even_price_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(break_even_price_rows)

    timing_rows = []
    for first_production_year in (2, 4, 6):
        case = replace(baseline, first_production_year=first_production_year)
        timing_rows.append(
            {
                "first_production_year": first_production_year,
                "break_even_eur_bbl": round(break_even_eur(case), 2),
            }
        )
    with (OUTDIR / "economic_timing_sensitivity.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(timing_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(timing_rows)

    risk_rows = []
    for probability in (0.01, 0.05, 0.10, 0.20, 0.30):
        for eur in (1_000_000, 2_000_000, 3_000_000, 5_000_000):
            risk_rows.append(
                {
                    "commercial_probability": probability,
                    "success_eur_bbl": eur,
                    "risked_emv_usd": round(risked_emv(eur, probability, baseline), 2),
                    "row_type": "scenario",
                }
            )
    for probability in (0.05, 0.10, 0.20, 0.30):
        risk_rows.append(
            {
                "commercial_probability": probability,
                "success_eur_bbl": round(risked_break_even_eur(probability, baseline), 2),
                "risked_emv_usd": 0,
                "row_type": "risked_break_even",
            }
        )
    with (OUTDIR / "economic_risk_cases.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(risk_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(risk_rows)

    with (OUTDIR / "lease_carry_proxy.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(lease_proxy), lineterminator="\n")
        writer.writeheader()
        writer.writerow(lease_proxy)

    baseline_break_even = break_even_eur(baseline)
    summary = f"""# Screening economics summary

Status: assumption-driven screening model, not an operator AFE or investment recommendation.

- Baseline WTI assumption: ${baseline.wti_per_bbl:,.2f}/bbl.
- Baseline successful-case capex: ${baseline.successful_case_capex / 1_000_000:,.1f} million.
- First production: year {baseline.first_production_year}.
- Baseline NPV10 break-even: {baseline_break_even:,.0f} gross barrels.
- No-water NPV10 break-even: {break_even_eur(cases['no_water']):,.0f} gross barrels.
- High-water NPV10 break-even: {break_even_eur(cases['high_water']):,.0f} gross barrels.
- Baseline NPV10 at 175,000 bbl: ${npv10(175_000, baseline) / 1_000_000:,.1f} million.
- Baseline NPV10 at 440,000 bbl: ${npv10(440_000, baseline) / 1_000_000:,.1f} million.
- Baseline NPV10 at 1.5 million bbl: ${npv10(1_500_000, baseline) / 1_000_000:,.1f} million.
- Baseline NPV10 at 2.0 million bbl: ${npv10(2_000_000, baseline) / 1_000_000:,.1f} million.
- WTI $45/bbl baseline-case break-even: {break_even_eur(replace(baseline, wti_per_bbl=45.0)):,.0f} gross barrels.
- WTI $80/bbl baseline-case break-even: {break_even_eur(replace(baseline, wti_per_bbl=80.0)):,.0f} gross barrels.
- Year-two first-production break-even: {break_even_eur(replace(baseline, first_production_year=2)):,.0f} gross barrels.
- Year-six first-production break-even: {break_even_eur(replace(baseline, first_production_year=6)):,.0f} gross barrels.
- Current-general-terms proxy chargeable acreage: {lease_proxy['chargeable_acres']:,.0f} acres.
- Minimum bonus proxy: ${lease_proxy['minimum_bonus_usd']:,.0f}.
- Full ten-year base rent proxy if no production holds the leases: ${lease_proxy['full_term_base_rent_usd']:,.0f}.
- Minimum bonus plus full-term base rent proxy: ${lease_proxy['minimum_bonus_plus_full_term_base_rent_usd']:,.0f}, before filing fees or competitive uplift.
- Risked zero-EMV success EUR at 20% commercial probability: {risked_break_even_eur(0.20, baseline):,.0f} gross barrels.
- Risked zero-EMV success EUR at 30% commercial probability: {risked_break_even_eur(0.30, baseline):,.0f} gross barrels.

The lease-cost calculation uses current BLM general terms only; the final March 2027 sale notice controls, and lease costs are not included in the well NPV. The 8% Alabama tax input is a placeholder, not a legal conclusion. EIA's short-term 2027 average is held flat as a constant-price sensitivity, not a life-of-field forecast. This is a 100% project-level, one-well screen rather than investor economics. It omits gas value, ad valorem and income tax, ORRI/promote, financing, escalation, unit allocation, workovers, disposal infrastructure, and appraisal or multiwell development capital. See `config/economics.json` for all assumptions and warnings.
"""
    (OUTDIR / "economic_summary.md").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
