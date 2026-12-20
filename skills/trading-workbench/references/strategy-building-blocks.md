# Strategy building blocks

## Hypothesis card (3 sentences, before any code)
1. Who is on the other side and why do they lose (forced flows, inertia, hedging, stop runs)?
2. When does it apply (regime, volatility, time of day, event)?
3. What would prove it wrong (a concrete invalidation, not only a price stop)?

## Blocks
**Entry**: breakout (range, opening range, prior-day high/low), pullback in trend, mean reversion (VWAP distance, bands), momentum (noise band, gap direction), structure break (BOS/CHoCH, sweep), zones (FVG, order block, wick zones), order flow (delta, absorption, imbalance, POC shift), candle patterns. Trigger type (bar close, tick touch, stop order) decides backtest accuracy.
**Filters**: time (RTH, open/close phases), volatility (ATR percentile, gap size), trend (slope, prior-day direction), relative volume, calendar (CPI/NFP/FOMC excluded or targeted), session levels (overnight high/low, VWAP, prior-day POC).
**Exits**: fixed ticks, ATR multiples, structure stop, break-even rule, trailing, time exit, opposite signal, flat at session end (mandatory for intraday).
**Sizing**: fixed contracts, fraction of drawdown buffer, reduction after loss days.
**Daily rules (bots)**: max trades/day, daily loss stop, daily target on REALISED P&L (floating P&L can lock the target at an intermediate high), news block, weekday filter, flat time.

## Families
| Family | Core idea | Typical weakness |
|---|---|---|
| Opening-range breakout | first N minutes define a range, breakout follows | many false breaks, cost-sensitive |
| Noise-band momentum | price leaves a band around the open, trend follows | few markets carry it, regime change |
| Gap / overnight levels | gap fill or continuation, overnight VWAP | session-time traps |
| Mean reversion | back to VWAP/mean | trend days wipe the account (tail risk) |
| Structure break / sweep | stop runs at highs/lows | subjective definitions: make rules hard |
| Order flow | delta/absorption at a level | needs tick/bid-ask history |
| Candle patterns | follow-through after size/colour | usually no edge after costs |

## Combine rather than replace
Judge a new idea as a FILTER on an existing strategy and as its own stream (daily-P&L correlation to your other streams below ~0.3 is the goal). Two weak independent streams can lower prop drawdown more than a "better" parameter.

## Testing ideas from courses/videos
Write the author's rules down exactly, test them as stated FIRST (no personal improvements), report that result honestly, then test variants.
