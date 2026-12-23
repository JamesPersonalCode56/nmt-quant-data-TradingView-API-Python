# 02 - Setup

## Requirements

- Python 3.9 or newer
- Network access to TradingView endpoints

## Virtual environment + Poetry

A local venv is recommended to avoid global package conflicts.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install poetry
poetry install
```

If you already have a venv and want Poetry to use it:

```bash
POETRY_VIRTUALENVS_CREATE=false poetry install
```

## Environment variables

Some features need authentication:

- `SESSION` : sessionid cookie value
- `SIGNATURE` : sessionid_sign cookie value

Pre-login credentials can also be loaded from:

- `TV_LOGIN` and `TV_PASSWORD` environment variables, or
- `TV_ENV_FILE` pointing to an env-style file with `login` and `pass` entries
  (quoted values are accepted)

`TV_ENV_FILE` takes precedence when set. Configuration errors and login
failures raise a fixed `TradingViewAuthError` without exposing credential values.

You can obtain sessions from TradingView web login or via `prelogin()`.

