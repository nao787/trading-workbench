# Strategy templates

Starting points to test, not recommendations. None of these has an edge by default; most simple versions do not survive costs.
Write the rules down BEFORE testing, count every variant you try, and run the honesty chain (audit, robustness, deflated Sharpe).

## 1. VWAP reversion
- Idea: price stretched far from session VWAP tends to move back.
- Entry: close deviates from VWAP by k x (average true range of N bars); trade toward VWAP at next bar open.
- Exit: touch of VWAP, or stop at 1 x the deviation distance, or flat time.
- Parameters: k, N, stop multiple. Keep the grid small (under 20 combinations).
- Traps: VWAP needs a session-correct anchor (for example the session open); state which one you used; strong trend days produce the large losses; test costs first, reversion trades are short and cost-sensitive.

## 2. Opening gap
- Idea A (fade): a gap fills during the session. Idea B (follow): a large gap continues.
- Entry: after the first bar(s) of the cash session, direction by gap sign; require gap larger than g x ATR(daily).
- Exit: gap fill, fixed target in ATR, stop beyond the first bar's extreme, flat before the close.
- Traps: define "gap" against the correct previous session close; both A and B can look fine in sub-periods, test halves.

## 3. Inside bar breakout
- Idea: a bar completely inside the previous bar marks compression; trade the break.
- Entry: stop order one tick beyond the mother bar's high/low; cancel the other side when one fills.
- Exit: opposite side of the mother bar, or R-multiple target.
- Traps: placing both sides is a bracket; some prop firms forbid non-directional brackets (see propfirms/). Same-bar fill ordering is unknown from bars: use tick_verify.py.

## 4. Exit modules (combine with any entry)
- Break-even: after a profit of x ticks move the stop to entry plus costs. It can lower the average win; compare with and without.
- Trailing stop: by fixed ticks, by ATR multiple, or below the last swing. Test several widths; a tight trail on noisy data mostly pays costs.
- Time stop: exit after N bars if neither stop nor target hit. Can limit holding time and drift; cheap to test.
- Scale-out: partial at 1R, rest trailing. Changes the payoff shape, not the edge; judge by the total.

## Before you trust any of them
1. data_check.py on the data. 2. mtf_backtest.py with realistic fee + slippage. 3. cost_sensitivity.py. 4. audit.py --tested N.
5. robustness.py plateau/perm/buckets. 6. deflated_sharpe.py --trials N. 7. walk_forward.py. 8. prop_sim.py for your account rules.
