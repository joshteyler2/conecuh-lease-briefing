# Conecuh lease briefing

Sanitized, shareable technical review of five proposed federal oil-and-gas parcels associated with Conecuh National Forest, Alabama, for a currently planned March 2027 Bureau of Land Management lease sale.

**Current conclusion:** the regional Smackover petroleum system is real, but the available evidence does not yet establish a drillable, commercially sized prospect on any proposed parcel. Parcel control, local reservoir/trap evidence, surface access, produced-water logistics, and an operator-backed cost estimate remain open gates.

## Start here

- [December 1 meeting and December 9 comment brief](docs/december_2026_meeting_and_comment_brief.md) — current reporting, the November DNA discrepancies, appeal status, and a practical meeting-to-comment workflow.
- [Integrated technical brief](docs/technical_brief.md) — Smackover geology, parcel status, land/water context, economics, and next diligence.
- [Forward email for Christian Wagley](docs/forward_email_christian.md) — a concise way to share the work.
- [Key claim register](data/key_claims.csv) — claim state, source ID, and locator.
- [Source register](data/source_register.csv) — authoritative and technical links used in the briefing.
- [Economic summary](outputs/generated/economic_summary.md) — reproducible one-well screening results.

## Economic snapshot

The baseline is a 100% project-level, one-well screen—not an AFE, reserve report, bid valuation, investor waterfall, or forecast.

| Metric | Result |
|---|---:|
| Baseline NPV10 break-even | 1.03 MMbbl |
| Break-even at $45 WTI | 2.20 MMbbl |
| Break-even at $80 WTI | 0.75 MMbbl |
| High-water break-even | 1.40 MMbbl |
| NPV10 at 175 Mbbl | −$14.5 million |
| Risked zero-EMV success volume at 20% commercial probability | 3.87 MMbbl |

See [the assumptions](config/economics.json), [model](scripts/economic_model.py), and [generated tables](outputs/generated/). EIA's short-term 2027 WTI average is held flat as a constant-price sensitivity; it is not a life-of-field price forecast.

## Reproduce the economics

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e . pytest
pytest -q
python scripts/economic_model.py
git diff --exit-code
```

## Why this is a sanitized companion

Alabama Oil and Gas Board (OGB) GIS use constraints prohibit third-party redistribution of its digital datasets and derived products without permission. This repository therefore contains no OGB GIS archives, exported well records, coordinates, or row-level derivatives. Obtain those materials directly from the [OGB GIS portal](https://ogb.alabama.gov/ogb/gisdata) and review the [OGB use constraints](https://www.ogb.state.al.us/img/ogb/gis_constraints.txt).

Federal and technical documents are linked rather than bundled. This keeps the repository small, directs readers to the responsible publisher, and avoids granting rights in third-party material. See [NOTICE.md](NOTICE.md).

## Important status note

The BLM project remains in progress, and comments on its November draft DNA are due December 9, 2026. The DNA's opening total of 2,262.566 acres does not reconcile to its 1,246.78-acre attachment table. The final sale notice, final parcel exhibits, title records, and parcel-specific stipulations control. Candidate interpretations are preliminary and must not be used as surveys, title descriptions, reserve estimates, environmental findings, or investment advice.

