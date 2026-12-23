# 07 - Testing

Tests are located in `tests/`.

Run all tests:

```bash
pytest
```

Skip network tests:

```bash
TRADINGVIEW_SKIP_NETWORK=1 pytest
```

Notes:

- `tests/test_prodata_history.py` uses a local fake WebSocket server and does
  not require network access.
- Many other tests require TradingView endpoints and can be flaky.
- Authenticated tests require `SESSION` and `SIGNATURE`.
- Pre-login auth tests (`tests/test_auth.py`) are fully mocked and run offline.
- If you see intermittent failures, retry the test or increase timeouts.

