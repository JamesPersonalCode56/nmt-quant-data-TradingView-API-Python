# 11 - SESSION and SIGNATURE (safe handling)

These values act like cookies for your TradingView account.
Treat them as secrets.

## How to obtain

1) Log in to https://www.tradingview.com
2) Open Developer Tools in your browser (F12)
3) Go to Application (or Storage) -> Cookies -> tradingview.com
4) Copy these cookie values:
   - `sessionid`
   - `sessionid_sign`

These map to env vars:

- `SESSION` = sessionid
- `SIGNATURE` = sessionid_sign

## Safe usage

- Do not commit them into git.
- Use environment variables or a local `.env` (ignored by git).
- Do not share screenshots or logs that include them.
- Rotate them by logging out and back in if leaked.

## Optional: pre-login from env or env file

Instead of copying browser cookies, the client can log in once and obtain
session/signature/authToken values:

```python
import tradingview_api as TradingView

client = TradingView.Client.from_env()
# or: TradingView.Client.from_env(env_file="/path/to/.env.tradingview")
```

Credential lookup order:

1. `TV_ENV_FILE` (or explicit `env_file`) with entries `login` and `pass`.
   Matching single/double quotes around values are accepted; comments and blank
   lines are ignored.
2. `TV_LOGIN` and `TV_PASSWORD` environment variables.

```text
# example file layout
login="your-login"
pass="your-password"
```

`load_credentials()` returns a `TradingViewCredentials` object whose `repr`
redacts both values. `prelogin()` calls `loginUser()` and validates that
`session`, `signature`, and `authToken` are present. Configuration and login
failures raise `TradingViewAuthError` with fixed messages; secrets are also
redacted from Client error callbacks and `DEBUG` packet output.

## Optional: loginUser

`loginUser(username, password)` can fetch session/signature/authToken, but it
sends credentials over HTTP. Use it only in trusted environments.
Prefer browser cookies or `Client.from_env()` with a protected env file.

## Common errors

- "Wrong or expired sessionid/signature": tokens are invalid or expired
- "Credentials error": same cause

## Best practices

- Use a dedicated TradingView account for API access.
- Keep SESSION/SIGNATURE scoped to minimal privileges.
- If possible, use a password manager and short-lived sessions.

