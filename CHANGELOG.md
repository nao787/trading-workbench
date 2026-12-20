# Changelog

## 0.1.0 - unreleased
- contracts.csv: all 18 rows checked against the CME Group contract-spec pages on 2026-12-20 (unit, minimum tick, tick value). Re-check before relying on it; exchanges can change specs.
- Added: cost_sensitivity, deflated_sharpe, regime, econ_filter, report, journal_review, contracts.csv, strategy templates, trading-plan template.
- Initial release: workbench skill, 14 scripts (backtest, tick verification, walk-forward, audit, robustness, prop simulation, sizing, data check, trade import, drift check, portfolio, firm-data tools), platform/backtest/prop/risk/live references, database of 25 prop firms with change watcher, smoke tests with regression tests.
- Fixed before release (found in independent review): same-bar re-entry created a fake edge on random data; trailing-EOD drawdown was checked only at day end; flat-time ignored bar length; bar-end timestamps; header-less NinjaTrader files; promo prices removed from firm data.
