import pandas as pd


def _ema(series, span):
    return series.ewm(span=span, adjust=False).mean()


def _rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, pd.NA)
    return 100 - (100 / (1 + rs))


def _macd(close):
    line = _ema(close, 12) - _ema(close, 26)
    signal = _ema(line, 9)
    return line, signal, line - signal


def _prepare(df):
    d = df.copy()
    d["EMA20"] = _ema(d["Close"], 20)
    d["EMA50"] = _ema(d["Close"], 50)
    d["RSI"] = _rsi(d["Close"])
    d["MACD"], d["MACDSignal"], d["MACDHist"] = _macd(d["Close"])
    mid = d["Close"].rolling(20).mean()
    sd = d["Close"].rolling(20).std()
    d["BBUpper"] = mid + 2 * sd
    d["BBLower"] = mid - 2 * sd
    return d.dropna()


def _direction(df):
    if df.empty or len(df) < 60:
        return "UNKNOWN"
    d = _prepare(df)
    if d.empty:
        return "UNKNOWN"
    last = d.iloc[-1]
    if last["EMA20"] > last["EMA50"] and last["Close"] > last["EMA20"]:
        return "BULLISH"
    if last["EMA20"] < last["EMA50"] and last["Close"] < last["EMA20"]:
        return "BEARISH"
    return "SIDEWAYS"


def analyse_asset(asset, symbol, entry, confirm, trend):
    common = {"asset": asset, "symbol": symbol}
    if entry.empty or len(entry) < 80:
        return {**common, "signal": "INSUFFICIENT DATA", "score": 0,
                "reason": "Not enough candles returned by the data provider."}
    d = _prepare(entry)
    if len(d) < 2:
        return {**common, "signal": "INSUFFICIENT DATA", "score": 0,
                "reason": "Indicators could not be calculated."}

    last, prev = d.iloc[-1], d.iloc[-2]
    confirm_dir, trend_dir = _direction(confirm), _direction(trend)
    bull = bear = 0
    reasons = []

    if last["EMA20"] > last["EMA50"]:
        bull += 1; reasons.append("EMA20 above EMA50")
    elif last["EMA20"] < last["EMA50"]:
        bear += 1; reasons.append("EMA20 below EMA50")

    if last["Close"] > last["EMA20"]:
        bull += 1
    elif last["Close"] < last["EMA20"]:
        bear += 1

    if 50 < last["RSI"] < 70:
        bull += 1; reasons.append(f"RSI supports upward momentum ({last['RSI']:.1f})")
    elif 30 < last["RSI"] < 50:
        bear += 1; reasons.append(f"RSI supports downward momentum ({last['RSI']:.1f})")
    elif last["RSI"] >= 70 or last["RSI"] <= 30:
        reasons.append(f"RSI extreme ({last['RSI']:.1f}); caution")

    if last["MACD"] > last["MACDSignal"] and last["MACDHist"] > prev["MACDHist"]:
        bull += 1; reasons.append("MACD momentum rising")
    elif last["MACD"] < last["MACDSignal"] and last["MACDHist"] < prev["MACDHist"]:
        bear += 1; reasons.append("MACD momentum falling")

    if confirm_dir == "BULLISH":
        bull += 1; reasons.append("confirmation timeframe bullish")
    elif confirm_dir == "BEARISH":
        bear += 1; reasons.append("confirmation timeframe bearish")

    if trend_dir == "BULLISH":
        bull += 1; reasons.append("higher timeframe bullish")
    elif trend_dir == "BEARISH":
        bear += 1; reasons.append("higher timeframe bearish")

    if bull >= 5 and bear == 0 and trend_dir != "BEARISH":
        signal, score = "BUY", round(100 * bull / 6)
    elif bear >= 5 and bull == 0 and trend_dir != "BULLISH":
        signal, score = "SELL", round(100 * bear / 6)
    else:
        signal, score = "WAIT", round(100 * max(bull, bear) / 6)

    return {
        **common, "signal": signal, "score": score,
        "reason": "; ".join(reasons) if reasons else "No aligned conditions.",
        "rsi": round(float(last["RSI"]), 2), "entry_close": float(last["Close"]),
        "confirm_direction": confirm_dir, "higher_direction": trend_dir,
        "bar_time": str(d.index[-1]),
    }


def format_signal(r, interval, expiry, confirm_interval=None, trend_interval=None):
    return (
        "ENOCK AI TRADING BOT\n"
        f"Asset: {r['asset']}\n"
        f"Signal: {r['signal']}\n"
        f"Setup score: {r.get('score', 0)}/100 (not win probability)\n"
        f"Entry timeframe: {interval}\n"
        f"Confirmation timeframe: {confirm_interval or 'n/a'}\n"
        f"Higher trend timeframe: {trend_interval or 'n/a'}\n"
        f"Suggested duration: {expiry} (guide only)\n"
        f"RSI: {r.get('rsi', 'n/a')}\n"
        f"Reason: {r.get('reason', '')}\n"
        "Wait for the entry candle to close and verify the live broker quote."
    )
