# 05 - Misc Requests

These helpers use HTTP endpoints (not WebSocket).

## Market search

```python
results = TradingView.searchMarketV3("BINANCE:BTCUSDT")
for item in results[:3]:
    print(item["id"], item["description"])
```

## Indicator search

```python
results = TradingView.searchIndicator("RSI")
print(len(results))
```

## Technical analysis

```python
ta = TradingView.getTA("BINANCE:BTCUSDT")
print(ta["1D"]["All"])
```

## Login and user

```python
creds = TradingView.load_credentials()  # TV_LOGIN/TV_PASSWORD or TV_ENV_FILE
user = TradingView.prelogin(creds)
info = TradingView.getUser(user["session"], user["signature"])
```

`loginUser(username, password, remember=True)` form-encodes credentials and
returns `session`, `signature`, and `authToken`. Login/network/rate-limit
failures raise `TradingViewAuthError` with fixed messages; credential values
are never included in exception or log output.

## Private indicators

```python
priv = TradingView.getPrivateIndicators(session, signature)
for item in priv:
    indic = item["get"]()
```

## Drawings

```python
drawings = TradingView.getDrawings(layout_id, "", {
    "session": session,
    "signature": signature,
    "id": user_id,
})
```

## Pine permissions

```python
from tradingview_api import PinePermManager

manager = PinePermManager(session, signature, pine_id)
manager.getUsers()
manager.addUser("TradingView")
```

