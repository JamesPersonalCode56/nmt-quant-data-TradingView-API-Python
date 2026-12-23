# 08 - Troubleshooting

## Common errors

### "Credentials error: Wrong or expired sessionid/signature"
- Your SESSION/SIGNATURE are invalid or expired.
- Re-login on TradingView and update env vars.

### "TradingView login failed" / "TradingView login failed: rate limit"
- `loginUser`, `prelogin`, and `Client.from_env()` fail closed with fixed
  messages for network errors, rejected logins, rate limits, and incomplete
  responses. Wait before retrying rate-limited logins.
- "Missing TradingView credentials" / "Invalid TradingView credential file":
  check `TV_LOGIN`/`TV_PASSWORD` or the `login`/`pass` entries in `TV_ENV_FILE`.

### "Critical error: invalid parameters"
- Usually caused by invalid timeframe or missing range.
- Use valid timeframes: "1", "5", "15", "60", "240", "D", "W", "M".

### "Series error: custom_resolution"
- Custom timeframes require a paid TradingView plan.

### No data / empty periods
- Wait longer: WebSocket is async.
- Check network access (firewalls or blocked endpoints).
- For intraday data, you may need auth.

### Paid plan returns only shallow history
- Connect to `prodata` with `TradingView.Client({"premium": True, ...})` and a
  valid paid-plan `token`/`signature`. If `prodata` cannot connect, the client
  falls back to `data`.
- Stop paging when `fetchMore()` resolves `True`, `onHistoryEnd` fires, or
  `chart.historyEnded` becomes `True`.

## Stability tips

- Reuse a single Client instance per process.
- Avoid creating too many chart sessions at once.
- If a study or chart fails, delete it and retry.

