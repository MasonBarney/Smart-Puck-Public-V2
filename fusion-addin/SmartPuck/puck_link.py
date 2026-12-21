"""The add-in's side of the UDP link to the puck (see firmware/src/applink.h). No Fusion code in here.

About once a second, and right after the view changes, the puck is told the view's angles:
    {"t":"view","app":"fusion","az":35.0,"el":20.0,"k":"<random>"}
The puck answers turns with running totals, so a message lost on Wi-Fi is made up by the next one:
    {"evt":"orbit","s":<puck session>,"az":45,"el":0,"k":"<the same k>"}
"""
import json
import secrets
import socket
import threading
import time

PUCK_PORT = 47800


class PuckLink(threading.Thread):
    def __init__(self, address, on_turn, port=PUCK_PORT):
        """on_turn() is called from this thread when take() has something."""
        super().__init__(daemon=True)
        self.address, self.port, self.on_turn = address, port, on_turn
        self.key = secrets.token_hex(8)
        self.lock = threading.Lock()
        self.view, self.changed, self.stopping = None, False, False
        self.az = self.el = 0.0
        self.session, self.totals = None, (0.0, 0.0)

    def set_view(self, view):
        """(az, el), or None when no 3D view is open."""
        with self.lock:
            if view != self.view:
                self.view, self.changed = view, True

    def take(self):
        """The turn asked for since the last call, as (az, el) degrees."""
        with self.lock:
            out, self.az, self.el = (self.az, self.el), 0.0, 0.0
        return out

    def stop(self):
        self.stopping = True

    def _heard(self, data):
        try:
            msg = json.loads(data)
            if msg["evt"] != "orbit" or msg["k"] != self.key:
                return
            session, new = msg["s"], (float(msg["az"]), float(msg["el"]))
        except (ValueError, KeyError, TypeError):
            return
        if session != self.session:  # the puck starts counting from zero
            self.session, self.totals = session, (0.0, 0.0)
        daz, del_ = new[0] - self.totals[0], new[1] - self.totals[1]
        if not (daz or del_) or abs(daz) > 720 or abs(del_) > 720:
            return
        self.totals = new
        with self.lock:
            first = not (self.az or self.el)
            self.az, self.el = self.az + daz, self.el + del_
        if first:  # otherwise a turn is already waiting to be picked up, and this joins it
            self.on_turn()

    def run(self):
        sock, looked, sent = None, 0.0, 0.0
        while not self.stopping:
            try:
                if not sock:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    sock.connect((socket.gethostbyname(self.address), self.port))  # only hears the puck
                    sock.settimeout(0.05)
                    looked = time.time()
                with self.lock:
                    view, changed = self.view, self.changed
                    due = view and time.time() - sent > (0.05 if changed else 1.0)
                    if due:
                        self.changed = False
                if due:
                    sent = time.time()
                    sock.send(json.dumps({"t": "view", "app": "fusion", "az": round(view[0], 1), "el": round(view[1], 1),
                                          "k": self.key}).encode())
                try:
                    self._heard(sock.recv(256))
                except socket.timeout:
                    if time.time() - looked > 60:  # its address may have changed
                        sock.close()
                        sock = None
            except OSError:  # puck off or not found: try again in a while
                if sock:
                    sock.close()
                sock = None
                for _ in range(50):
                    if self.stopping:
                        break
                    time.sleep(0.1)
        if sock:
            sock.close()
