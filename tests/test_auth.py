from datetime import datetime
from types import SimpleNamespace

import pytest
import requests

import tradingview_api as TradingView
from tradingview_api import client as client_module
from tradingview_api import misc_requests
from tradingview_api.auth import (
    AUTH_CREDENTIAL_FILE_UNREADABLE,
    AUTH_CREDENTIALS_MISSING,
    AUTH_INVALID_CREDENTIAL_FILE,
    AUTH_LOGIN_FAILED,
    AUTH_LOGIN_INCOMPLETE,
    AUTH_LOGIN_RATE_LIMITED,
    AUTH_MISSING_CREDENTIALS,
    TradingViewAuthError,
    TradingViewCredentials,
    load_credentials,
    prelogin,
)
from tradingview_api.protocol import parse_ws_packet

FAKE_LOGIN = "fake-login@example.invalid"
FAKE_PASSWORD = "f&ke=p@ss word#1"
FAKE_SESSION = "fake-session-id"
FAKE_SIGNATURE = "fake-session-signature"
FAKE_AUTH_TOKEN = "fake-auth-token"


class FakeResponse:
    def __init__(self, payload=None, cookies=None, status_code=200, invalid_json=False):
        self._payload = payload
        self.cookies = cookies if cookies is not None else {}
        self.status_code = status_code
        self._invalid_json = invalid_json

    def json(self):
        if self._invalid_json:
            raise ValueError("not json")
        return self._payload


def _login_payload():
    return {
        "user": {
            "id": 123,
            "username": "fakeuser",
            "first_name": "Fake",
            "last_name": "User",
            "reputation": 1,
            "following": 2,
            "followers": 3,
            "notification_count": {"following": 4, "user": 5},
            "session_hash": "fake-session-hash",
            "private_channel": "fake-channel",
            "auth_token": FAKE_AUTH_TOKEN,
            "date_joined": "2024-01-01T00:00:00Z",
        }
    }


def _mock_post(monkeypatch, response=None, exc=None):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        if exc is not None:
            raise exc
        return response

    monkeypatch.setattr(misc_requests.requests, "post", fake_post)
    return calls


def _mock_login_response(monkeypatch, **kwargs):
    response = FakeResponse(
        payload=_login_payload(),
        cookies={"sessionid": FAKE_SESSION, "sessionid_sign": FAKE_SIGNATURE},
        **kwargs,
    )
    return _mock_post(monkeypatch, response=response)


def test_load_credentials_from_env_vars():
    creds = load_credentials(env={"TV_LOGIN": FAKE_LOGIN, "TV_PASSWORD": FAKE_PASSWORD})

    assert isinstance(creds, TradingViewCredentials)
    assert creds.login == FAKE_LOGIN
    assert creds.password == FAKE_PASSWORD
    assert FAKE_LOGIN not in repr(creds)
    assert FAKE_PASSWORD not in repr(creds)
    assert FAKE_LOGIN not in str(creds)
    assert FAKE_PASSWORD not in str(creds)


def test_load_credentials_from_env_file(tmp_path):
    env_file = tmp_path / "tradingview.env"
    env_file.write_text(
        f'# fake credentials\nlogin="{FAKE_LOGIN}"\nexport pass="{FAKE_PASSWORD}"\nunused=value\n',
        encoding="utf-8",
    )

    creds = load_credentials(env={}, env_file=str(env_file))

    assert creds.login == FAKE_LOGIN
    assert creds.password == FAKE_PASSWORD


def test_env_file_takes_precedence_over_env_vars(tmp_path):
    env_file = tmp_path / "tradingview.env"
    env_file.write_text(f"login={FAKE_LOGIN}\npass={FAKE_PASSWORD}\n", encoding="utf-8")

    creds = load_credentials(
        env={
            "TV_ENV_FILE": str(env_file),
            "TV_LOGIN": "other-login",
            "TV_PASSWORD": "other-password",
        }
    )

    assert creds.login == FAKE_LOGIN
    assert creds.password == FAKE_PASSWORD


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"TV_LOGIN": FAKE_LOGIN},
        {"TV_PASSWORD": FAKE_PASSWORD},
        {"TV_LOGIN": "", "TV_PASSWORD": FAKE_PASSWORD},
        {"TV_LOGIN": FAKE_LOGIN, "TV_PASSWORD": ""},
    ],
)
def test_load_credentials_rejects_missing_env_config(env):
    with pytest.raises(TradingViewAuthError) as excinfo:
        load_credentials(env=env)

    assert str(excinfo.value) == AUTH_MISSING_CREDENTIALS
    assert FAKE_LOGIN not in str(excinfo.value)
    assert FAKE_PASSWORD not in str(excinfo.value)


def test_load_credentials_rejects_unreadable_file(tmp_path):
    missing = tmp_path / "missing.env"

    with pytest.raises(TradingViewAuthError) as excinfo:
        load_credentials(env={}, env_file=str(missing))

    assert str(excinfo.value) == AUTH_CREDENTIAL_FILE_UNREADABLE
    assert str(missing) not in str(excinfo.value)


@pytest.mark.parametrize(
    "content",
    [
        f"login={FAKE_LOGIN}\n",
        f"pass={FAKE_PASSWORD}\n",
        f'login="{FAKE_LOGIN}\npass={FAKE_PASSWORD}\n',
        "login=\npass=value\n",
        "not-an-assignment\n",
        f'login=""\npass="{FAKE_PASSWORD}"\n',
    ],
)
def test_load_credentials_rejects_invalid_file(tmp_path, content):
    env_file = tmp_path / "bad.env"
    env_file.write_text(content, encoding="utf-8")

    with pytest.raises(TradingViewAuthError) as excinfo:
        load_credentials(env={}, env_file=str(env_file))

    assert str(excinfo.value) == AUTH_INVALID_CREDENTIAL_FILE
    assert FAKE_LOGIN not in str(excinfo.value)
    assert FAKE_PASSWORD not in str(excinfo.value)


def test_login_user_encodes_form_and_maps_response(monkeypatch):
    calls = _mock_login_response(monkeypatch)

    user = TradingView.loginUser(FAKE_LOGIN, FAKE_PASSWORD, remember=True, timeout=7)

    url, kwargs = calls[0]
    assert url == "https://www.tradingview.com/accounts/signin/"
    assert kwargs["data"] == {
        "username": FAKE_LOGIN,
        "password": FAKE_PASSWORD,
        "remember": "on",
    }
    assert kwargs["timeout"] == 7
    prepared = requests.Request("POST", url, data=kwargs["data"]).prepare()
    assert "f%26ke%3Dp%40ss+word%231" in prepared.body
    assert FAKE_PASSWORD not in prepared.body

    assert user["session"] == FAKE_SESSION
    assert user["signature"] == FAKE_SIGNATURE
    assert user["authToken"] == FAKE_AUTH_TOKEN
    assert user["id"] == 123
    assert user["username"] == "fakeuser"
    assert user["firstName"] == "Fake"
    assert user["lastName"] == "User"
    assert user["notifications"] == {"following": 4, "user": 5}
    assert user["sessionHash"] == "fake-session-hash"
    assert user["privateChannel"] == "fake-channel"
    assert user["joinDate"] == datetime.fromisoformat("2024-01-01T00:00:00+00:00")


def test_login_user_omits_remember_when_false(monkeypatch):
    calls = _mock_login_response(monkeypatch)

    TradingView.loginUser(FAKE_LOGIN, FAKE_PASSWORD, remember=False)

    assert calls[0][1]["data"] == {"username": FAKE_LOGIN, "password": FAKE_PASSWORD}


def test_login_user_rejects_missing_input_without_network(monkeypatch):
    calls = _mock_login_response(monkeypatch)

    with pytest.raises(TradingViewAuthError) as excinfo:
        TradingView.loginUser("", FAKE_PASSWORD)

    assert str(excinfo.value) == AUTH_CREDENTIALS_MISSING
    assert calls == []


def test_login_user_maps_network_failure_to_fixed_error(monkeypatch):
    _mock_post(monkeypatch, exc=requests.Timeout(f"timeout for {FAKE_LOGIN}"))

    with pytest.raises(TradingViewAuthError) as excinfo:
        TradingView.loginUser(FAKE_LOGIN, FAKE_PASSWORD)

    assert str(excinfo.value) == AUTH_LOGIN_FAILED
    assert FAKE_LOGIN not in str(excinfo.value)
    assert FAKE_PASSWORD not in str(excinfo.value)
    assert excinfo.value.__cause__ is None


@pytest.mark.parametrize(
    "response, expected",
    [
        (FakeResponse({"error": "credentials"}), AUTH_LOGIN_FAILED),
        (FakeResponse({"error": "rate_limit"}), AUTH_LOGIN_RATE_LIMITED),
        (FakeResponse({"error": "rate_limit"}, status_code=429), AUTH_LOGIN_RATE_LIMITED),
        (FakeResponse({"error": "other"}, status_code=500), AUTH_LOGIN_FAILED),
        (FakeResponse(status_code=429, invalid_json=True), AUTH_LOGIN_RATE_LIMITED),
        (FakeResponse(status_code=500, invalid_json=True), AUTH_LOGIN_FAILED),
        (FakeResponse(["unexpected"]), AUTH_LOGIN_FAILED),
        (
            FakeResponse(_login_payload(), cookies={"sessionid": FAKE_SESSION}),
            AUTH_LOGIN_INCOMPLETE,
        ),
        (
            FakeResponse({"user": {}}, cookies={"sessionid": FAKE_SESSION, "sessionid_sign": FAKE_SIGNATURE}),
            AUTH_LOGIN_INCOMPLETE,
        ),
    ],
)
def test_login_user_maps_failures_to_fixed_errors(monkeypatch, response, expected):
    _mock_post(monkeypatch, response=response)

    with pytest.raises(TradingViewAuthError) as excinfo:
        TradingView.loginUser(FAKE_LOGIN, FAKE_PASSWORD)

    assert str(excinfo.value) == expected
    assert FAKE_PASSWORD not in str(excinfo.value)


def test_prelogin_loads_env_and_returns_session_data(monkeypatch):
    calls = _mock_login_response(monkeypatch)

    user = prelogin(env={"TV_LOGIN": FAKE_LOGIN, "TV_PASSWORD": FAKE_PASSWORD}, remember=False)

    _, kwargs = calls[0]
    assert kwargs["data"] == {"username": FAKE_LOGIN, "password": FAKE_PASSWORD}
    assert user["session"] == FAKE_SESSION
    assert user["signature"] == FAKE_SIGNATURE
    assert user["authToken"] == FAKE_AUTH_TOKEN


def test_prelogin_rejects_incomplete_login_mapping(monkeypatch):
    monkeypatch.setattr(
        misc_requests,
        "loginUser",
        lambda *args, **kwargs: {"session": FAKE_SESSION, "signature": FAKE_SIGNATURE},
    )

    with pytest.raises(TradingViewAuthError) as excinfo:
        prelogin(TradingViewCredentials(FAKE_LOGIN, FAKE_PASSWORD))

    assert str(excinfo.value) == AUTH_LOGIN_INCOMPLETE
    assert FAKE_PASSWORD not in str(excinfo.value)


def test_prelogin_hides_unexpected_login_errors(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError(f"failed for {FAKE_LOGIN} {FAKE_PASSWORD}")

    monkeypatch.setattr(misc_requests, "loginUser", fail)

    with pytest.raises(TradingViewAuthError) as excinfo:
        prelogin(TradingViewCredentials(FAKE_LOGIN, FAKE_PASSWORD))

    assert str(excinfo.value) == AUTH_LOGIN_FAILED
    assert FAKE_LOGIN not in str(excinfo.value)
    assert FAKE_PASSWORD not in str(excinfo.value)


@pytest.fixture
def fake_websocket(monkeypatch):
    class FakeWebSocketApp:
        instances = []

        def __init__(self, url, **kwargs):
            self.url = url
            self.kwargs = kwargs
            self.sock = None
            self.sent = []
            self.closed = False
            FakeWebSocketApp.instances.append(self)

        def run_forever(self, **kwargs):
            self.run_kwargs = kwargs

        def send(self, packet):
            self.sent.append(packet)

        def close(self):
            self.closed = True

    monkeypatch.setattr(client_module.websocket, "WebSocketApp", FakeWebSocketApp)
    return FakeWebSocketApp


def test_client_from_env_logs_in_and_redacts_debug_output(
    monkeypatch, fake_websocket, tmp_path, capsys
):
    env_file = tmp_path / "tradingview.env"
    env_file.write_text(f'login="{FAKE_LOGIN}"\npass="{FAKE_PASSWORD}"\n', encoding="utf-8")
    _mock_login_response(monkeypatch)

    def unexpected_get_user(*args, **kwargs):
        raise AssertionError("getUser should not be called when prelogin returns authToken")

    monkeypatch.setattr(misc_requests, "getUser", unexpected_get_user)

    client = TradingView.Client.from_env(
        env={},
        env_file=str(env_file),
        client_options={"DEBUG": True, "server": "prodata"},
    )

    assert len(fake_websocket.instances) == 1
    assert fake_websocket.instances[0].url == (
        "wss://prodata.tradingview.com/socket.io/websocket?type=chart"
    )
    assert parse_ws_packet(client._send_queue[0]) == [
        {"m": "set_auth_token", "p": [FAKE_AUTH_TOKEN]}
    ]

    capsys.readouterr()
    client._ws_app.sock = SimpleNamespace(connected=True)
    client.sendQueue()
    output = capsys.readouterr().out

    assert "> " in output
    assert "***" in output
    assert FAKE_AUTH_TOKEN not in output
    assert FAKE_SESSION not in output
    assert FAKE_SIGNATURE not in output
    assert FAKE_PASSWORD not in output
    assert len(fake_websocket.instances[0].sent) == 1
    assert parse_ws_packet(fake_websocket.instances[0].sent[0]) == [
        {"m": "set_auth_token", "p": [FAKE_AUTH_TOKEN]}
    ]
    client.end()


def test_client_from_env_fails_closed_without_websocket(monkeypatch, fake_websocket):
    with pytest.raises(TradingViewAuthError) as excinfo:
        TradingView.Client.from_env(env={})

    assert str(excinfo.value) == AUTH_MISSING_CREDENTIALS
    assert fake_websocket.instances == []


def test_client_uses_legacy_token_and_signature_flow(monkeypatch, fake_websocket):
    calls = []

    def fake_get_user(session, signature="", location="https://www.tradingview.com/"):
        calls.append((session, signature, location))
        return {"authToken": FAKE_AUTH_TOKEN}

    monkeypatch.setattr(misc_requests, "getUser", fake_get_user)

    client = TradingView.Client(
        {
            "token": FAKE_SESSION,
            "signature": FAKE_SIGNATURE,
            "location": "https://example.invalid/",
        }
    )

    assert calls == [(FAKE_SESSION, FAKE_SIGNATURE, "https://example.invalid/")]
    assert parse_ws_packet(client._send_queue[0]) == [
        {"m": "set_auth_token", "p": [FAKE_AUTH_TOKEN]}
    ]
    client.end()


def test_client_uses_direct_auth_token_without_get_user(monkeypatch, fake_websocket):
    def unexpected_get_user(*args, **kwargs):
        raise AssertionError("getUser should not be called when authToken is provided")

    monkeypatch.setattr(misc_requests, "getUser", unexpected_get_user)

    client = TradingView.Client({"authToken": FAKE_AUTH_TOKEN})

    assert parse_ws_packet(client._send_queue[0]) == [
        {"m": "set_auth_token", "p": [FAKE_AUTH_TOKEN]}
    ]
    client.end()


def test_client_anonymous_flow_is_preserved(fake_websocket):
    client = TradingView.Client()

    assert parse_ws_packet(client._send_queue[0]) == [
        {"m": "set_auth_token", "p": ["unauthorized_user_token"]}
    ]
    assert client.isLogged
    client.end()


def test_client_credentials_error_does_not_leak_secrets(monkeypatch, fake_websocket, capsys):
    def fake_get_user(*args, **kwargs):
        raise RuntimeError(f"bad {FAKE_SESSION} {FAKE_SIGNATURE} {FAKE_PASSWORD}")

    monkeypatch.setattr(misc_requests, "getUser", fake_get_user)

    client = TradingView.Client({"token": FAKE_SESSION, "signature": FAKE_SIGNATURE})
    output = capsys.readouterr().out

    assert "Credentials error:" in output
    assert "Wrong or expired sessionid/signature" in output
    assert FAKE_SESSION not in output
    assert FAKE_SIGNATURE not in output
    assert FAKE_PASSWORD not in output
    assert client._send_queue == []
    assert not client.isLogged
    client.end()
