# Northstar Quality Basket

[![make.fun · predicted-stocks-race-01](https://make.fun/badge/predicted-stocks-race-01.svg)](https://make.fun/bounty/predicted-stocks-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)
[![rank](https://make.fun/badge/predicted-stocks-race-01/Gyokuen01/predicted-stocks-race-01/rank.svg)](https://make.fun/bounty/predicted-stocks-race-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)
[![reward](https://make.fun/badge/predicted-stocks-race-01/Gyokuen01/predicted-stocks-race-01/reward.svg)](https://make.fun/bounty/predicted-stocks-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)

Live US equities paper-trading bot for the make.fun
`predicted-stocks-race-01` race on predicted.gg.

## Strategy

The race ranks by annualized MPPM at gamma = 10 over two NYSE
sessions, which punishes variance roughly five times harder than
ordinary log-return scoring. An internal benchmark (deterministic
quadrature over the session return; 8%/yr drift, 4%/yr risk-free)
compared exposure variants with one split already in cash:

| Variant | E[MPPM] | P(MPPM > 0) |
| --- | ---: | ---: |
| Cash, 0% | -0.0400 | 0.000 |
| Diversified basket (13% vol), 30% | -0.0301 | 0.464 |
| Diversified basket, 50% | -0.0258 | 0.488 |
| Diversified basket, 80% | -0.0229 | 0.496 |
| Diversified basket, 100% | -0.0232 | 0.496 |
| Single stock (30% vol), 100% | -0.1234 | 0.496 |

So the bot holds a broad, low-volatility basket at about 78% of
equity — SPY, QQQ, MSFT, AAPL, AMZN, GOOGL, JPM, NVDA, META, XOM,
UNH, HD, PG, WMT, COST — bought in two tranches after the NYSE open
(60% at +2 minutes, 40% at +37 minutes) to average the entry, with
the remaining cash capping drawdown. A hard guard liquidates the
basket if equity falls 1.5% below its starting value. Every order
carries `client_order_id = mf1.<commit8>.<n>` with a deterministic
counter, so restarts replay safely and the venue deduplicates.

## Files

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` byte for byte.
- `bot.py` — the live bot (Python 3.13, standard library only).
  Needs `CT_API_KEY` and `RACE_COMMIT8` in the environment; keys are
  never committed.
- `PREDICTED.json` — bind-by-receipt file linking this entry to the
  fresh predicted.gg agent `northstar-quality-basket-apq2`.

## License

MIT.
