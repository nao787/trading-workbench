# Backtest levels: tick, minute, hour, day

| Level | Use for | Limit |
|---|---|---|
| Day / hour | quick hypothesis checks over many years (seasonality, gap, trend, time of day) | intrabar order unknown, rough stops only |
| Minute (1/5/15) | main working level: setups, filters, grids, walk-forward | SL and TP in the same bar are guessed (assume SL first) |
| Tick | decides SL/TP order, scalping, Renko/Range bars, order flow, slippage | data volume, quality, run time |
| Order book (L2) | limit-fill probability, queue position | rarely available; limit fills in simple tests are optimistic |

Rule of thumb: cheap broad test on minutes, only survivors on ticks. A strategy whose result depends on intrabar order and fails on ticks has little reason to work live.

## Pipeline (every gate must pass)
1. Hypothesis first: who is on the other side and why do they lose? No reason = data mining.
2. Check data: gaps, timezone/DST, rolls (back-adjusted vs raw), session, duplicates, bad ticks.
3. Coarse day/hour test for direction and size, no grid.
4. Minute grid with `mtf_backtest.py`: several timeframes, small grid (count it), costs in, chronological 70/30 split.
5. Stability: neighbouring parameters, other timeframe, other market, other year - same direction.
6. Walk-forward (`walk_forward.py`). Only concatenated test windows count.
7. Tick verification (`tick_verify.py`). A big gap between bar and tick net means the bar result was guessed.
8. Cost stress: double fees and slippage; still positive?
9. Honesty check (`audit.py`, correct `--tested`).
10. Prop/risk simulation (`prop_sim.py`), then playback/demo/forward test.

## Cost model (futures, typical ranges; override with your own)
- Fees per side about 0.5 to 2.5 money units per contract (micros cheaper). Slippage 0.25 to 1 tick per side on market orders, more for stops in fast markets.
- Verify tick size/value in the exchange contract specs before use.
- Limit entries: assume a fill only if price trades THROUGH the level, not on touch.

## Typical errors when reading a result
- Lookahead (signal uses the high/low/close of the bar in which it also enters).
- Best-of-grid without stating the grid size.
- Overlapping trades counted as independent (inflates t-values).
- Timezone/DST shift on session times.
- Contract-roll gaps booked as profit or loss.
- Special bars (Renko/Range): price between bars is hidden, only ticks resolve SL/TP order.
- Profit hangs on a few days (news): outlier check in `audit.py`.
- Tests that hold positions overnight when the trader is intraday only.

## Data sources (examples, check current terms/prices)
Broker/platform history exports, exchange-licensed vendors (e.g. Databento, Rithmic/CQG history), free CFD data (e.g. Dukascopy: no real futures volume). Store tick data on a large disk, partition by date.
