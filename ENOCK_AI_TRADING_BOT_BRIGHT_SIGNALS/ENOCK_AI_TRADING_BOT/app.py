import os
import time
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
import yfinance as yf
from streamlit_autorefresh import st_autorefresh

from engine import analyse_asset, format_signal

st.set_page_config(page_title="ENOCK AI TRADING BOT", page_icon="📈", layout="wide")

# Bright, clean interface (independent of the user's Streamlit system theme).
st.markdown("""
<style>
.stApp { background: #f4f7fb; color: #172033; }
[data-testid="stHeader"] { background: rgba(244,247,251,.92); }
[data-testid="stSidebar"] { background: #eaf0f8; }
.block-container { padding-top: 1.7rem; }
.signal-card { background: #ffffff; border: 1px solid #dce5f0; border-radius: 14px;
  padding: 18px 20px; margin: 8px 0 16px 0; box-shadow: 0 3px 12px rgba(31,55,90,.06); }
.buy { color: #087443; font-weight: 800; font-size: 1.65rem; }
.sell { color: #c12d3a; font-weight: 800; font-size: 1.65rem; }
.wait { color: #68758a; font-weight: 800; font-size: 1.45rem; }
.small-note { color: #56657a; font-size: .9rem; }
</style>
""", unsafe_allow_html=True)

st.title("📈 ENOCK AI TRADING BOT")
st.caption("Market analysis dashboard • BUY / SELL / WAIT guidance • No trades are placed automatically")

DEFAULT_ASSETS = {
    "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "JPY=X",
    "AUD/USD": "AUDUSD=X", "USD/CAD": "CAD=X", "USD/CHF": "CHF=X",
    "NZD/USD": "NZDUSD=X", "Gold": "GC=F", "Bitcoin": "BTC-USD",
    "Ethereum": "ETH-USD", "S&P 500": "^GSPC",
}

CONFIRM_MAP = {"1m": "5m", "5m": "15m", "15m": "30m", "30m": "1h", "1h": "1d"}
TREND_MAP = {"1m": "15m", "5m": "1h", "15m": "1h", "30m": "1d", "1h": "1d"}

with st.sidebar:
    st.header("Trading settings")
    chosen = st.multiselect("Assets to analyse", list(DEFAULT_ASSETS), default=["EUR/USD", "GBP/USD", "USD/JPY"])
    interval = st.selectbox("Signal / entry timeframe", ["1m", "5m", "15m", "30m", "1h"], index=0)
    refresh = st.selectbox("Refresh interval", [30, 60, 120, 300], index=1, format_func=lambda x: f"{x} seconds")
    min_score = st.slider("Minimum setup score", 50, 100, 75, 5)
    expiry = st.selectbox("Suggested trade duration (guide)", ["1 minute", "3 minutes", "5 minutes", "10 minutes", "15 minutes"], index=2)
    st.caption(f"Confirmation: {CONFIRM_MAP[interval]}  •  Higher trend: {TREND_MAP[interval]}")
    st.divider()
    st.subheader("Telegram alerts (optional)")
    tg_token = st.text_input("Bot token", value=os.getenv("TELEGRAM_BOT_TOKEN", ""), type="password")
    tg_chat = st.text_input("Chat ID", value=os.getenv("TELEGRAM_CHAT_ID", ""))
    send_alerts = st.checkbox("Send alerts for new qualifying signals", value=False)
    st.caption("Credentials are not saved by this app. Use environment variables for regular use.")

st.info(
    "BUY means upward direction (CALL); SELL means downward direction (PUT). "
    "The signal is based on technical-indicator agreement, not a guaranteed prediction. "
    "Wait for the selected entry candle to close; if the signal changes on refresh, do not rely on the old signal. "
    "Yahoo Finance prices can be delayed or unavailable and may differ from Pocket Option. OTC prices are not supported."
)

if "sent_signals" not in st.session_state:
    st.session_state.sent_signals = set()
if "history" not in st.session_state:
    st.session_state.history = []
if "results" not in st.session_state:
    st.session_state.results = []
if "last_run" not in st.session_state:
    st.session_state.last_run = 0


def get_data(symbol, data_interval):
    period = "7d" if data_interval in ("1m", "5m", "15m", "30m") else "1y" if data_interval == "1d" else "1mo"
    data = yf.download(symbol, period=period, interval=data_interval, progress=False,
                       auto_adjust=True, threads=False)
    if data is None or data.empty:
        return pd.DataFrame()
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)
    data = data.rename(columns=str.title)
    required = ["Open", "High", "Low", "Close", "Volume"]
    if not all(c in data.columns for c in required):
        return pd.DataFrame()
    return data[required].dropna()


c1, c2, c3, c4 = st.columns(4)
c1.metric("Assets selected", len(chosen))
c2.metric("Entry timeframe", interval)
c3.metric("Confirmation", CONFIRM_MAP[interval])
c4.metric("Higher trend", TREND_MAP[interval])

st_autorefresh(interval=refresh * 1000, key="market_refresh")
run_now = (st.button("🔄 Analyse markets now", type="primary")
           or not st.session_state.results
           or time.time() - st.session_state.last_run >= refresh)
if run_now:
    results = []
    progress = st.progress(0, text="Preparing market analysis...")
    for i, name in enumerate(chosen):
        symbol = DEFAULT_ASSETS[name]
        try:
            entry = get_data(symbol, interval)
            confirm = get_data(symbol, CONFIRM_MAP[interval])
            trend = get_data(symbol, TREND_MAP[interval])
            results.append(analyse_asset(name, symbol, entry, confirm, trend))
        except Exception as exc:
            results.append({"asset": name, "symbol": symbol, "signal": "DATA ERROR", "score": 0,
                            "reason": str(exc), "entry_timeframe": interval,
                            "confirm_timeframe": CONFIRM_MAP[interval], "trend_timeframe": TREND_MAP[interval]})
        progress.progress((i + 1) / max(len(chosen), 1), text=f"Analysed {name}")
    progress.empty()
    st.session_state.results = results
    st.session_state.last_run = time.time()

st.subheader("Live analysis signals")
st.caption(f"Last analysis: {datetime.fromtimestamp(st.session_state.last_run).strftime('%Y-%m-%d %H:%M:%S') if st.session_state.last_run else 'Not run yet'}")

results = st.session_state.results
if not chosen:
    st.warning("Select at least one asset in the sidebar.")
elif not results:
    st.info("Click Analyse markets now to generate signals.")
else:
    cards = st.columns(3)
    for idx, r in enumerate(results):
        with cards[idx % 3]:
            sig = r.get("signal", "WAIT")
            display_sig = "BUY" if sig == "BUY" else "SELL" if sig == "SELL" else sig
            css = "buy" if sig == "BUY" else "sell" if sig == "SELL" else "wait"
            st.markdown('<div class="signal-card">', unsafe_allow_html=True)
            st.markdown(f"### {r.get('asset', 'Unknown asset')}")
            st.markdown(f'<div class="{css}">{display_sig}</div>', unsafe_allow_html=True)
            st.metric("Setup score", f"{r.get('score', 0)}/100")
            st.write(f"**Entry timeframe:** {interval}")
            st.write(f"**Confirmation timeframe:** {CONFIRM_MAP[interval]}")
            st.write(f"**Higher trend timeframe:** {TREND_MAP[interval]}")
            st.write(f"**Suggested duration:** {expiry}")
            st.write("**Timing:** Wait for the current entry candle to close; reassess before the next candle.")
            st.write(r.get("reason", "No aligned conditions."))
            if r.get("rsi") is not None:
                st.caption(f"RSI: {r['rsi']}  •  Last candle: {r.get('bar_time', 'n/a')}")
            st.caption(f"Data symbol: {r.get('symbol', '')}")
            st.markdown('</div>', unsafe_allow_html=True)

            if sig in ("BUY", "SELL") and r.get("score", 0) >= min_score:
                key = f"{r['symbol']}|{sig}|{r.get('bar_time', '')}|{interval}"
                if send_alerts and tg_token and tg_chat and key not in st.session_state.sent_signals:
                    try:
                        import requests
                        msg = format_signal(r, interval, expiry, CONFIRM_MAP[interval], TREND_MAP[interval])
                        resp = requests.post(f"https://api.telegram.org/bot{tg_token}/sendMessage",
                                             data={"chat_id": tg_chat, "text": msg}, timeout=10)
                        resp.raise_for_status()
                        st.session_state.sent_signals.add(key)
                        st.success("Telegram alert sent.")
                    except Exception as exc:
                        st.error(f"Telegram alert failed: {exc}")

            if sig in ("BUY", "SELL"):
                st.session_state.history.append({
                    "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "asset": r.get("asset"), "signal": sig, "score": r.get("score", 0),
                    "entry_timeframe": interval, "confirmation_timeframe": CONFIRM_MAP[interval],
                    "higher_trend_timeframe": TREND_MAP[interval], "suggested_duration": expiry,
                })

st.subheader("Signal history")
if st.session_state.history:
    hist = pd.DataFrame(st.session_state.history).drop_duplicates()
    st.dataframe(hist.tail(100), use_container_width=True, hide_index=True)
    st.download_button("Download signal history (CSV)", hist.to_csv(index=False),
                       "enock_signal_history.csv", "text/csv")
else:
    st.caption("No BUY/SELL signals recorded in this session.")

st.caption("A setup score is an indicator-agreement score, NOT a probability of winning. Verify prices and risk before trading.")

