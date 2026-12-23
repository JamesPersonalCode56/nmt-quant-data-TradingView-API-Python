# TradingView API (Python)

Python port of the TradingView API wrapper.

## Quick start

Install in a local environment:

```bash
pip install -e .
```

Create a client and read chart data:

```python
import tradingview_api as TradingView

client = TradingView.Client()
chart = client.Session.Chart()

chart.setMarket("BINANCE:BTCEUR", {"timeframe": "D"})

def on_loaded():
    print("Loaded", chart.infos.get("full_name"))

chart.onSymbolLoaded(on_loaded)
```

### Paid-plan history (`prodata`)

By default the client connects to `wss://data.tradingview.com`. For a paid plan,
pass `"premium": True` to connect to `wss://prodata.tradingview.com` (or set
`"server": "prodata"` explicitly):

```python
client = TradingView.Client({
    "token": session_id,
    "signature": signature,
    "premium": True,
})
```

If the `prodata` connection fails, the client falls back to `data`. The
`server` option remains available (`"data"` is the default).

`chart.fetchMore(number)` returns a `Future` that resolves to `True` when the
server reports the end of history (`series_completed` with
`data_completed == "limit"`), and to `False` otherwise. You can also pass an
`onHistoryEnd` callback or check `chart.historyEnded`:

```python
import threading

chart.setMarket("BINANCE:BTCUSDT", {"timeframe": "60", "range": 5000})
history_ended = threading.Event()
chart.onHistoryEnd(history_ended.set)

while not chart.historyEnded:
    if chart.fetchMore(5000).result(timeout=30):
        break
```

More details:

- `docs/` for full documentation and API reference.
- `examples/` for runnable samples (some require `SESSION`/`SIGNATURE`).

## Authenticated client

Set `TV_LOGIN` and `TV_PASSWORD`, or point `TV_ENV_FILE` at an env-style
credential file containing `login` and `pass`:

```bash
export TV_ENV_FILE=/path/to/.env.tradingview
```

```python
import tradingview_api as TradingView

client = TradingView.Client.from_env()
```

See `docs/11_session_signature.md` for safe credential handling.
