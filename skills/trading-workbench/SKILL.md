---
name: trading-workbench
description: End-to-end workbench for intraday trading strategies on any platform (NinjaTrader 8, Sierra Chart, ATAS, MetaTrader 5, TradingView/Pine, TradeStation, Quantower/Tradovate, Python). Covers idea to hypothesis to code to multi-timeframe backtest (tick/minute/hour bars) to tick verification, walk-forward, honesty check against chance, rule-accurate prop-firm simulation, position sizing and a live checklist, plus a maintained database of prop-firm rules (futures, forex/CFD, stocks, options, crypto). Use for any strategy idea, backtest review, "is this real or luck?", prop-firm challenge questions, or porting a strategy between platforms.
---

# Trading Workbench

One skill for the whole chain:
**idea -> hypothesis -> code -> backtest (several timeframes) -> tick check -> honesty check -> walk-forward -> prop-firm simulation -> sizing -> live checklist.**

Educational tooling, not financial advice. Trading futures/CFDs/options can lose more than you put in. Nothing here predicts profit; the scripts exist to find out when a result is probably luck.

Answer in the user's language, short, result first. Always report honest numbers: period, number of trades, net after costs, max drawdown, and say when something may be chance. Keep testing ideas rather than just discouraging them.

## Routing
| The user wants | Do this |
|---|---|
| A new idea tested | `references/strategy-building-blocks.md` -> write the 3-sentence hypothesis first, then code, then pipeline below |
| Code for platform X | `references/platforms.md` (platform section: fill model, repainting, session traps) |
| Backtest results judged | `scripts/audit.py` + the mandatory questions below |
| Backtest across timeframes | `scripts/mtf_backtest.py`, then `scripts/tick_verify.py` |
| "Does it survive out of sample?" | `scripts/walk_forward.py` |
| Prop-firm challenge / payout questions | `propfirms/` data + `scripts/prop_sim.py` + `references/prop-firm-concepts.md` |
| How many contracts? | `scripts/position_size.py` + `references/risk-and-sizing.md` |
| Port strategy A -> B | `references/platforms.md` -> "Porting" (equality test) |
| Going live | `references/live-checklist.md` |
| Keeping a trade journal / post-mortem | `references/journal-and-review.md` |

## Scripts (Python 3.9+, standard library only)
Located in `scripts/` next to this file.
- `mtf_backtest.py` - grid backtest across 1 to 240-minute bars from minute or tick CSV (intraday engine; no daily bars). Strategy templates: breakout, macross, rsirev, orb. Cost model, SL-before-TP rule, chronological in-sample/out-of-sample split, counts every variant tried.
- `tick_verify.py` - replays the trades on real ticks: which was touched first, stop or target? Shows how much the bar test guessed.
- `walk_forward.py` - rolling train/test windows, only the concatenated test trades count.
- `audit.py` - chance check: t-value against a multiple-testing bar, bootstrap range, halves test, outlier dependence.
- `prop_sim.py` - day-resampling simulation with the firm's rules: static / trailing-EOD / trailing-intraday drawdown, daily loss, consistency rule, minimum days.
- `position_size.py` - contracts from the drawdown buffer.
- `import_trades.py` - converts NinjaTrader / MT5 / TradingView / generic exports into the unified trade file (best effort, check the first rows).
- `data_check.py` - run BEFORE any backtest: gaps, duplicates, bad OHLC, spikes, DST/timezone shifts, suspicious roll jumps.
- `robustness.py` - `perm` (random-entry null test), `plateau` (is the best setting an isolated spike?), `buckets` (best hour/weekday with multiple-comparison correction).
- `drift_check.py` - live/sim trades versus the backtest: frequency, mean, win rate, drawdown, losing streak.
- `portfolio.py` - several strategies: daily correlation and combined drawdown.
- `cost_sensitivity.py` - at which fee/slippage does the edge vanish (break-even slippage per fee).
- `deflated_sharpe.py` - Sharpe corrected for the number of variants tried (PSR/DSR).
- `regime.py` - results split by volatility and trend regime, decided only from prior days.
- `econ_filter.py` - trades near scheduled events versus away (you supply the event dates).
- `report.py` - one self-contained HTML report (numbers, equity curve, months, warnings).
- `journal_review.py` - what rule-breaking costs, from your own journal.
- References: `contracts.csv` (point/tick values, checked against CME spec pages 2026-12-20; re-check before relying on it), `strategy-templates.md`, `trading-plan-template.md`.
- `lint_propfirms.py` / `build_prop_table.py` - validate the firm data / regenerate its overview.
- `check_updates.py` - watches the official rule pages in `propfirms/` for changes.

```
python scripts/data_check.py data.csv
python scripts/mtf_backtest.py data.csv --strat orb --open 09:30 --tf 1,5,15 --grid "m=15,30;sl=40,80;tp=80,160" --split 0.7 --out trades.csv   # add --bar-time end if the file labels bars with their END time
python scripts/tick_verify.py trades.csv ticks.csv
python scripts/audit.py trades.csv --tested 24
python scripts/robustness.py perm trades.csv data.csv
python scripts/import_trades.py platform_export.csv --out trades.csv   # for trades that did not come from mtf_backtest
python scripts/prop_sim.py trades.csv --target 3000 --dd 2000 --dd-type trailing-intraday --consistency 0.5
python scripts/walk_forward.py data.csv --strat breakout --tf 5 --grid "n=10,20,40;sl=20,40;tp=40,80" --train-days 120 --test-days 30
```
Custom logic the templates do not cover: add a branch in `signals()` of `mtf_backtest.py` (signal at bar close: +1/-1/0) rather than writing a new framework. For huge grids or order-book logic use a dedicated engine (vectorbt, a tick engine) and still feed the resulting trade list to `audit.py` / `prop_sim.py`.

## Mandatory questions before any verdict
1. How many variants, parameters, markets and timeframes were tried in total? (`--tested`; `mtf_backtest.py` counts its own grid.)
2. Period, number of trades, net after fees and slippage, max drawdown.
3. Data: ticks, minutes, or special bars (Renko/Range)? Which fill assumption?
4. Was there out-of-sample data not used when choosing parameters?
5. Which prop-firm plan, and its exact drawdown type, daily loss, consistency rule? (Read `propfirms/<firm>.json`, then confirm on the official page, because rules change.)

## Verdict (always use one of three)
- **Chance possible**: t below the bar, bootstrap range contains 0, halves flip sign, or a few outliers carry everything.
- **Plausible, unverified**: above the bar but only in-sample, or only one market/timeframe/period.
- **Robust**: above the bar, out-of-sample and walk-forward positive, confirmed on ticks, several markets/periods point the same way, prop simulation bust rate acceptable.
Then always name the next useful test.

## Hard rules
- No lookahead: signal at bar close, execution from the next bar; higher-timeframe data only from closed bars.
- Bars with both SL and TP inside: assume SL first, then verify on ticks.
- Gross results do not count. Always fees + slippage; also test with doubled costs.
- A best-of-grid result is suspect if its neighbours are bad. Prefer stable plateaus.
- Fewer than ~100 trades: say the evidence is thin.
- Trade-shuffle simulations understate loss clustering; day-resampling (`prop_sim.py`) is closer but still draws from the past only.
- Floating profit counts for intraday trailing drawdowns: use MFE/MAE or a tick equity curve, not only closed-trade P&L (`mtf_backtest.py --out` writes MFE/MAE; platform exports often contain them).
- Bar timestamps: know whether your platform labels a bar with its start or END time (NinjaTrader exports use the end). Wrong assumption = shifted ORB ranges and entries (`--bar-time end`).
- Run `data_check.py` before trusting any result; run the plateau and perm tests before trusting a best-of-grid result.
- Prop-firm facts: only from `propfirms/*.json` with a source and `last_checked`; if older than ~35 days or the user is about to pay, re-read the firm's official page. Never quote affiliate sites as rules.
- Never place or modify live orders, publish, or spend money on the user's behalf without an explicit yes.
- Never put credentials or licence keys into scripts, chats or repos.

## Maintaining the prop-firm data
`propfirms/` holds one JSON per firm (schema in `propfirms/_schema.md`) and `propfirms/README.md` (generated overview). To refresh:
1. `python scripts/check_updates.py` -> lists changed / stale / unreachable pages.
2. For each changed firm: read the official page, update the JSON (fill `last_checked`, keep `sources`), set unknowns to `null`.
3. `python scripts/build_prop_table.py` regenerates the overview; add a line to `CHANGELOG.md`.
4. `python scripts/check_updates.py --update-state` stores the new page hashes.
