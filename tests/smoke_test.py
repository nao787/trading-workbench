#!/usr/bin/env python3
"""Smoke test: generates synthetic data and runs every script end to end. Exit code 0 = all ran and key outputs present.
  python tests/smoke_test.py"""
import os, sys, random, subprocess, tempfile, csv
from datetime import datetime, timedelta

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "trading-workbench", "scripts")
tmp = tempfile.mkdtemp(prefix="tw_smoke_")
random.seed(5); px = 15000.0
tick = os.path.join(tmp, "ticks.csv")
with open(tick, "w") as f:
    f.write("time,price,size\n")
    for day in range(45):
        t = datetime(2026, 1, 5) + timedelta(days=day, hours=9, minutes=30)
        if t.weekday() >= 5: continue
        end = t.replace(hour=16, minute=0)
        while t < end:
            px = round((px + random.choice([-.25, 0, .25]) * random.choice([1, 1, 2])) * 4) / 4
            f.write(f"{t:%Y-%m-%d %H:%M:%S},{px},1\n"); t += timedelta(seconds=random.randint(2, 6))
bars = {}
for t, p, s in list(csv.reader(open(tick)))[1:]:
    k = t[:16]; p = float(p); b = bars.setdefault(k, [p, p, p, p]); b[1] = max(b[1], p); b[2] = min(b[2], p); b[3] = p
bar = os.path.join(tmp, "bars.csv")
with open(bar, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["time", "open", "high", "low", "close"])
    for k in sorted(bars): w.writerow([k + ":00"] + bars[k])
tr = os.path.join(tmp, "trades.csv")
fails = []


def run(name, args, expect):
    r = subprocess.run([sys.executable, os.path.join(S, name)] + args, capture_output=True, text=True, cwd=tmp)
    ok = r.returncode in (0,) and all(e in r.stdout for e in expect)
    print(("PASS " if ok else "FAIL ") + name + " " + " ".join(args[:3]))
    if not ok:
        fails.append(name); print(r.stdout[-800:], r.stderr[-800:])
    return r


run("data_check.py", [bar], ["No blockers"])
run("mtf_backtest.py", [tick, "--strat", "breakout", "--tf", "5,15", "--grid", "n=10,20;sl=20,40;tp=40,80", "--out", tr], ["Best variant", "Out-of-sample"])
run("tick_verify.py", [tr, tick], ["trades found in the ticks"])
run("audit.py", [tr, "--tested", "16"], ["t-value"])
run("prop_sim.py", [tr, "--target", "3000", "--dd", "2000", "--dd-type", "trailing-eod", "--runs", "300"], ["PASS"])
run("walk_forward.py", [tick, "--strat", "breakout", "--tf", "5", "--grid", "n=10,20;sl=20,40;tp=40,80", "--train-days", "15", "--test-days", "5", "--min-trades", "5"], ["Walk-forward OOS"])
run("position_size.py", ["--buffer", "2000", "--stop-ticks", "40", "--tick-value", "0.5"], ["contract"])
run("robustness.py", ["buckets", tr, "--by", "hour", "--runs", "200"], ["bucket"])
run("robustness.py", ["perm", tr, bar, "--runs", "100"], ["p-value"])
run("robustness.py", ["plateau", tick, "--strat", "breakout", "--grid", "n=10,20;sl=20,40", "--tf", "5"], ["parameter sets"])
live = os.path.join(tmp, "live.csv")
lines = open(tr).read().splitlines(); open(live, "w").write("\n".join([lines[0]] + lines[-40:]) + "\n")
run("drift_check.py", [tr, live, "--runs", "200"], ["Win rate"])
run("portfolio.py", [tr, live], ["COMBINED"])
run("cost_sensitivity.py", [tr, "--fee-used", "4", "--slip-used", "1", "--tickvalue", "5"], ["Break-even slippage"])
run("deflated_sharpe.py", [tr, "--trials", "20"], ["DSR"])
run("report.py", [tr, "--out", os.path.join(tmp, "rep.html")], ["Report written"])
run("import_trades.py", [tr, "--out", os.path.join(tmp, "imp.csv"), "--format", "generic", "--map", "pnl=pnl,entry_time=entry_time,exit_time=exit_time,side=side"], ["trades"])
run("build_prop_table.py", [], ["firms written"])
run("lint_propfirms.py", [], ["checked"])

# ---- regression tests for bugs found in review ----
sys.path.insert(0, S)
import mtf_backtest as m


def regress():
    ok = True
    tot = 0.0; ntr = 0; gross = []
    for seed in range(6):                      # random walks must NOT produce an edge, and trades must never overlap
        random.seed(100 + seed); p = 15000.0; bs = []
        for day in range(30):
            t0 = datetime(2026, 1, 5) + timedelta(days=day, hours=9, minutes=30)
            if t0.weekday() >= 5: continue
            for k in range(390):
                o = p
                for _ in range(5): p = round((p + random.choice([-.25, 0, .25]) * random.choice([1, 1, 2])) * 4) / 4
                bs.append((t0 + timedelta(minutes=k), o, max(o, p), min(o, p), p))
        b = m.resample(bs, 5); sg = m.signals("breakout", b, {"n": 10}, None)
        trs = m.run(b, sg, 40, 80, .25, 5, 1, 0.5, datetime.strptime("15:55", "%H:%M").time(), 5)
        gross += [t["pnl"] + 1 + 2 * 0.5 * 5 for t in trs]   # add costs back: gross P&L must show no edge on random walks
        for i in range(1, len(trs)):
            if trs[i]["entry_time"] <= trs[i - 1]["exit_time"] and trs[i]["entry_time"].date() == trs[i - 1]["exit_time"].date():   # same-bar re-entry gives entry_time == previous exit_time
                ok = False; print("FAIL overlap", trs[i - 1]["entry_time"], trs[i]["entry_time"])
        for t in trs:
            if t["exit_time"].time() > datetime.strptime("16:00", "%H:%M").time() or t["exit_time"].date() != t["entry_time"].date(): ok = False; print("FAIL exit after flat", t["entry_time"], t["exit_time"])
        tot += sum(t["pnl"] for t in trs); ntr += len(trs)
    if tot >= 0: ok = False; print("FAIL: random walks show positive net after costs", tot)
    import statistics
    tg = statistics.mean(gross) / (statistics.pstdev(gross) / len(gross) ** 0.5)
    if tg > 2.5: ok = False; print(f"FAIL: gross t-value on random walks is {tg:.2f}: engine produces a fake edge")
    print(("PASS" if ok else "FAIL") + f" regression: random-walk breakout total {tot:.0f} over {ntr} trades, no overlaps")
    return ok


def regress_prop():
    # one day: -2500 then +2600, target 100, dd 2000: static AND trailing-eod must bust (review finding)
    f = os.path.join(tmp, "one.csv"); open(f, "w").write("entry_time;pnl\n2026-01-05 10:00:00;-2500\n2026-01-05 11:00:00;2600\n")
    ok = True
    for typ in ("static", "trailing-eod", "trailing-intraday"):
        r = subprocess.run([sys.executable, os.path.join(S, "prop_sim.py"), f, "--target", "100", "--dd", "2000", "--dd-type", typ, "--runs", "50"], capture_output=True, text=True)
        if "BUST 100.0%" not in r.stdout: ok = False; print("FAIL prop_sim", typ, r.stdout[-300:])
    print(("PASS" if ok else "FAIL") + " regression: prop_sim busts on -2500 day for all drawdown types")
    return ok


def regress_io():
    ok = True
    sys.path.insert(0, S)
    import tw_common as tc
    for txt, want in [("$1,234.50", 1234.5), ("(12.5)", -12.5), ("-12,5", -12.5), ("1.234,50", 1234.5), ("\u22125", -5.0), ("1,234,567.89", 1234567.89)]:
        if abs(tc.money(txt) - want) > 1e-9: ok = False; print("FAIL money", txt, tc.money(txt))
    for bad in ("nan", "inf"):
        try: tc.money(bad); ok = False; print("FAIL money accepts", bad)
        except ValueError: pass
    for txt in ("05.01.2026", "1/5/2026", "2026.01.05", "2026-01-05T09:30", "2026-01-05 09:30:00 -0500", "1/5/2026 9:31:00 AM", "20240102 093000 1230000"):
        try: tc.ptime(txt)
        except ValueError: ok = False; print("FAIL ptime", txt)
    # header-less NinjaTrader bar file through mtf_backtest and data_check
    nt = os.path.join(tmp, "nt_bars.txt")
    with open(nt, "w") as f:
        for k in sorted(bars):
            b = bars[k]; f.write(k.replace("-", "").replace(" ", " ").replace(":", "") [:8] + " " + k[11:13] + k[14:16] + "00;" + ";".join(str(x) for x in b) + ";1\n")
    r = subprocess.run([sys.executable, os.path.join(S, "data_check.py"), nt], capture_output=True, text=True)
    if "bars" not in r.stdout or r.returncode != 0: ok = False; print("FAIL header-less NT bars in data_check", r.stdout[-300:], r.stderr[-300:])
    r = subprocess.run([sys.executable, os.path.join(S, "mtf_backtest.py"), nt, "--strat", "breakout", "--tf", "5", "--grid", "n=10;sl=20;tp=40", "--bar-time", "end"], capture_output=True, text=True)
    if "Best variant" not in r.stdout: ok = False; print("FAIL header-less NT bars in mtf_backtest", r.stdout[-300:], r.stderr[-300:])
    # TradingView new layout and MT5 balance row
    tvn = os.path.join(tmp, "tv_new.csv")
    open(tvn, "w").write("Trade #,Type,Date and time,Signal,Price USD,Position size (qty),Net P&L USD,Net P&L %,Favorable excursion USD,Adverse excursion USD\n"
                         "1,Exit long,2026-01-05 10:02,Close,15010.25,1,200,0.1,220,40\n1,Entry long,2026-01-05 09:31,Buy,15000.25,1,200,0.1,220,40\n")
    r = subprocess.run([sys.executable, os.path.join(S, "import_trades.py"), tvn, "--out", os.path.join(tmp, "tv_new_out.csv")], capture_output=True, text=True)
    if "1 trades" not in r.stdout: ok = False; print("FAIL TradingView new layout", r.stdout[-300:], r.stderr[-300:])
    mt = os.path.join(tmp, "mt5_bal.csv")
    open(mt, "w").write("Time,Position,Symbol,Type,Volume,Price,S / L,T / P,Time,Price,Commission,Swap,Profit\n"
                        "2026.01.05 09:31:00,1001,EURUSD,buy,0.10,1.1000,1.0950,1.1100,2026.01.05 10:02:00,1.1050,-0.70,0.00,50.00\n"
                        "2026.01.05 08:00:00,1002,,balance,,,,,2026.01.05 08:00:00,,0.00,0.00,10000.00\n")
    r = subprocess.run([sys.executable, os.path.join(S, "import_trades.py"), mt, "--out", os.path.join(tmp, "mt5_out.csv")], capture_output=True, text=True)
    if "1 trades" not in r.stdout or "net 50.00" not in r.stdout: ok = False; print("FAIL MT5 balance row imported as trade", r.stdout[-300:], r.stderr[-300:])
    nd = os.path.join(tmp, "notes_commas.csv")
    open(nd, "w").write('entry_time;exit_time;pnl;notes\n2026-01-05 09:31;2026-01-05 10:00;100;"a, b, c, d, e, f"\n2026-01-06 09:31;2026-01-06 10:00;-40;"x, y, z, 1, 2"\n')
    r = subprocess.run([sys.executable, os.path.join(S, "report.py"), nd, "--out", os.path.join(tmp, "n.html")], capture_output=True, text=True)
    if "Report written" not in r.stdout: ok = False; print("FAIL delimiter detection with commas in notes", r.stdout[-200:], r.stderr[-200:])
    print(("PASS" if ok else "FAIL") + " regression: parsers (money/ptime, header-less NT, TradingView new layout, MT5 balance rows)")
    return ok


if not regress_io(): fails.append("regression-io")

if not regress(): fails.append("regression-backtest")
if not regress_prop(): fails.append("regression-prop_sim")
print("\nFAILED: " + ", ".join(fails) if fails else "\nAll smoke tests passed.")
sys.exit(1 if fails else 0)
