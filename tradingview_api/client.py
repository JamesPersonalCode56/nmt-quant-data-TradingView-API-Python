import threading
from types import SimpleNamespace

import websocket

from . import misc_requests
from .auth import (
    AUTH_INVALID_SESSION,
    AUTH_LOGIN_INCOMPLETE,
    TradingViewAuthError,
    load_credentials,
    prelogin,
)
from .protocol import parse_ws_packet, format_ws_packet
from .chart.session import chart_session_generator
from .quote.session import quote_session_generator


class Client:
    def __init__(self, client_options=None):
        client_options = client_options or {}
        self._debug = bool(client_options.get("DEBUG"))
        self._logged = False
        self._connected = False
        self._sessions = {}
        self._send_queue = []
        self._secrets = [
            value
            for value in (
                client_options.get("token"),
                client_options.get("signature"),
                client_options.get("authToken"),
            )
            if isinstance(value, str) and value
        ]
        self._callbacks = {
            "connected": [],
            "disconnected": [],
            "logged": [],
            "ping": [],
            "data": [],
            "error": [],
            "event": [],
        }

        self._ever_connected = False
        self._fallback_attempted = False
        self._ended = False
        self._ws_lock = threading.RLock()
        self._ws_url = None
        self._ws_app = None
        self._ws_thread = None

        server = client_options.get("server")
        if not server:
            server = "prodata" if client_options.get("premium") else "data"

        auth_token = client_options.get("authToken")
        if auth_token:
            self._queue_auth_token(auth_token)
        elif client_options.get("token"):
            try:
                user = misc_requests.getUser(
                    client_options.get("token"),
                    client_options.get("signature", ""),
                    client_options.get("location", "https://tradingview.com"),
                )
                auth_token = user.get("authToken") if isinstance(user, dict) else None
                if not isinstance(auth_token, str) or not auth_token:
                    raise TradingViewAuthError(AUTH_LOGIN_INCOMPLETE)
                self._queue_auth_token(auth_token)
            except Exception:
                self._handle_error("Credentials error:", AUTH_INVALID_SESSION)
        else:
            self._queue_auth_token("unauthorized_user_token")

        self._start_connection(server)

        self._client_bridge = {
            "sessions": self._sessions,
            "send": self.send,
            "debug": self._debug,
        }

        self.Session = SimpleNamespace(
            Quote=quote_session_generator(self._client_bridge),
            Chart=chart_session_generator(self._client_bridge),
        )

    def _start_connection(self, server):
        ws_url = f"wss://{server}.tradingview.com/socket.io/websocket?type=chart"
        ws_app = websocket.WebSocketApp(
            ws_url,
            on_open=self._on_open,
            on_message=self._on_message,
            on_close=self._on_close,
            on_error=self._on_error,
        )
        self._server = server
        self._ws_url = ws_url
        self._ws_app = ws_app
        self._ws_thread = threading.Thread(
            target=ws_app.run_forever,
            kwargs={"origin": "https://www.tradingview.com"},
            daemon=True,
        )
        self._ws_thread.start()

    def _fallback_to_data(self):
        with self._ws_lock:
            if (
                self._fallback_attempted
                or self._ended
                or self._server != "prodata"
                or self._ever_connected
            ):
                return False
            self._fallback_attempted = True
            self._start_connection("data")
            return True

    @classmethod
    def from_credentials(
        cls,
        credentials,
        client_options=None,
        remember=True,
        UA="TWAPI/3.0",
        timeout=15,
    ):
        auth = prelogin(credentials, remember=remember, UA=UA, timeout=timeout)
        options = dict(client_options or {})
        options["token"] = auth["session"]
        options["signature"] = auth["signature"]
        options["authToken"] = auth["authToken"]
        return cls(options)

    @classmethod
    def from_env(
        cls,
        env_file=None,
        env=None,
        client_options=None,
        remember=True,
        UA="TWAPI/3.0",
        timeout=15,
    ):
        credentials = load_credentials(env=env, env_file=env_file)
        return cls.from_credentials(
            credentials,
            client_options=client_options,
            remember=remember,
            UA=UA,
            timeout=timeout,
        )

    def _queue_auth_token(self, auth_token):
        if isinstance(auth_token, str) and auth_token and auth_token != "unauthorized_user_token":
            self._secrets.append(auth_token)
        self._send_queue.insert(0, format_ws_packet({"m": "set_auth_token", "p": [auth_token]}))
        self._logged = True
        self.sendQueue()

    def _redact(self, text):
        text = str(text)
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text

    @property
    def isLogged(self):
        return self._logged

    @property
    def isOpen(self):
        return bool(self._ws_app and self._ws_app.sock and self._ws_app.sock.connected)

    @property
    def server(self):
        return self._server

    def _handle_event(self, event, *data):
        for cb in self._callbacks.get(event, []):
            cb(*data)
        for cb in self._callbacks.get("event", []):
            cb(event, *data)

    def _handle_error(self, *msgs):
        msgs = tuple(self._redact(msg) for msg in msgs)
        if not self._callbacks.get("error"):
            print(*msgs)
        else:
            self._handle_event("error", *msgs)

    def _on_open(self, _ws):
        with self._ws_lock:
            if _ws is not self._ws_app:
                return
            self._connected = True
            self._ever_connected = True
        self._handle_event("connected")
        self.sendQueue()

    def _on_close(self, _ws, _status, _msg):
        with self._ws_lock:
            if _ws is not self._ws_app:
                return
            self._connected = False
            fallback = (
                not self._fallback_attempted
                and not self._ended
                and self._server == "prodata"
                and not self._ever_connected
            )
            if fallback:
                self._fallback_attempted = True
                self._start_connection("data")
            else:
                self._logged = False
        if not fallback:
            self._handle_event("disconnected")

    def _on_error(self, _ws, err):
        with self._ws_lock:
            if _ws is not self._ws_app:
                return
        self._fallback_to_data()
        self._handle_error("WebSocket error:", self._redact(err))

    def _on_message(self, _ws, message):
        if _ws is not self._ws_app:
            return
        self._parse_packet(message)

    def _parse_packet(self, message):
        if not self.isOpen:
            return
        for packet in parse_ws_packet(message):
            if self._debug:
                print("CLIENT PACKET", self._redact(packet))
            if isinstance(packet, (int, float)):
                self._ws_app.send(format_ws_packet(f"~h~{packet}"))
                self._handle_event("ping", packet)
                continue

            if isinstance(packet, dict) and packet.get("m") == "protocol_error":
                self._handle_error("Client critical error:", packet.get("p"))
                self._ws_app.close()
                return

            if isinstance(packet, dict) and packet.get("m") and packet.get("p"):
                parsed = {"type": packet.get("m"), "data": packet.get("p")}
                session = packet.get("p")[0] if packet.get("p") else None
                if session and session in self._sessions:
                    self._sessions[session]["onData"](parsed)
                    continue

            if not self._logged:
                self._handle_event("logged", packet)
                continue

            self._handle_event("data", packet)

    def send(self, packet_type, packet_data=None):
        packet_data = packet_data or []
        self._send_queue.append(format_ws_packet({"m": packet_type, "p": packet_data}))
        self.sendQueue()

    def sendQueue(self):
        while self.isOpen and self._logged and self._send_queue:
            packet = self._send_queue.pop(0)
            self._ws_app.send(packet)
            if self._debug:
                print(">", self._redact(packet))

    def onConnected(self, cb):
        self._callbacks["connected"].append(cb)

    def onDisconnected(self, cb):
        self._callbacks["disconnected"].append(cb)

    def onLogged(self, cb):
        self._callbacks["logged"].append(cb)

    def onPing(self, cb):
        self._callbacks["ping"].append(cb)

    def onData(self, cb):
        self._callbacks["data"].append(cb)

    def onError(self, cb):
        self._callbacks["error"].append(cb)

    def onEvent(self, cb):
        self._callbacks["event"].append(cb)

    def end(self):
        with self._ws_lock:
            self._ended = True
            ws_app = self._ws_app
        if ws_app and ws_app.sock:
            ws_app.close()
        return True
