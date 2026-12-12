# ENOCK AI TRADING BOT – Bright Signals Edition

## What's new
- Bright, clean dashboard theme.
- Clear BUY / SELL / WAIT signal labels (BUY corresponds to upward/CALL direction; SELL corresponds to downward/PUT direction).
- Entry timeframe plus confirmation and higher-trend timeframes shown on each signal.
- Suggested trade duration shown as a guide.
- Automatic refresh using the selected refresh interval.
- Telegram alerts use BUY / SELL terminology and include timeframe information.
- Signal history export to CSV.

## Run on Windows
Open Command Prompt in this folder and run:

```bat
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Then open `http://localhost:8501` in your browser if it does not open automatically.

## Important market-data limitations
This version uses Yahoo Finance public-market data. It does not provide Pocket Option OTC quotes and its prices may be delayed, incomplete, unavailable for some intervals, or different from a broker's executable quote. Do not treat these signals as guaranteed trade instructions. The setup score measures indicator agreement, not the probability of a winning trade. Wait for the selected entry candle to close, verify the broker's live price, and manage risk. The app does not place trades.

## Timeframe mapping
- 1m entry: 5m confirmation, 15m higher trend
- 5m entry: 15m confirmation, 1h higher trend
- 15m entry: 30m confirmation, 1h higher trend
- 30m entry: 1h confirmation, 1d higher trend
- 1h entry: 1d confirmation and higher trend

The suggested duration is a user-selected guide, not a forecast of how long a move will last.
