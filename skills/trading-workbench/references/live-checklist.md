# Live checklist (backtest to real account)

Order: playback/replay -> sim/demo (2-4 weeks minimum) -> challenge or minimum size -> full size. Advance only if behaviour matches the backtest.

## Before start
- [ ] Verdict at least "Plausible", tick verification done, doubled-cost stress passed.
- [ ] Equality test backtest vs replay vs live-sim: same signals, same times.
- [ ] Session/timezone filters re-checked around the DST change weeks (US and EU shift on different dates).
- [ ] Contract roll dates in the calendar; symbol not expired.
- [ ] Daily loss stop, max trades, flat time, max contracts in the code AND in the account/firm settings.
- [ ] News calendar/feed current, with a fallback.
- [ ] Multi-bot accounts: each strategy cancels only its own orders.
- [ ] Disconnect/restart behaviour: detect an open position, re-place protective orders, never double-enter.
- [ ] After a platform restart/crash the strategy state is verified (re-enabled if intended, positions and protective orders checked).
- [ ] Data-feed health visible (gaps, timestamps).
- [ ] Per-trade log: reason, time, price, slippage.

## Weekly
- Compare live vs backtest for the same period: trade count, slippage per trade, missed signals.
- Slippage above 2x assumption -> re-evaluate. Watch buffer, consistency, minimum days.

## Abort criteria (set beforehand)
- Live drawdown beyond the backtest's 95% drawdown -> pause and investigate.
- Trade count off by more than 30% of expectation -> technical fault.
- No parameter tweaking after loss days; changes only after a new backtest, logged with a date.

## Safety
- No credentials or licence keys in scripts, chats or repos. Back up/commit before changing a running strategy. No orders from tooling without the user's explicit yes.
