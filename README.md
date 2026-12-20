# Trading Workbench (Claude skill)

One skill that carries a trading idea through the whole chain, on any platform:

**idea -> hypothesis -> code -> multi-timeframe backtest -> tick verification -> chance check -> walk-forward -> prop-firm simulation -> sizing -> live checklist**

- Platforms covered: NinjaTrader 8, Sierra Chart, ATAS, MetaTrader 5, TradingView/Pine, TradeStation, Quantower/Tradovate, Python.
- Markets: futures first; the rule database also covers forex/CFD, stocks, options and crypto prop firms.
- Python scripts use the standard library only (developed on 3.14, written for 3.9+, CI tests 3.9 and 3.12), no installs.
- A maintained database of prop-firm rules (`propfirms/`) with source URLs and check dates, plus a change watcher.

## What makes it different
Most trading skills help you *write* strategies or *run* a backtest. This one is built around the question **"is this result real?"**:
- `audit.py`: t-value against a multiple-testing bar that rises with the number of variants you tried, bootstrap range, halves test, outlier dependence.
- `tick_verify.py`: re-plays bar-test trades on real ticks and shows how much the bar test guessed.
- `prop_sim.py`: resamples whole trading days and applies real challenge rules (static / trailing end-of-day / trailing intraday drawdown, daily loss, consistency rule, minimum days).
- `walk_forward.py`: rolling train/test; only the stitched test windows count.
- `robustness.py`: random-entry null test, parameter-plateau test, best-hour test with multiple-comparison correction.
- `data_check.py`, `import_trades.py`: catch bad data and convert platform exports before you trust a number.
- `drift_check.py`, `portfolio.py`: live-versus-backtest monitoring and multi-strategy correlation.
- `cost_sensitivity.py`, `deflated_sharpe.py`, `regime.py`, `econ_filter.py`: break-even costs, multiple-testing correction, regime split, event filter.
- `report.py`, `journal_review.py`: HTML report and journal review.

## Install
**Claude Code (personal skill):** copy `skills/trading-workbench/` to `~/.claude/skills/trading-workbench/` (Windows: `%USERPROFILE%\.claude\skills\`).
**Per project:** copy it to `<project>/.claude/skills/trading-workbench/`.
Then ask Claude things like "audit this trade list", "backtest an ORB on these minute bars across 1/5/15 min", "what is my chance to pass a trailing-intraday 50K challenge with these trades?".

## Quick start
```
python skills/trading-workbench/scripts/mtf_backtest.py data.csv --strat orb --open 09:30 --tf 1,5,15 --grid "m=15,30;sl=40,80;tp=80,160" --split 0.7 --out trades.csv
python skills/trading-workbench/scripts/tick_verify.py trades.csv ticks.csv
python skills/trading-workbench/scripts/audit.py trades.csv --tested 24
python skills/trading-workbench/scripts/prop_sim.py trades.csv --target 3000 --dd 2000 --dd-type trailing-intraday
```

## Prop-firm data
`skills/trading-workbench/propfirms/` - one JSON per firm, **taken from the firms' own pages**, each with sources, `last_checked` and a `confidence` rating. Where an official page could not be fetched (403/JavaScript) the file says so and has confidence `low`: those facts came from search excerpts of the firm's own domain and must be verified by hand. Overview: `propfirms/README.md`. Rules change often: treat the data as a starting point and confirm on the official page before paying anything. Update flow: `check_updates.py` -> re-read changed pages -> edit JSON -> `build_prop_table.py` -> CHANGELOG.

## Limits (read this)
- Backtests describe the past. Passing every check here does not make a strategy profitable.
- The built-in strategy templates are teaching examples, not recommendations.
- The prop simulator draws future days from past days; regime change, news days and live slippage are not in the data.
- Intraday-trailing results need MFE/MAE columns to be honest; without them they are optimistic (the script warns).
- Prop-firm data may be outdated or wrong. This is not legal, tax or financial advice. See `DISCLAIMER.md`.

## Contributing
See `CONTRIBUTING.md`. Corrections to prop-firm data need an official source URL.
