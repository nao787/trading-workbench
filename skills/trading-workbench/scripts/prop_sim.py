#!/usr/bin/env python3
"""Rule-accurate prop-firm challenge simulator (standard library only).

Resamples whole TRADING DAYS (keeps intraday order and loss clustering, unlike trade-shuffling)
and applies the firm's rules. Enter the rules of YOUR plan from the firm's official page
(see propfirms/<firm>.json for a starting point, always re-check the source).

  python prop_sim.py trades.csv --target 3000 --dd 2000 --dd-type trailing-intraday \
         [--daily-loss 1100] [--consistency 0.5] [--min-days 5] [--max-days 60] [--lock-at-start] [--runs 3000]

trades.csv needs: entry_time (any parseable date/time, incl. date only) and pnl (money). Optional columns
  mfe, mae (money, both >= 0): best/worst open P&L inside the trade. REQUIRED for honest
  trailing-intraday results because floating profit raises the trailing line; without them the
  intraday result is optimistic and the script says so.
dd-type: static | trailing-eod | trailing-intraday. trailing-eod = the floor follows the previous END-OF-DAY peak but a breach
is checked in real time during the day (using mae when present). mtf_backtest.py --out writes mfe/mae automatically.
--lock-at-start: trailing floor stops rising once it reaches the start balance (common 'lock').
Intraday worst case: inside every trade the favorable excursion is assumed to come first, then the adverse one. This is conservative:
a single trade with mfe+mae >= the drawdown busts even if it was a monotonic winner. Outcome per run: pass (target reached AND consistency AND min days OK), bust (drawdown/daily-loss
breach), timeout (max-days without either)."""
import sys, os, csv, random, argparse, statistics
from collections import OrderedDict
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import ptime, read_rows, money


def load_days(path):
    rows = [r for r in read_rows(path) if any(c.strip() for c in r)]
    if len(rows) < 2: raise SystemExit(f"{path}: no trades found")
    head = [h.strip().lower() for h in rows[0]]
    if "pnl" not in head: raise SystemExit(f"{path}: column 'pnl' missing (found {head}). Use import_trades.py first.")
    it = head.index("entry_time") if "entry_time" in head else 0; ip = head.index("pnl")
    im = head.index("mfe") if "mfe" in head else None; ia = head.index("mae") if "mae" in head else None
    days = OrderedDict()
    for r in rows[1:]:
        if len(r) <= ip or not r[ip].strip(): continue
        try: d = ptime(r[it]).date()
        except ValueError: continue
        num = lambda i: (abs(money(r[i])) if i is not None and len(r) > i and r[i].strip() else None)
        days.setdefault(d, []).append((money(r[ip]), num(im), num(ia)))
    if not days: raise SystemExit(f"{path}: no usable trades")
    # add weekdays without any trade as empty days, otherwise pass speed is overestimated
    d0, d1 = min(days), max(days); d = d0
    while d <= d1:
        if d.weekday() < 5: days.setdefault(d, [])
        d += timedelta(days=1)
    return [days[k] for k in sorted(days)], (im is not None and ia is not None)


def one_run(days, rnd, a, has_exc):
    cum = 0.0; peak = 0.0; eod_peak = 0.0; best_day = 0.0
    for n_days in range(1, a.max_days + 1):
        day = rnd.choice(days); day_pnl = 0.0
        for pnl, mfe, mae in day:
            m_f = mfe if (has_exc and mfe is not None) else 0.0
            m_a = mae if (has_exc and mae is not None) else 0.0
            if a.dd_type == "trailing-intraday": top = max(peak, cum + m_f); fl = top - a.dd
            elif a.dd_type == "trailing-eod": top = eod_peak; fl = eod_peak - a.dd
            else: top = 0.0; fl = -a.dd
            if a.lock_at_start and a.dd_type != "static": fl = min(fl, 0.0)
            if cum - m_a <= fl: return "bust", n_days   # worst case inside the trade: favorable first, then adverse
            if a.daily_loss and day_pnl - m_a <= -a.daily_loss: return "bust", n_days
            cum += pnl; day_pnl += pnl
            if a.dd_type == "trailing-intraday":
                peak = max(top, cum); fl = peak - a.dd
                if a.lock_at_start: fl = min(fl, 0.0)
            if cum <= fl: return "bust", n_days
            if a.daily_loss and day_pnl <= -a.daily_loss: return "bust", n_days
        if a.dd_type == "trailing-eod": eod_peak = max(eod_peak, cum)
        if day_pnl > best_day: best_day = day_pnl
        if cum >= a.target and n_days >= a.min_days:
            if a.consistency and cum > 0 and best_day > a.consistency * cum: continue  # consistency not met yet: keep trading
            return "pass", n_days
    return "timeout", a.max_days


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file")
    p.add_argument("--target", type=float, required=True); p.add_argument("--dd", type=float, required=True)
    p.add_argument("--dd-type", choices=["static", "trailing-eod", "trailing-intraday"], default="trailing-eod")
    p.add_argument("--daily-loss", type=float, default=0); p.add_argument("--consistency", type=float, default=0, help="best day / total profit, e.g. 0.5")
    p.add_argument("--min-days", type=int, default=0); p.add_argument("--max-days", type=int, default=60)
    p.add_argument("--lock-at-start", action="store_true"); p.add_argument("--runs", type=int, default=3000)
    p.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    days, has_exc = load_days(a.file)
    if len(days) < 20: print(f"WARNING: only {len(days)} trading days of data; day-resampling is weak with so few days.")
    if a.dd_type == "trailing-intraday" and not has_exc:
        print("WARNING: no mfe/mae columns -> intraday trailing is OPTIMISTIC (floating profit that came back is invisible).")
    rnd = random.Random(a.seed); res = {"pass": [], "bust": [], "timeout": []}
    for _ in range(a.runs):
        o, d = one_run(days, rnd, a, has_exc); res[o].append(d)
    n = a.runs
    print(f"{len(days)} trading days of history | {a.runs} simulated attempts | rules: {a.dd_type}, DD {a.dd:.0f}, target {a.target:.0f}"
          + (f", daily loss {a.daily_loss:.0f}" if a.daily_loss else "") + (f", consistency {a.consistency:.0%}" if a.consistency else "")
          + (f", min days {a.min_days}" if a.min_days else "") + f", max {a.max_days} days")
    print(f"PASS {100*len(res['pass'])/n:.1f}% | BUST {100*len(res['bust'])/n:.1f}% | TIMEOUT {100*len(res['timeout'])/n:.1f}%")
    if res["pass"]: print(f"Median days to pass: {statistics.median(res['pass']):.0f}")
    if res["bust"]: print(f"Median days to bust: {statistics.median(res['bust']):.0f}")
    print("Note: future days are drawn from past days. Regime change, news days and slippage live are NOT in the data.")


if __name__ == "__main__":
    main()
