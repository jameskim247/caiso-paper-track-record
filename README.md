# CurrentIQ · CAISO Convergence Bidding

Convergence bids trade the difference between day-ahead and real-time prices at California locations.

**Simulated results · January 12, 2023 – December 25, 2026 · 1,444 days**  
After modeled price impact and settlement charges. The strategies were developed and ranked with knowledge of this history.

[One-page brief](investor-brief.pdf) · [Daily records and CSV guide](data/README.md) · [Methodology](methodology.md) · [All markets](https://github.com/jameskim247/currentiq-power-trading)

## Results

| Choice | P&L / year | Sharpe | ROC | Max drawdown | Worst day | Positive months |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **[Short](data/strategies/short/daily.csv)** | $697K | 3.72 | 50.7% | -13.6% | -$62K | 37 / 48 |
| **[Balanced](data/strategies/balanced/daily.csv)** | $642K | 3.96 | 49.6% | -11.3% | -$64K | 40 / 48 |
| [Long + Short](data/portfolios/long-short/daily.csv) | $1.05M | 3.76 | 70.0% | -12.6% | -$63K | 36 / 48 |

P&L, Sharpe and return on capital (ROC) are annualized. Drawdown is measured against modeled funding. The first two rows led the ranking at the original selection date.

December uses a reconstructed simulation. Some quantities differ from the earlier implementation. [Details](methodology.md#market-inputs-and-coverage).

![Cumulative simulated trading P&L and drawdown for Short and Balanced](assets/performance.png)

## Trading P&L by year

| Choice | 2023 | 2024 | 2025 | 2026 to Dec 25 | Total |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Short | $648,066 | $1,103,850 | $639,549 | $366,502 | $2,757,968 |
| Balanced | $720,404 | $853,586 | $525,395 | $438,841 | $2,538,226 |
| Long + Short | $1,073,006 | $1,464,789 | $986,402 | $610,500 | $4,134,697 |

Dollar results cover only the dates shown. Individual years are not annualized. Local constraints and hourly uplift are estimated. The record starts January 12, 2023. December 1–25 uses a separately reproduced order program. On November 21–30 it matched 96–97% of prior quantities. Original forecast publication times are unverified. Two replays agreed on the new orders and an independent auction calculation agreed to the cent. Long + Short returned below the 15% adverse ROC screen after this extension.

## Daily P&L correlation

| Strategy | Balanced | Short |
| :--- | ---: | ---: |
| Balanced | — | +0.45 |
| Short | +0.45 | — |

The portfolios model all component orders in the same auction. They are alternatives to the individual strategies and overlap with them. Low average correlation can coexist with large losses on the same day.

## Hosting a strategy or portfolio

[Contact James Kim, PhD](mailto:info@currentiq.app) to evaluate a complete strategy or portfolio at your desk’s proposed size. A smaller pilot requires its own execution and funding review.

Historical simulations do not establish achievable fills or future returns. [CurrentIQ](https://currentiq.app/)
