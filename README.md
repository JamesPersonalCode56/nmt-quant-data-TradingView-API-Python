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
