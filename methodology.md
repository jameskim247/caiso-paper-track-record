# CAISO · Methodology

[Results](README.md) · [Investor brief](investor-brief.pdf) · [CSV definitions](data/README.md)

**Simulation · January 12, 2023 – December 26, 2026**. These results replace the previous reporting format. Changes to strategy selection, sizing, clearing and charges make earlier series unsuitable for splicing into this record.

## Market inputs and coverage

A cleared demand bid buys at the day-ahead price and sells at the real-time price. A cleared supply offer sells day-ahead and buys back in real time. The simulation applies these differences to the awarded quantities before subtracting the modeled charges. Strategies may include hedges in the opposite direction.

- **Balanced** — Uses both day-ahead purchases and sales. Partial awards can leave a directional position.
- **Long** — Focuses on buying day-ahead where real-time prices are expected to be higher.
- **Short** — Focuses on selling day-ahead where real-time prices are expected to be lower.

The model combines public auction bids with an estimated network response. It applies the hourly uplift allocation and per-bid costs. A combined account includes one annual account expense of $18,000, accrued at $18,000 divided by 365 each day. Local constraints and hourly uplift are estimated. The record starts January 12, 2023. December 1–25 uses a separately reproduced order program. On November 21–30 it matched 96–97% of prior quantities. Original forecast publication times are unverified. Two replays agreed on the new orders and an independent auction calculation agreed to the cent. Long + Short returned below the 15% adverse ROC screen after this extension.

Price impact is the modeled change in clearing price caused by the submitted orders. A portfolio is evaluated as one account, including interacting orders and common charges. Its results cannot be reproduced by adding the component returns. Historical market data cannot establish actual incremental fills, participant-specific credit terms or final invoices.

## Capital and return

For the reference size, operating funding is the greater of a $1M planning floor and peak modeled collateral plus the shortfall from the high-water mark of settled cash before final liquidation. The risk reserve is twice the observed maximum trading drawdown. The floor is a study assumption, not a universal exchange minimum. Funding uses full-history information and may understate future needs.

| Choice | Operating | Reserve | Funding | Adverse P&L / year | Adverse Sharpe | Adverse ROC |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | $1,000,000 | $374,513 | $1,374,513 | $278,890 | 1.71 | 18.65% |
| Balanced | $1,000,000 | $293,435 | $1,293,435 | $255,095 | 1.78 | 17.57% |
| Long + Short | $1,118,809 | $374,999 | $1,493,808 | $256,991 | 1.06 | 13.63% |

Annualized trading ROC equals average daily trading P&L times 365 divided by modeled funding. Calendar returns use each period’s actual P&L over that same fixed denominator. Figures exclude interest, financing, business overhead, taxes, management fees and partner compensation. The adverse sensitivity uses a funding denominator at least as large as the reference case.

A hosted pilot requires a separate replay with the desk’s budget, trade increments, fees and credit terms. Any arrangement to share losses requires separate written terms.

## Selection and risk

The strategies were developed with knowledge of 2023–2026. We evaluated three individual strategies and four combinations. This page shows selected results, including at most two portfolios. The selection favors historical winners. The record provides no independent test of future profitability.

At selection, each calendar segment had to be profitable, as did the full record without its five largest daily gains. Maximum drawdown and worst daily loss could not exceed 20% and 10% of modeled funding. We also checked submission counts and required an adverse Sharpe of at least 1.0 and adverse trading ROC of at least 15%. The adverse scenario models reduced market depth and weaker trading results. It is a sensitivity test, not a loss bound.

The original choices were ordered by the geometric mean of ordinary and adverse Sharpe and trading ROC. Sharpe equals mean daily trading P&L divided by its sample standard deviation times the square root of 365. It includes zero days and does not adjust for serial correlation. Maximum drawdown is the largest decline in cumulative P&L from the preceding high, including a zero opening balance. Correlations use daily P&L on matching dates.

## Recent results

Estimated uplift and market response apply to 2026-12-26.

Orders for 2026-12-26 were reconstructed after the cutoff. These dates do not establish on-time decisions.

