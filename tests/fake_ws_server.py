import base64
import hashlib
import socket
import struct
import threading

from tradingview_api.protocol import format_ws_packet

_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class FakeWebSocketServer:
    def __init__(self, reject=False, on_message=None):
        self.reject = reject
        self.on_message = on_message
        self.connections = []
        self.messages = []
        self._stop = threading.Event()
        self._clients = []
        self._clients_lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._listener.bind(("127.0.0.1", 0))
        self._listener.listen(5)
        self._listener.settimeout(0.2)
        self.port = self._listener.getsockname()[1]
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()

    @property
    def address(self):
        return f"127.0.0.1:{self.port}"

    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                conn, _addr = self._listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            conn.settimeout(0.5)
            threading.Thread(target=self._handle_client, args=(conn,), daemon=True).start()

    def _handle_client(self, conn):
        try:
            request = self._read_http_request(conn)
            if not request:
                return
            headers = self._parse_headers(request)
            with self._clients_lock:
                self.connections.append(headers)
            if self.reject:
                conn.sendall(
                    b"HTTP/1.1 503 Service Unavailable\r\n"
                    b"Content-Length: 0\r\nConnection: close\r\n\r\n"
                )
                return
            key = headers.get("sec-websocket-key")
            if not key:
                return
            accept = base64.b64encode(
                hashlib.sha1((key + _GUID).encode()).digest()
            ).decode()
            response = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            )
            conn.sendall(response.encode())
            with self._clients_lock:
                self._clients.append(conn)
            self._read_frames(conn)
        except (OSError, ValueError):
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass
            with self._clients_lock:
                if conn in self._clients:
                    self._clients.remove(conn)

    def _read_http_request(self, conn):
        data = b""
        while b"\r\n\r\n" not in data and len(data) < 65536:
            try:
                chunk = conn.recv(4096)
            except socket.timeout:
                return None
            if not chunk:
                return None
            data += chunk
        return data.decode("utf-8", errors="ignore")

    def _parse_headers(self, request):
        lines = request.split("\r\n")
        headers = {"_request_line": lines[0]}
        for line in lines[1:]:
            if ":" in line:
                key, value = line.split(":", 1)
                headers[key.strip().lower()] = value.strip()
        return headers

    def _recv_exact(self, conn, size):
        data = b""
        while len(data) < size:
            chunk = conn.recv(size - len(data))
            if not chunk:
                return None
            data += chunk
        return data

    def _read_frames(self, conn):
        while not self._stop.is_set():
            try:
                header = self._recv_exact(conn, 2)
            except socket.timeout:
                continue
            except OSError:
                return
            if not header:
                return
            first, second = header
            opcode = first & 0x0F
            masked = bool(second & 0x80)
            length = second & 0x7F
            try:
                if length == 126:
                    length = struct.unpack("!H", self._recv_exact(conn, 2))[0]
                elif length == 127:
                    length = struct.unpack("!Q", self._recv_exact(conn, 8))[0]
                mask = self._recv_exact(conn, 4) if masked else None
                payload = self._recv_exact(conn, length) if length else b""
            except (OSError, TypeError):
                return
            if payload is None or (masked and mask is None):
                return
            if mask:
                payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
            if opcode == 8:
                try:
                    conn.sendall(self._encode_frame(b"", 8))
                except OSError:
                    pass
                return
            if opcode == 9:
                try:
                    conn.sendall(self._encode_frame(payload, 10))
                except OSError:
                    return
                continue
            if opcode == 10:
                continue
            if opcode in (1, 2):
                text = payload.decode("utf-8", errors="ignore")
                with self._clients_lock:
                    self.messages.append(text)
                if self.on_message:
                    self.on_message(self, text)

    def _encode_frame(self, payload, opcode=1):
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        header = bytearray([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header.append(length)
        elif length < 65536:
            header.append(126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(127)
            header.extend(struct.pack("!Q", length))
        return bytes(header) + payload

    def send(self, packet):
        text = packet if isinstance(packet, str) else format_ws_packet(packet)
        frame = self._encode_frame(text)
        with self._clients_lock:
            clients = list(self._clients)
        with self._send_lock:
            for conn in clients:
                try:
                    conn.sendall(frame)
                except OSError:
                    pass

    def close(self):
        self._stop.set()
        try:
            self._listener.close()
        except OSError:
            pass
        with self._clients_lock:
            clients = list(self._clients)
        for conn in clients:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass
        self._thread.join(timeout=1)
