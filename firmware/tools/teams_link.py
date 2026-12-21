"""Talks to the Teams desktop app for the puck: the real mute state, and mute / unmute from the dial.

Teams has a local connection for devices like this (Settings > Privacy > Third-party app API >
Manage API > Enable API). It only exists on this computer (127.0.0.1:8124). The first press during a
meeting makes Teams ask whether to allow "Smart Puck"; the token it hands back is kept in TOKEN_FILE.
No extra packages: the few bits of WebSocket needed are below.
"""
import base64
import hashlib
import json
import os
import secrets
import select
import socket
import struct
import threading
import time
import urllib.parse

TOKEN_FILE = os.path.expanduser("~/Library/Application Support/Smart Puck/teams_token")
PUCK_PORT = 47800


class WebSocket:
    def __init__(self, port, path):
        self.sock = socket.create_connection(("127.0.0.1", port), 2)
        self.buf, self.parts = b"", b""
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        while b"\r\n\r\n" not in self.buf:
            self._fill()
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        want = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        if b" 101 " not in head.split(b"\r\n")[0] or want not in head:
            self.sock.close()
            raise ConnectionError(head.split(b"\r\n")[0].decode(errors="replace"))

    def _fill(self):
        data = self.sock.recv(65536)
        if not data:
            raise ConnectionError("closed")
        self.buf += data

    def _send(self, op, data):
        mask = os.urandom(4)
        n = len(data)
        head = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else bytes([0xFE]) + struct.pack(">H", n))
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def send(self, text):
        self._send(1, text.encode())

    def read(self):
        """Call when the socket is readable; returns the complete text messages that arrived."""
        self._fill()
        out = []
        while len(self.buf) >= 2:
            n, at = self.buf[1] & 0x7F, 2
            if n == 126:
                if len(self.buf) < 4:
                    break
                n, at = struct.unpack(">H", self.buf[2:4])[0], 4
            elif n == 127:
                if len(self.buf) < 10:
                    break
                n, at = struct.unpack(">Q", self.buf[2:10])[0], 10
            if n > 1 << 20:
                raise ConnectionError("message too big")
            if len(self.buf) < at + n:
                break
            fin, op, data = self.buf[0] & 0x80, self.buf[0] & 0x0F, self.buf[at:at + n]
            self.buf = self.buf[at + n:]
            if op == 8:
                raise ConnectionError("closed by Teams")
            if op == 9:
                self._send(10, data)
            elif op in (0, 1):
                self.parts += data
                if fin:
                    out.append(self.parts.decode(errors="replace"))
                    self.parts = b""
        return out

    def close(self):
        self.sock.close()


class TeamsLink(threading.Thread):
    def __init__(self, puck, teams_port=8124, puck_port=PUCK_PORT, token_file=TOKEN_FILE):
        super().__init__(daemon=True)
        self.puck, self.teams_port, self.puck_port, self.token_file = puck, teams_port, puck_port, token_file
        self.connected = False
        self.in_meeting = False
        self.can_pair = False
        self.muted = None       # None until Teams says
        self.volume = None      # the Mac's output volume, filled in by the companion
        self.key = secrets.token_hex(8)
        self.udp, self.udp_at, self.sent_at, self.last_n = None, 0.0, 0.0, None
        self.request = 0

    # -------------------------------------------------------- Teams
    def _token(self):
        try:
            with open(self.token_file) as f:
                return f.read().strip()
        except OSError:
            return ""

    def _save_token(self, token):
        os.makedirs(os.path.dirname(self.token_file), exist_ok=True)
        with open(os.open(self.token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(token)
        print("Teams: paired", flush=True)

    def _connect(self):
        q = {"protocol-version": "2.0.0", "manufacturer": "SmartPuck", "device": "Smart Puck", "app": "Smart Puck",
             "app-version": "1.0"}
        if self._token():
            q["token"] = self._token()
        return WebSocket(self.teams_port, "/?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote))

    def _on_teams(self, text):
        try:
            msg = json.loads(text)
        except ValueError:
            return
        if msg.get("tokenRefresh"):
            self._save_token(msg["tokenRefresh"])
        update = msg.get("meetingUpdate")
        if not isinstance(update, dict):
            return
        before = (self.muted, self.in_meeting, self.can_pair)
        self.can_pair = bool((update.get("meetingPermissions") or {}).get("canPair"))
        state = update.get("meetingState")
        if state:
            self.in_meeting = bool(state.get("isInMeeting"))
            muted = state.get("isMuted")
            self.muted = muted if self.in_meeting and isinstance(muted, bool) else None
        if (self.muted, self.in_meeting, self.can_pair) != before:
            self.sent_at = 0  # tell the puck right away

    # -------------------------------------------------------- the puck
    def _tell_puck(self):
        if not (self.in_meeting or self.can_pair) or time.time() - self.sent_at < 1:
            return
        self.sent_at = time.time()
        try:
            if not self.udp or time.time() - self.udp_at > 60:  # look the puck up again now and then
                if self.udp:
                    self.udp.close()
                self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.udp.connect((socket.gethostbyname(self.puck), self.puck_port))  # only hears the puck
                self.udp_at = time.time()
            self.udp.send(json.dumps({"t": "mic", "app": "teams", "muted": self.muted, "pair": self.can_pair,
                                      "vol": self.volume, "k": self.key}).encode())
        except OSError:
            self.udp = None

    def _on_puck(self, ws):
        try:
            msg = json.loads(self.udp.recv(256))
        except (OSError, ValueError):
            return
        if not isinstance(msg, dict) or msg.get("evt") != "mic_toggle" or msg.get("k") != self.key or msg.get("n") == self.last_n:
            return
        self.last_n = msg.get("n")
        self.request += 1
        ws.send(json.dumps({"action": "toggle-mute", "parameters": {}, "requestId": self.request}))

    def run(self):
        warned = False
        while True:
            ws = None
            try:
                ws = self._connect()
                self.connected, warned = True, False
                print("Teams: connected", flush=True)
                while True:
                    self._tell_puck()
                    socks = [ws.sock] + ([self.udp] if self.udp else [])
                    for r in select.select(socks, [], [], 0.25)[0]:
                        if r is ws.sock:
                            for text in ws.read():
                                self._on_teams(text)
                        elif r is self.udp:
                            self._on_puck(ws)
            except OSError as e:  # ConnectionError and timeouts too
                if ws is None and not isinstance(e, ConnectionRefusedError) and not warned:
                    warned = True
                    print(f"Teams: can't connect ({e})", flush=True)
            if ws:
                ws.close()
            self.connected = self.in_meeting = self.can_pair = False
            self.muted = None
            time.sleep(3)
