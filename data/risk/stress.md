# Historical heat-wave replay

Retrospective development diagnostic; not executed trades, independent strategy validation or a tail-loss limit.

| Event / book | P&L after transaction fees | Event drawdown | Cleared leg-MWh | Price coverage |
| --- | ---: | ---: | ---: | ---: |
| September 2022 / parent fallback, 10 MW | -$49,435 | $582,322 | 31,670.0 | 100.0% |

## What drove the result

September 1 lost -$286,918 and September 6 lost -$329,706. The cumulative drawdown reached $582,322 on September 6. Gains of $378,880 and $197,957 on September 7–8 reduced the event loss. One September 8 bid tied the clearing price; the figures assume no quantity cleared at equality.

Price coverage is the share of reconstructed submitted node-hours with complete day-ahead prices and four distinct finite real-time intervals. It does not establish actual awards or historical tradability. The replay uses a parent fallback because frozen network and weather inputs were unavailable; historical input publication times and decision timestamps are not proven. Price impact and capacity are unverified.

P&L includes modeled CAISO transaction fees only. Uplift, forecasted movement, other settlement adjustments and execution costs are unavailable or excluded, so it is not complete net P&L. [Fee assumptions](../docs/fees.md).

[Event totals](stress.csv) · [Daily detail](stress_daily.csv). The source bindings and preserved aggregate audit evidence do not disclose orders or node identities.
