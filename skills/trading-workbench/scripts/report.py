#!/usr/bin/env python3
"""Self-contained HTML report from a trade file (no internet, no libraries). (standard library only)

  python report.py trades.csv --out report.html [--title "My strategy"] [--tested N]

Contents: key numbers (trades, net, win rate, profit factor, max drawdown, t-value), equity curve, monthly table,
and the same honesty warnings as audit.py. The file is one HTML page you can open in any browser or attach to a
review. It shows only what is in the trade file: it does not know about costs, data quality or how many variants you tried
(--tested is printed as given)."""
import sys, os, argparse, html, statistics, math
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades
from audit import max_drawdown


def svg(vals, w=760, h=240):
    if len(vals) < 2: return ""
    lo, hi = min(vals + [0]), max(vals + [0]); span = (hi - lo) or 1
    pts = " ".join(f"{20 + i * (w - 40) / (len(vals) - 1):.1f},{h - 20 - (v - lo) / span * (h - 40):.1f}" for i, v in enumerate(vals))
    zero = h - 20 - (0 - lo) / span * (h - 40)
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Equity curve">'
            f'<line x1="20" x2="{w - 20}" y1="{zero:.1f}" y2="{zero:.1f}" stroke="#999" stroke-dasharray="4"/>'
            f'<polyline fill="none" stroke="#1769aa" stroke-width="2" points="{pts}"/>'
            f'<text x="20" y="14" font-size="12">high {hi:,.0f}</text><text x="20" y="{h - 4}" font-size="12">low {lo:,.0f}</text></svg>')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("trades"); p.add_argument("--out", default="report.html"); p.add_argument("--title", default="Strategy report")
    p.add_argument("--tested", type=int, default=1)
    a = p.parse_args()
    tr = read_trades(a.trades)
    if len(tr) < 2: raise SystemExit("Need at least 2 trades.")
    x = [t["pnl"] for t in tr]; n = len(x); tot = sum(x)
    wins = [v for v in x if v > 0]; loss = [v for v in x if v < 0]
    pf = sum(wins) / -sum(loss) if loss else float("inf")
    sd = statistics.stdev(x); t = statistics.mean(x) / (sd / math.sqrt(n)) if sd else float("nan")
    cum = []; c = 0.0
    for v in x: c += v; cum.append(c)
    months = {}
    for tt in tr: months.setdefault(tt["entry_time"].strftime("%Y-%m"), []).append(tt["pnl"])
    rows = "".join(f"<tr><td>{m}</td><td>{len(v)}</td><td>{sum(v):,.0f}</td></tr>" for m, v in sorted(months.items()))
    warn = []
    if n < 100: warn.append(f"Only {n} trades: results are weak evidence either way.")
    if a.tested > 1: warn.append(f"{a.tested} variants were tested to find this: the t-value must clear a much higher bar than 2.")
    if t != t: warn.append("All trades have the same P&L (zero variance): the t-value is undefined.")
    elif t < 2: warn.append("t-value below 2: not distinguishable from luck (trade-level t ignores autocorrelation).")
    best = max(x)
    if tot > 0 and best > 0.3 * tot: warn.append(f"The best single trade is {best / tot:.0%} of total profit: outlier dependence.")
    e = html.escape
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(a.title)}</title>
<style>body{{font:15px system-ui,sans-serif;max-width:820px;margin:2em auto;padding:0 1em;color:#222}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:4px 10px;text-align:right}}.w{{background:#fff3cd;padding:6px 10px;margin:4px 0;border-left:4px solid #e0a800}}</style></head><body>
<h1>{e(a.title)}</h1><p>{tr[0]["entry_time"]:%Y-%m-%d} to {max(q["exit_time"] for q in tr):%Y-%m-%d}, from file {e(os.path.basename(a.trades))}. Not investment advice; past results do not predict future results.</p>
<table><tr><th>Trades</th><th>Net P&amp;L</th><th>Win rate</th><th>Profit factor</th><th>Max drawdown</th><th>t-value</th></tr>
<tr><td>{n}</td><td>{tot:,.0f}</td><td>{len(wins) / n:.0%}</td><td>{pf:.2f}</td><td>{max_drawdown(x):,.0f}</td><td>{t:.2f}</td></tr></table>
{"".join(f'<div class="w">{e(w)}</div>' for w in warn)}
<h2>Equity curve (per trade)</h2>{svg(cum)}
<h2>By month</h2><table><tr><th>Month</th><th>Trades</th><th>Net</th></tr>{rows}</table>
</body></html>"""
    d_ = os.path.dirname(os.path.abspath(a.out)); os.makedirs(d_, exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f: f.write(doc)
    print(f"Report written: {a.out} ({n} trades, net {tot:,.0f}, t {t:.2f})")

if __name__ == "__main__": main()
