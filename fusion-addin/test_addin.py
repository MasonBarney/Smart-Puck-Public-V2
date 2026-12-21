"""Checks the add-in's math, its link, and SmartPuck.py itself against a stand-in Fusion:  python3 test_addin.py"""
import json, math, os, random, socket, sys, threading, time, types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ---- a stand-in for the parts of Fusion's API that the add-in uses
class V:
    def __init__(self, x, y, z): self.x, self.y, self.z = x, y, z
    @staticmethod
    def create(x, y, z): return V(x, y, z)
class Event:
    def __init__(self): self.hs = []
    def add(self, h): self.hs.append(h)
    def remove(self, h): self.hs.remove(h)
    def fire(self): [h.notify(None) for h in list(self.hs)]
class Cam:
    def __init__(self, e, t, u): self.eye, self.target, self.upVector, self.isSmoothTransition = V(*e), V(*t), V(*u), True
class View:
    def __init__(self):
        self.cam = Cam((5, -45, 20), (5, 5, 20), (0, 0, 1))
        self.frontEyeDirection, self.frontUpDirection = V(0, 1, 0), V(0, 0, 1)
        self.drawn = None
    def refresh(self): self.drawn = self.cam
    @property
    def camera(self): c = self.cam; return Cam(*[(v.x, v.y, v.z) for v in (c.eye, c.target, c.upVector)])
    @camera.setter
    def camera(self, c): assert threading.current_thread() is threading.main_thread(); self.cam = c; app.cameraChanged.fire()
class App:
    def __init__(self):
        self.activeDocument, self.activeViewport, self.events, self.queue, self.logs = 1, View(), {}, [], []
        self.cameraChanged, self.documentActivated, self.documentClosed = Event(), Event(), Event()
    def registerCustomEvent(self, i): self.events[i] = Event(); return self.events[i]
    def unregisterCustomEvent(self, i): return bool(self.events.pop(i, None))
    def fireCustomEvent(self, i): self.queue.append(i); return True
    def log(self, s): self.logs.append(s)
    def pump(self):
        while self.queue: self.events[self.queue.pop(0)].fire()
app = App()
core = types.ModuleType("adsk.core"); adsk = types.ModuleType("adsk"); adsk.core = core
core.Application = types.SimpleNamespace(get=lambda: app); core.Point3D = core.Vector3D = V
for n in ("CustomEventHandler", "CameraEventHandler", "DocumentEventHandler"): setattr(core, n, type(n, (), {}))
sys.modules.update({"adsk": adsk, "adsk.core": core})
from SmartPuck import SmartPuck, puck_link, view_math as m

ok = lambda what: print("ok  ", what)
near = lambda a, b, e=1e-6: all(abs(x - y) < e for x, y in zip(a, b))

# ---- math, for designs with Z up and with Y up
for name, F, U, R in (("Z up", (0, -1, 0), (0, 0, 1), (1, 0, 0)), ("Y up", (0, 0, 1), (0, 1, 0), (1, 0, 0))):
    T, at = (3, 4, 5), lambda d: m.add((3, 4, 5), m.scale(d, 50))
    assert near(m.angles(at(F), T, U, F, U), (0, 0)) and near(m.angles(at(R), T, U, F, U), (90, 0))
    assert near(m.angles(at(U), T, m.scale(F, -1), F, U), (0, 90))
    e, u = m.orbit(at(F), T, U, F, U, 90, 0); assert near(e, at(R)) and near(u, U)
    e, u = m.orbit(at(F), T, U, F, U, 0, 200); assert near(e, at(U), 1e-4) and near(u, m.scale(F, -1), 1e-4)
    e2, u2 = m.orbit(e, T, u, F, U, 90, 0); assert near(m.angles(e2, T, u2, F, U), (90, 90), 1e-3)
    e3, u3 = m.orbit(e2, T, u2, F, U, 0, -90); assert near(e3, at(R), 1e-3) and near(u3, U, 1e-3)
    ok(name + ": Front, Right and Top agree, tilt stops at Top, and spinning at Top works")
    rnd = random.Random(1); e, u, az, el = at(F), U, 0.0, 0.0
    for _ in range(5000):
        a, b = rnd.choice([(15, 0), (-15, 0), (5, 0), (-1, 0), (0, 5), (0, -5), (0, 15), (0, -15)])
        e, u = m.orbit(e, T, u, F, U, a, b); az += a; el = max(-90, min(90, el + b))
    ga, ge = m.angles(e, T, u, F, U)
    assert abs((ga - az + 180) % 360 - 180) < .01 and abs(ge - el) < .01 and abs(math.dist(e, T) - 50) < 1e-6 and abs(m.dot(u, m.unit(m.sub(e, T)))) < 1e-6
    ok(name + ": after 5000 turns the angles are exact, the distance is unchanged, and nothing drifts")

# ---- the whole add-in, with a stand-in puck
puck = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); puck.bind(("127.0.0.1", 0)); puck.settimeout(3)
puck_link.PuckLink.__init__.__defaults__ = (puck.getsockname()[1],)
SmartPuck.open = lambda *a: __import__("io").StringIO("127.0.0.1\n")
SmartPuck.run(None); assert not app.logs, app.logs
got, addr = puck.recvfrom(256); hello = json.loads(got); assert (hello["az"], hello["el"]) == (0, 0)
def turn(s, az, el, k=hello["k"], times=1):
    for _ in range(times): puck.sendto(json.dumps({"evt": "orbit", "s": s, "az": az, "el": el, "k": k}).encode(), addr)
    time.sleep(.15); app.pump()
def view():
    c = app.activeViewport.cam; return m.angles(*[(v.x, v.y, v.z) for v in (c.eye, c.target, c.upVector)], (0, -1, 0), (0, 0, 1))
turn(7, 15, 0, times=3); assert near(view(), (15, 0)); assert app.activeViewport.drawn is app.activeViewport.cam; ok("one detent sent three times turns the view once")
turn(7, 60, 0); assert near(view(), (60, 0)); ok("lost messages are made up by the next one")
turn(7, 60, 30); assert near(view(), (60, 30)); ok("tilt works")
turn(7, 90, 30, k="bad"); puck.sendto(b"junk", addr); assert near(view(), (60, 30)); ok("wrong key and junk are ignored")
turn(8, -15, 0); assert near(view(), (45, 30)); ok("a restarted puck carries on from the current view")
end = time.time() + 3
while time.time() < end and (hello["az"], hello["el"]) != (45, 30): hello = json.loads(puck.recv(256))
assert (hello["az"], hello["el"]) == (45, 30); ok("the puck hears the new angles")
app.activeDocument = None; app.documentClosed.fire(); turn(8, 90, 0); assert near(view(), (45, 30)); ok("nothing happens without an open design")
SmartPuck.stop(None); assert not app.logs and not app.events and not app.cameraChanged.hs; ok("stops cleanly")
print("ALL PASSED")
