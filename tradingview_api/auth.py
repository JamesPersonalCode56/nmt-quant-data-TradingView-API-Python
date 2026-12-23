import os
from dataclasses import dataclass
from pathlib import Path

AUTH_CREDENTIALS_MISSING = "TradingView credentials missing"
AUTH_MISSING_CREDENTIALS = (
    "Missing TradingView credentials: set TV_LOGIN and TV_PASSWORD or TV_ENV_FILE"
)
AUTH_INVALID_CREDENTIAL_FILE = "Invalid TradingView credential file"
AUTH_CREDENTIAL_FILE_UNREADABLE = "TradingView credential file could not be read"
AUTH_LOGIN_FAILED = "TradingView login failed"
AUTH_LOGIN_RATE_LIMITED = "TradingView login failed: rate limit"
AUTH_LOGIN_INCOMPLETE = "TradingView login failed: incomplete response"
AUTH_INVALID_SESSION = "Wrong or expired sessionid/signature"


class TradingViewAuthError(ValueError):
    pass


@dataclass(frozen=True, repr=False)
class TradingViewCredentials:
    login: str
    password: str

    def __repr__(self):
        return "TradingViewCredentials(login='***', password='***')"

    __str__ = __repr__


def _parse_env_file(text):
    values = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            raise TradingViewAuthError(AUTH_INVALID_CREDENTIAL_FILE)
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value[:1] in ("'", '"'):
            quote = value[0]
            if len(value) < 2 or value[-1] != quote:
                raise TradingViewAuthError(AUTH_INVALID_CREDENTIAL_FILE)
            value = value[1:-1]
        if key in ("login", "pass"):
            if not value:
                raise TradingViewAuthError(AUTH_INVALID_CREDENTIAL_FILE)
            values[key] = value
    if not values.get("login") or not values.get("pass"):
        raise TradingViewAuthError(AUTH_INVALID_CREDENTIAL_FILE)
    return TradingViewCredentials(values["login"], values["pass"])


def load_credentials(env=None, env_file=None):
    env = os.environ if env is None else env
    source = env_file if env_file is not None else env.get("TV_ENV_FILE")
    if source:
        try:
            text = Path(source).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError, TypeError, ValueError):
            raise TradingViewAuthError(AUTH_CREDENTIAL_FILE_UNREADABLE) from None
        return _parse_env_file(text)

    login = env.get("TV_LOGIN")
    password = env.get("TV_PASSWORD")
    if not isinstance(login, str) or not login or not isinstance(password, str) or not password:
        raise TradingViewAuthError(AUTH_MISSING_CREDENTIALS)
    return TradingViewCredentials(login, password)


def prelogin(
    credentials=None,
    env=None,
    env_file=None,
    remember=True,
    UA="TWAPI/3.0",
    timeout=15,
):
    if credentials is None:
        credentials = load_credentials(env=env, env_file=env_file)
    if not isinstance(credentials, TradingViewCredentials):
        raise TradingViewAuthError(AUTH_CREDENTIALS_MISSING)

    from .misc_requests import loginUser

    try:
        user = loginUser(
            credentials.login,
            credentials.password,
            remember=remember,
            UA=UA,
            timeout=timeout,
        )
    except TradingViewAuthError:
        raise
    except Exception:
        raise TradingViewAuthError(AUTH_LOGIN_FAILED) from None

    required = ("session", "signature", "authToken")
    if not all(isinstance(user.get(key), str) and user.get(key) for key in required):
        raise TradingViewAuthError(AUTH_LOGIN_INCOMPLETE)
    return user
