# CurrentIQ · CAISO Convergence Bidding

Convergence bids trade the difference between day-ahead and real-time prices at California locations.

**Simulated results · January 12, 2023 – November 30, 2026 · 1,419 days**  
After modeled price impact and settlement charges. The strategies were developed and ranked with knowledge of this history.

[One-page brief](investor-brief.pdf) · [Daily records and CSV guide](data/README.md) · [Methodology](methodology.md) · [All markets](https://github.com/jameskim247/currentiq-power-trading)

## Results

| Choice | P&L / year | Sharpe | ROC | Max drawdown | Worst day | Positive months |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **[Short](data/strategies/short/daily.csv)** | $714K | 3.78 | 51.9% | -13.6% | -$62K | 37 / 47 |
| **[Balanced](data/strategies/balanced/daily.csv)** | $647K | 3.96 | 50.0% | -11.3% | -$64K | 39 / 47 |
| [Long + Short](data/portfolios/long-short/daily.csv) | $1.08M | 3.86 | 72.1% | -12.6% | -$63K | 36 / 47 |

P&L, Sharpe and return on capital (ROC) are annualized. Drawdown is measured against modeled funding. The first two rows lead the full-period ranking.

![Cumulative simulated trading P&L and drawdown for Short and Balanced](assets/performance.png)

## Trading P&L by year

| Choice | 2023 | 2024 | 2025 | 2026 to Nov 30 | Total |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Short | $648,066 | $1,103,850 | $639,549 | $384,030 | $2,775,495 |
| Balanced | $720,404 | $853,586 | $525,395 | $414,290 | $2,513,675 |
| Long + Short | $1,073,006 | $1,464,789 | $986,402 | $664,762 | $4,188,959 |

Dollar results cover only the dates shown. Individual years are not annualized. Local constraints and hourly uplift are estimated. The record starts January 12, 2023.

## Daily P&L correlation

| Strategy | Balanced | Short |
| :--- | ---: | ---: |
| Balanced | — | +0.45 |
| Short | +0.45 | — |

The portfolios model all component orders in the same auction. They are alternatives to the individual strategies and overlap with them. Low average correlation can coexist with large losses on the same day.

## Hosting a strategy or portfolio

[Contact James Kim, PhD](mailto:info@currentiq.app) to evaluate a complete strategy or portfolio at your desk’s proposed size. A smaller pilot requires its own execution and funding review.

Historical simulations do not establish achievable fills or future returns. [CurrentIQ](https://currentiq.app/)
