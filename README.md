# CurrentIQ | CAISO Convergence Trading

**Systematic day-ahead / real-time trading research for a capital and execution partnership.**

CurrentIQ develops proprietary research and proposed daily portfolios for CAISO convergence bidding. We are seeking a partner with Scheduling Coordinator access, execution capacity, collateral and an agreed risk mandate.

**[Read the investor brief (PDF)](data/docs/currentiq-caiso-investor-brief.pdf)** · **[Explore the detailed overview](data/docs/caiso-investor-overview.md)**

## Historical paper results

January 1, 2024–October 21, 2026 · 1,025 calendar days · 10 MW per leg · [November 18 evidence snapshot](data/docs/assets/snapshot-2026-11-18/data/core/daily.csv)

| Period | Modeled P&L after transaction fees |
| --- | ---: |
| 2024 | $4,984,048 |
| 2025 | $2,810,160 |
| 2026 through October 21 | $2,273,628 |
| **Total** | **$10,067,836** |

Maximum modeled drawdown was **$203,252**. An additional $1.00 per cleared leg-MWh reduces the same sample’s P&L to **$6,827,866**.

**Basis.** Retrospective development research with modeled price-taking awards and no executed trades. Tied bids assume no award. The headline deducts modeled CAISO transaction fees. Other settlement adjustments, market impact, financing and fixed business costs are excluded. The live tables can reflect later verified historical revisions. [Fee assumptions](data/docs/fees.md)

## Explore a partnership

Begin with a technical review of how the portfolio fits your execution, settlement, credit and risk limits. An execution and capital assessment can then define a constrained forward evaluation.

**James Kim, PhD · CurrentIQ LLC · [james@currentiq.app](mailto:james@currentiq.app)**

## Data and verification

[Daily](data/core/daily.csv) · [Weekly](data/core/weekly.csv) · [Monthly](data/core/monthly.csv) · [Annual](data/core/summary.csv) · [Stress test](data/risk/stress.md)

Reporting tables omit the current and preceding Pacific operating days. Older missed decisions stay visible as `missing_decision` unless a verified historical reconstruction is available. The November 16, 2026 bid day for November 17 missed the cutoff and no pre-cutoff proof exists for that day.

Run `python3 scripts/verify.py` to check the file manifest, calculations and proofs.
