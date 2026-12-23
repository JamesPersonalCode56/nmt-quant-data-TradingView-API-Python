# 09 - Technical Notes

## WebSocket protocol

TradingView uses a custom framing format:

- Each message is `~m~{len}~m~{json}`
- Heartbeats are prefixed with `~h~`

Parsing and formatting is in `tradingview_api/protocol.py`.

## History completion and `prodata`

- `prodata` (`wss://prodata.tradingview.com`) exposes deeper history for paid
  plans; the default remains `data` (`wss://data.tradingview.com`).
- When a `prodata` connection cannot be established, the client retries on
  `data`.
- At the end of available history the server sends `series_completed` with
  `{"data_completed": "limit"}` in the last parameter. `ChartSession` exposes
  this through `historyEnded`, `dataCompleted`, `onHistoryEnd`, and the
  `Future` returned by `fetchMore()`.

## JSON payloads

Some requests require compact JSON (no spaces). The code uses
`json.dumps(..., separators=(",", ":"))` for those payloads.

## Threading

The WebSocket client runs in a background thread.
Callbacks execute in that thread, not the main thread.
If you update UI or shared state, use thread-safe mechanisms.

## Time units

- WebSocket chart time values are seconds.
- Some endpoints use milliseconds (for example, built-in indicator options).

## Known limitations

- TradingView endpoints can change without notice.
- Replay mode and custom chart types may require auth.
- Some indicators return compressed data that must be parsed.

