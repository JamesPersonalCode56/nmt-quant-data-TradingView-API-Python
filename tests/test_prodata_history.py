import threading
import time
from urllib.parse import urlparse, urlunparse

import pytest

import tradingview_api as TradingView
import tradingview_api.client as client_module
from tradingview_api.protocol import parse_ws_packet
from .fake_ws_server import FakeWebSocketServer
from .utils import wait_for


class FakeWebSocketHosts:
    def __init__(self, monkeypatch):
        self.urls = []
        self._routes = {}
        original = client_module.websocket.WebSocketApp
        hosts = self

        def factory(url, **kwargs):
            hosts.urls.append(url)
            parsed = urlparse(url)
            target = hosts._routes.get(parsed.hostname)
            if target is not None:
                url = urlunparse(
                    ("ws", target, parsed.path, parsed.params, parsed.query, parsed.fragment)
                )
            return original(url, **kwargs)

        monkeypatch.setattr(client_module.websocket, "WebSocketApp", factory)

    def route(self, host, server):
        self._routes[host] = server.address


@pytest.fixture
def servers():
    created = []

    def make(**kwargs):
        server = FakeWebSocketServer(**kwargs)
        created.append(server)
        return server

    yield make
    for server in created:
        server.close()


def test_premium_selects_prodata_host(monkeypatch, servers):
    data_server = servers()
    prodata_server = servers()
    hosts = FakeWebSocketHosts(monkeypatch)
    hosts.route("data.tradingview.com", data_server)
    hosts.route("prodata.tradingview.com", prodata_server)

    client = TradingView.Client({"premium": True})
    try:
        client.onError(lambda *args: None)
        assert wait_for(lambda: client.isOpen, timeout=5, interval=0.05)
        assert hosts.urls == [
            "wss://prodata.tradingview.com/socket.io/websocket?type=chart"
        ]
        assert wait_for(lambda: len(prodata_server.connections) == 1, timeout=5, interval=0.05)
        assert not data_server.connections
        assert client.server == "prodata"
    finally:
        client.end()


def test_default_server_is_data(monkeypatch, servers):
    data_server = servers()
    hosts = FakeWebSocketHosts(monkeypatch)
    hosts.route("data.tradingview.com", data_server)

    client = TradingView.Client()
    try:
        client.onError(lambda *args: None)
        assert wait_for(lambda: client.isOpen, timeout=5, interval=0.05)
        assert hosts.urls == [
            "wss://data.tradingview.com/socket.io/websocket?type=chart"
        ]
        assert client.server == "data"
    finally:
        client.end()


def test_premium_falls_back_to_data_on_connect_failure(monkeypatch, servers):
    rejecting_server = servers(reject=True)
    data_server = servers()
    hosts = FakeWebSocketHosts(monkeypatch)
    hosts.route("prodata.tradingview.com", rejecting_server)
    hosts.route("data.tradingview.com", data_server)

    client = TradingView.Client({"premium": True})
    try:
        client.onError(lambda *args: None)
        assert wait_for(lambda: client.isOpen, timeout=5, interval=0.05)
        assert hosts.urls == [
            "wss://prodata.tradingview.com/socket.io/websocket?type=chart",
            "wss://data.tradingview.com/socket.io/websocket?type=chart",
        ]
        assert wait_for(lambda: len(data_server.connections) == 1, timeout=5, interval=0.05)
        assert len(rejecting_server.connections) == 1
        assert client.server == "data"
        assert wait_for(lambda: data_server.messages, timeout=5, interval=0.05)
    finally:
        client.end()


def test_fetch_more_stops_on_limit_flag(monkeypatch, servers):
    responses = iter(["session", "limit"])

    def on_message(server, raw):
        for packet in parse_ws_packet(raw):
            if packet.get("m") == "request_more_data":
                session_id = packet["p"][0]
                server.send(
                    {
                        "m": "series_completed",
                        "p": [
                            session_id,
                            "s1",
                            "streaming",
                            {"data_completed": next(responses)},
                        ],
                    }
                )

    data_server = servers(on_message=on_message)
    hosts = FakeWebSocketHosts(monkeypatch)
    hosts.route("data.tradingview.com", data_server)

    client = TradingView.Client()
    try:
        client.onError(lambda *args: None)
        assert wait_for(
            lambda: client.isOpen and client.isLogged, timeout=5, interval=0.05
        )
        chart = client.Session.Chart()
        ended = threading.Event()
        chart.onHistoryEnd(ended.set)

        first = chart.fetchMore(2)
        assert first.result(timeout=5) is False
        assert chart.historyEnded is False
        assert chart.dataCompleted == "session"
        assert not ended.is_set()

        second = chart.fetchMore(2)
        assert second.result(timeout=5) is True
        assert chart.historyEnded is True
        assert chart.dataCompleted == "limit"
        assert ended.wait(5)

        requests_before = sum(
            "request_more_data" in message for message in data_server.messages
        )
        third = chart.fetchMore(2)
        assert third.done() and third.result() is True
        time.sleep(0.1)
        requests_after = sum(
            "request_more_data" in message for message in data_server.messages
        )
        assert requests_after == requests_before
    finally:
        client.end()
