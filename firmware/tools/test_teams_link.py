"""Checks teams_link.py against a stand-in Teams and a stand-in puck:  python3 test_teams_link.py"""
import base64, hashlib, json, os, socket, struct, tempfile, threading, time

import teams_link


class FakeTeams(threading.Thread):
    """Speaks Teams' local protocol: asks to pair on the first action, then reports a meeting."""
    def __init__(self):
        super().__init__(daemon=True)
        self.srv = socket.create_server(("127.0.0.1", 0))
        self.port, self.muted, self.actions, self.paths, self.conn = self.srv.getsockname()[1], True, [], [], None

    def tx(self, obj, split=False):
        d = json.dumps(obj).encode()
        frame = lambda first, data: bytes([first]) + (bytes([len(data)]) if len(data) < 126 else b"\x7e" + struct.pack(">H", len(data))) + data
        raw = frame(0x01, d[:40]) + frame(0x89, b"hi") + frame(0x80, d[40:]) if split else frame(0x81, d)
        for i in range(0, len(raw), 50):  # dribble it out, as a real socket can
            self.conn.sendall(raw[i:i + 50]); time.sleep(0.002)

    def state(self, meeting=True, split=False):
        self.tx({"meetingUpdate": {"meetingState": {"isMuted": self.muted, "isInMeeting": meeting, "isVideoOn": False},
                                   "meetingPermissions": {"canToggleMute": meeting, "canPair": False}}}, split)

    def run(self):
        while True:
            self.conn, _ = self.srv.accept()
            f = self.conn.makefile("rb")
            path, key = f.readline().decode().split()[1], b""
            while (line := f.readline().strip()):
                if line.lower().startswith(b"sec-websocket-key:"): key = line.split(b": ")[1]
            self.paths.append(path)
            acc = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
            self.conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + acc + b"\r\n\r\n")
            paired = "token=" in path
            if paired: self.state()
            else: self.tx({"meetingUpdate": {"meetingPermissions": {"canPair": True}}})
            while True:
                h = f.read(2)
                if len(h) < 2: break
                n, mask = h[1] & 0x7F, f.read(4)
                d = bytes(b ^ mask[i % 4] for i, b in enumerate(f.read(n)))
                if h[0] & 15 != 1: continue
                self.actions.append(json.loads(d))
                if not paired: paired = True; self.tx({"tokenRefresh": "tok-1"})
                self.muted = not self.muted
                self.state(split=True)


def until(fn, what, secs=6):
    end = time.time() + secs
    while time.time() < end:
        if fn(): print("ok  ", what); return
        time.sleep(0.02)
    raise SystemExit("FAIL " + what)


teams, puck, got = FakeTeams(), socket.socket(socket.AF_INET, socket.SOCK_DGRAM), []
teams.start(); puck.bind(("127.0.0.1", 0))


def hear():
    while True:
        d, a = puck.recvfrom(512); got.append(json.loads(d)); globals()["addr"] = a


threading.Thread(target=hear, daemon=True).start()
tok = os.path.join(tempfile.mkdtemp(), "sub", "token")
link = teams_link.TeamsLink("127.0.0.1", teams.port, puck.getsockname()[1], tok)
link.volume = 55
link.start()
last = lambda: got[-1] if got else {}
press = lambda n, k=None, times=3: [puck.sendto(json.dumps({"evt": "mic_toggle", "n": n, "k": k or link.key}).encode(), addr) for _ in range(times)]

until(lambda: last().get("pair") is True and last()["muted"] is None, "before pairing the puck hears 'pair', and no mute state")
press(1)
until(lambda: last().get("muted") is False and last()["vol"] == 55, "first press pairs, toggles, and the real state comes back")
assert open(tok).read() == "tok-1" and os.stat(tok).st_mode & 0o777 == 0o600; print("ok   token saved, readable only by you")
time.sleep(0.4); assert len(teams.actions) == 1 and teams.actions[0]["action"] == "toggle-mute"; print("ok   three copies of a press toggle once")
press(2, k="0" * 16); time.sleep(0.4); assert len(teams.actions) == 1; print("ok   a press with the wrong key is ignored")
press(3)
until(lambda: last().get("muted") is True, "second press mutes")
t = time.time(); teams.muted = False; teams.state()
until(lambda: last().get("muted") is False, "muting in Teams itself reaches the puck"); assert time.time() - t < 0.5
teams.state(meeting=False); time.sleep(0.4); n = len(got); time.sleep(1.5)
assert len(got) == n and not link.in_meeting; print("ok   nothing is sent after the meeting ends")
teams.conn.shutdown(socket.SHUT_RDWR)
until(lambda: len(teams.paths) == 2 and "token=tok-1" in teams.paths[1] and link.muted is not None, "reconnects with the token")
print("ALL PASSED")
