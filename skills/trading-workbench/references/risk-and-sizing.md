# Risk and sizing

- **Buffer first**: size from distance to the drawdown line, not from account size. `position_size.py` gives contracts from buffer, stop distance and tick value.
- **Per-trade risk**: choose a small fraction of the remaining buffer for one stop-out; there is no universal number (the 5% default in `position_size.py` is only an example: change it). Lower it when the strategy has long losing streaks.
- **Worst day**: take the worst backtest day per 1 contract; limit contracts so that day stays under ~30% of the buffer.
- **Streaks**: from the trade list compute the longest losing streak and multiply by average loss; the buffer must survive that, not only the average case.
- **Correlated streams**: several strategies on one market lose together; count them as one position when they overlap.
- **Costs scale with size**: re-run the backtest with the real contract count; slippage per contract grows in thin markets.
- **Kill rules (decide in advance)**: daily loss stop, weekly stop, pause when live drawdown exceeds the backtest's 95th-percentile drawdown.
- **Never** increase size after losses to "get back". Increase only after the buffer has grown.
