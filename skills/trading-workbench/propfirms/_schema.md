# Prop firm record schema

One JSON file per firm: `propfirms/<slug>.json` (slug = lowercase, hyphens).
**Rule: only record what the firm's OWN pages state (rules page, help center, FAQ, terms).** Never copy from affiliate/review sites. Unknown or not stated -> `null`. Do not guess. Paraphrase, do not paste long text.

```json
{
  "name": "Example Firm",
  "slug": "example-firm",
  "market": ["futures"],            // futures | forex-cfd | stocks | options | crypto
  "website": "https://...",
  "sources": [ {"url": "https://...", "what": "rules page", "fetched": "YYYY-MM-DD"} ],
  "last_checked": "YYYY-MM-DD",
  "us_clients_accepted": true,       // true | false | null
  "platforms": ["NinjaTrader", "Tradovate"],
  "data_feed": "Rithmic",            // or null
  "instruments": "CME micro and mini futures",
  "account_models": [                // one entry per program/plan the firm offers
    {
      "name": "50K Evaluation",
      "start_balance": 50000,
      "profit_target": 3000,
      "drawdown": {
        "type": "trailing-intraday | trailing-eod | static | other",
        "amount": 2000,
        "includes_unrealized": true,   // does floating profit raise the trailing line?
        "locks_at": "start balance after X profit",   // or null
        "notes": null
      },
      "daily_loss_limit": null,
      "consistency_rule": "best day <= 50% of total profit",   // or null if none
      "min_trading_days": null,
      "max_contracts": null,
      "time_limit_days": null,
      "price": null,                  // one-time or monthly, with currency in 'price_note'
      "price_note": null
    }
  ],
  "funded_stage": {
    "profit_split": "90%",
    "payout_conditions": "short paraphrase",
    "min_payout": null,
    "payout_frequency": null,
    "payout_cap_note": null,
    "lifetime_payout_limit_note": null
  },
  "trading_rules": {
    "news_trading": "allowed | restricted | forbidden | null",
    "overnight_holding": "allowed | forbidden | null",
    "must_flat_before": "e.g. 16:59 ET or null",
    "bots_ea_policy": "short paraphrase or null",
    "copy_trading_policy": "short paraphrase or null",
    "scalping_limits": null,
    "other_prohibited": []
  },
  "confidence": "high | medium | low",   // high = all key fields read on official pages
  "missing": ["fields you could not verify"]
}
```

## Conventions (added after review)
- `drawdown.type` values: `static`, `trailing-intraday`, `trailing-eod`, `other` (these are the names `scripts/prop_sim.py --dd-type` uses; `other` = percent-based or hybrid, explain in `notes`).
- Numeric fields (`amount`, `profit_target`, `daily_loss_limit`, `max_contracts`, `price`, `min_trading_days`, `time_limit_days`, `start_balance`) hold **a number, a string, or null**. Use a string when the firm defines the value as a percentage ("6% of start balance") or a range ("2500 to 150000"); use `null` for "not found"; use the string "none" only when the page states there is no limit.
- Optional extra key `us_note` (string): details on US clients; `sources[].manual: true` marks a page that bots cannot fetch (403/JavaScript) and must be re-read by hand.
- **Never record promo prices, discount codes, referral links or marketing claims.** If only a promotional price is visible, set `price: null`.
- `confidence`: **high** = drawdown type/amount, profit target, payout conditions and automation (bot/EA) policy were all read on the firm's official pages (prices, US eligibility, minor fields may still be missing). **medium** = most of those read, or some conflicting between official pages. **low** = official pages unreachable, facts partly from search excerpts of the firm's own domain, or the program is in transition. Every `missing` entry must say what to check.
- Sources: official domains only (the firm's website, help center, terms). Search-engine excerpts of official pages may be used only with `confidence` low/medium and must say so in `notes`.
