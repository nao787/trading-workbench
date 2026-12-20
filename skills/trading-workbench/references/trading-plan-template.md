# Trading plan (fill in; keep it to one page)

## Scope
- Markets and contracts traded: ______ (point/tick values: references/contracts.csv)
- Sessions and hours; flat by: ______ (check the prop firm's flat-by rule)
- Account(s) and rules that apply: drawdown type, daily loss limit, consistency rule (propfirms/)

## Strategy (one per section)
- Name / version / date frozen: ______
- Setup in words (what must be true): ______
- Entry trigger (exact): ______
- Stop (exact, in ticks or rule): ______
- Targets / exit rules: ______
- Filters (time, news, volatility): ______
- Evidence: backtest period, trades, net after costs, max drawdown, t-value, variants tested, DSR, robustness result

## Risk
- Risk per trade: ______ (money and % of drawdown limit)
- Max trades per day: ______; max loss per day (stop trading at): ______
- Max contracts: ______; scaling rule: ______
- After N losses in a row: ______
- Events I will not trade: ______

## Before the session
- [ ] Data/platform connected, correct contract month
- [ ] Today's events checked
- [ ] Daily loss and drawdown distance known
- [ ] Orders and bot settings match this plan

## After the session
- [ ] Every trade in the journal with followed_rules yes/no rated right after the trade
- [ ] What broke the plan today, if anything: ______

## Review (weekly / monthly)
- journal_review.py: cost of rule breaks
- drift_check.py: live versus backtest
- Change rules only here, never during a session; log the change and date.
