# CurrentIQ | CAISO Convergence Trading

Jan 1, 2024 to Dec 16, 2026 · 1,081 daily observations  
Simulated P&L in USD after modeled costs.

[Investor brief (PDF)](data/docs/currentiq-caiso-investor-brief.pdf) · [Investor overview](data/docs/caiso-investor-overview.md)

| Cumulative P&L | Annualized Sharpe | Maximum drawdown | Worst day |
|---:|---:|---:|---:|
| **$10,786,978** | **5.681** | **-$203,252** | **-$174,508** |

![Cumulative P&L and drawdown](data/docs/assets/performance.svg)

## Annual results

| Year | P&L | Maximum drawdown | Worst day | Required capital | ROC |
|---|---:|---:|---:|---:|---:|
| 2023 | Unavailable | N/A | N/A | N/A | N/A |
| 2024 | $5,010,037 | -$203,252 | -$96,956 | Pending | Pending |
| 2025 | $2,822,749 | -$191,748 | -$91,404 | Pending | Pending |
| 2026 | $2,954,192 | -$189,802 | -$174,508 | Pending | Pending |

## Coverage

Blank amounts are pending and excluded from totals. A zero is a reported result. Each period shows reported days and calendar days within the dates shown. Partial periods include only reported days.

Required capital covers operating needs plus twice maximum drawdown. ROC includes 4% annual interest on available cash. Trading P&L excludes interest.

Simulated fills exclude own-price impact. Executable depth remains unverified. CAISO ran July 29, 2026 without virtual bids. Modeled awards and fees are zero.

## Risk

Market prices, liquidity and execution costs can change results. Losses can exceed the drawdown shown.

No verified 2023 results. Coverage begins in January 2024. Estimates may be revised. Sharpe uses daily P&L and sample volatility, annualized by √365. Annual drawdowns reset each January.

## Data

[Daily](data/core/daily.csv) · [Weekly](data/core/weekly.csv) · [Monthly](data/core/monthly.csv) · [Annual](data/core/summary.csv)
