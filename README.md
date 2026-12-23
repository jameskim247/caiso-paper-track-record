# CurrentIQ | CAISO Convergence Trading

Jan 1, 2024 to Dec 22, 2026 · 1,087 daily observations

Simulated P&L in USD.

[Investor brief (PDF)](data/docs/currentiq-caiso-investor-brief.pdf) · [Investor overview](data/docs/caiso-investor-overview.md)

| Cumulative P&L | Annualized Sharpe | Maximum drawdown | Worst day |
|---:|---:|---:|---:|
| **$10,809,273** | **5.675** | **-$203,252** | **-$174,508** |

![Cumulative P&L and drawdown](data/docs/assets/performance.svg)

## Annual results

| Year | P&L | Sharpe | Max drawdown | Worst day | Required capital | ROC |
|---|---:|---:|---:|---:|---:|---:|
| 2023 | Unavailable | N/A | N/A | N/A | N/A | N/A |
| 2024 | $5,010,036.70 | 6.967 | -$203,252 | -$96,956 | $829,913.84 | 618.71% |
| 2025 | $2,822,748.89 | 5.087 | -$191,748 | -$91,404 | $696,198.33 | 415.65% |
| 2026 YTD | $2,976,487.39 | 4.832 | -$189,802 | -$174,508 | $575,361.35 | 527.12% |

Capital includes operating cash and a risk reserve. ROC includes 4% annual interest on available cash.

Sharpe uses daily P&L and sample volatility, annualized by √365. Annual drawdowns reset each January.

## Data

[Daily](data/core/daily.csv) · [Weekly](data/core/weekly.csv) · [Monthly](data/core/monthly.csv) · [Annual](data/core/summary.csv) · [Capital and ROC](data/core/capital.csv) · [Performance](data/core/performance.csv)

Retrospective simulations for missed submissions on 2026-12-17, 2026-12-19, 2026-12-22. Included in modeled results.
