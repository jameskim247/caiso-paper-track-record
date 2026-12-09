# CurrentIQ | CAISO Convergence Trading

**Systematic electricity-market trading research for capital and execution partners.**

CurrentIQ develops proprietary research and proposed daily portfolios for CAISO convergence bidding. We are seeking a partner with Scheduling Coordinator access, execution capacity, collateral and an agreed risk mandate.

**[Read the investor brief (PDF)](data/docs/currentiq-caiso-investor-brief.pdf)** · **[Explore the detailed overview](data/docs/caiso-investor-overview.md)**

The results below reflect the latest published ledger; investor documents may cover an earlier reporting period.

## Latest published paper results

January 1, 2024–December 7, 2026 · 1,072 priced days

| Portfolio | Modeled P&L | Maximum modeled drawdown |
| --- | ---: | ---: |
| **Core** | **$10,796,278** | **$203,252** |

### Annual results

| Period | Modeled P&L |
| --- | ---: |
| 2024 | $5,010,037 |
| 2025 | $2,822,749 |
| 2026 through December 7 | $2,963,493 |
| **Total** | **$10,796,278** |

### Annualized daily P&L Sharpe

**5.711** · January 1, 2024–November 30, 2026 · 1,065 published daily observations.

Calculated as mean daily modeled dollar P&L divided by its sample standard deviation, multiplied by √365, with a zero benchmark. This comparison period uses the published ledger's valuation conventions and P&L after modeled transaction fees. [Calculation source](https://github.com/jameskim247/caiso-paper-track-record/blob/dcbe07ea9a769af7eba53036a582bfef4eff4cf0/data/core/daily.csv)

**Basis.** Hypothetical paper results, not executed trades. The ledger combines retrospective research and forward paper observations. P&L deducts modeled CAISO transaction fees only; other settlement charges and credits, market impact, financing and fixed costs are excluded. Tied bids assume no award. Drawdown is calculated across the displayed daily modeled P&L. Annual figures are independently rounded. [Fee assumptions](data/docs/fees.md)

## Data and verification

[Daily](data/core/daily.csv) · [Weekly](data/core/weekly.csv) · [Monthly](data/core/monthly.csv) · [Annual](data/core/summary.csv) · [Risk and stress tests](data/risk/stress.md) · [Record coverage](data/core/publication.json)

Reporting tables omit the current and preceding Pacific operating days. Missing decisions and bounded awards are handled according to the published evidence and reporting conventions.

Run `python3 scripts/verify.py` to check published-file bindings, calendar coverage, calculations and evidence.

## Explore a partnership

Begin with a technical review of how the portfolio fits your execution, settlement, credit and risk limits. An execution and capital assessment can then define a constrained forward evaluation.

**James Kim, PhD · CurrentIQ LLC · [james@currentiq.app](mailto:james@currentiq.app)** · [currentiq.app](https://currentiq.app)
