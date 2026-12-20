# Contributing

- **Prop-firm corrections/additions**: edit or add `skills/trading-workbench/propfirms/<slug>.json` following `_schema.md`. Every fact must come from the firm's OFFICIAL page; put the URL in `sources` and set `last_checked`. Unknown = `null`. No affiliate links, no review-site data, no pasted long text. Run `python skills/trading-workbench/scripts/build_prop_table.py`.
- **Scripts**: standard library only, Python 3.9+, no network access except `check_updates.py`. Add a test run or sample command to the PR description.
- **Docs**: keep claims about platforms version-neutral or dated.
- Never commit credentials, licence keys, proprietary strategy code or personal data.
