# 10 - API Reference

All names follow the JS library style (camelCase).

## Module functions (tradingview_api)

- `getTA(market_id)`
  - market_id: "EXCHANGE:SYMBOL" (example: "BINANCE:BTCUSDT")
  - return: dict of periods -> {Other, All, MA}

- `searchMarket(search, filter="")`
  - search: string keywords
  - filter: optional market type
  - return: list of dicts with keys `id`, `symbol`, `exchange`, `description`, `getTA`

- `searchMarketV3(search, filter="", offset=0)`
  - newer search endpoint

- `searchIndicator(search="")`
  - return: list of dicts with keys `id`, `name`, `author`, `type`, `get`

- `getIndicator(indicator_id, version="last", session="", signature="")`
  - indicator_id example: "STD;Supertrend%Strategy" or "PUB;xxxxx"
  - return: `PineIndicator`
  - note: private indicators require session/signature

- `loginUser(username, password, remember=True, UA="TWAPI/3.0", timeout=15)`
  - return: user dict containing `session`, `signature`, and `authToken`
  - raises `TradingViewAuthError` on network, HTTP, rate-limit, or incomplete response

- `load_credentials(env=None, env_file=None)`
  - loads `TV_LOGIN`/`TV_PASSWORD` or `login`/`pass` entries from `TV_ENV_FILE`
  - return: `TradingViewCredentials` with redacted `repr`

- `prelogin(credentials=None, env=None, env_file=None, remember=True, UA="TWAPI/3.0", timeout=15)`
  - loads credentials when omitted, logs in, and validates `session`, `signature`, and `authToken`
  - return: user dict

- `TradingViewAuthError`
  - subclass of `ValueError`; fixed, secret-free auth/configuration errors

- `getUser(session, signature="", location="https://www.tradingview.com/")`
  - return: user dict

- `getPrivateIndicators(session, signature="")`
  - return: list of private indicator entries, each has a `get()` function

- `getChartToken(layout, credentials=None)`
  - credentials: {id, session, signature}
  - return: token string

- `getDrawings(layout, symbol="", credentials=None, chart_id="_shared")`
  - return: list of drawings

## Client

Create:

```python
client = TradingView.Client(options)
```

Options:

- `token`: sessionid cookie
- `signature`: sessionid_sign cookie
- `authToken`: pre-login auth token (skips `getUser`)
- `server`: "data" (default) | "prodata" | "widgetdata"
- `premium`: boolean convenience option, selects "prodata" when `server` is not set
- `location`: TradingView base URL
- `DEBUG`: enable secret-redacted debug logging

Factories:

- `Client.from_env(env_file=None, env=None, client_options=None, remember=True, UA="TWAPI/3.0", timeout=15)`
  - loads credentials and pre-logs in before opening the WebSocket
- `Client.from_credentials(credentials, client_options=None, remember=True, UA="TWAPI/3.0", timeout=15)`
  - pre-logs in with a `TradingViewCredentials` object

Paid plans get deeper history on `prodata`. If the `prodata` connection fails,
the client falls back to `data`.

Properties:

- `isLogged`
- `isOpen`
- `server`: current server ("data" or "prodata")

Methods:

- `send(type, params=[])`
- `sendQueue()`
- `onConnected(cb)`
- `onDisconnected(cb)`
- `onLogged(cb)`
- `onPing(cb)`
- `onData(cb)`
- `onError(cb)`
- `onEvent(cb)`
- `end()`

## Chart session

Create:

```python
chart = client.Session.Chart()
```

Properties:

- `infos`: symbol metadata
- `periods`: list of candles (latest first)
- `historyEnded`: `True` after `series_completed` reports `data_completed == "limit"`
- `dataCompleted`: last `data_completed` value from `series_completed`
- `Study`: constructor for studies

Methods:

- `setMarket(symbol, options={})`
  - options: timeframe, range, to, adjustment, backadjustment, session, currency, type, inputs, replay

- `setSeries(timeframe="240", range=100, reference=None)`
- `setTimezone(timezone)`
- `fetchMore(number=1)` -> Future resolving to `True` when `data_completed == "limit"`, else `False`
- `replayStep(number=1)` -> Future
- `replayStart(interval=1000)` -> Future
- `replayStop()` -> Future
- `delete()`

Events:

- `onSymbolLoaded(cb)`
- `onUpdate(cb)`
- `onHistoryEnd(cb)`: called once when `data_completed == "limit"` arrives
- `onReplayLoaded(cb)`
- `onReplayPoint(cb)`
- `onReplayResolution(cb)`
- `onReplayEnd(cb)`
- `onError(cb)`
- `onEvent(cb)`

## Chart Study

Create:

```python
study = chart.Study(indicator)
```

Properties:

- `instance`: indicator instance
- `periods`: list of plot values
- `graphic`: parsed graphic data
- `strategyReport`: strategy performance report

Methods:

- `setIndicator(indicator)`
- `onReady(cb)`
- `onUpdate(cb)`
- `onError(cb)`
- `onEvent(cb)`
- `remove()`

## Quote session

Create:

```python
quote = client.Session.Quote({"fields": "all"})
market = quote.Market("BTCEUR")
```

Quote options:

- `fields`: "all" | "price"
- `customFields`: list of field names

Market methods:

- `onLoaded(cb)`
- `onData(cb)`
- `onError(cb)`
- `onEvent(cb)`
- `close()`

Quote session methods:

- `delete()`

## PineIndicator

Create with `getIndicator()`. Methods:

- `setOption(key, value)`
- `setType(type)`

Properties:

- `pineId`, `pineVersion`
- `description`, `shortDescription`
- `inputs`, `plots`, `script`
- `type`

## BuiltInIndicator

Create:

```python
indicator = TradingView.BuiltInIndicator("VbPFixed@tv-basicstudies-241!")
```

Methods:

- `setOption(key, value, FORCE=False)`

Properties:

- `type`
- `options`

## PinePermManager

Create:

```python
manager = TradingView.PinePermManager(session, signature, pine_id)
```

Methods:

- `getUsers(limit=10, order="-created")`
- `addUser(username, expiration=None)`
- `modifyExpiration(username, expiration=None)`
- `removeUser(username)`

