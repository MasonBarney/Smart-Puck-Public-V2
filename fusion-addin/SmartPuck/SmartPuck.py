"""Smart Puck add-in for Fusion: the puck's dial turns the 3D view by exact degrees.

It only moves the camera; it never changes the design. The puck's address is in puck_address.txt.
Fusion's API may only be used on its main thread, so the link's thread fires a custom event and the
handler here does the work.
"""
import os
import traceback

import adsk.core

from . import puck_link, view_math

EVENT_ID = "SmartPuckTurnView"
app = None
link = None
event = None
handlers = []  # Fusion doesn't keep these alive itself


def xyz(v):
    return v.x, v.y, v.z


def read_view():
    """(viewport, camera, front, up), or None when no 3D view is open."""
    view = app.activeViewport if app.activeDocument else None
    if not view:
        return None
    return view, view.camera, view_math.scale(xyz(view.frontEyeDirection), -1), xyz(view.frontUpDirection)


def report():
    now = read_view()
    if link:
        link.set_view(view_math.angles(xyz(now[1].eye), xyz(now[1].target), xyz(now[1].upVector), now[2], now[3]) if now else None)


class TurnHandler(adsk.core.CustomEventHandler):
    def notify(self, args):
        try:
            az, el = link.take()
            now = read_view()
            if now and (az or el):
                view, cam, front, up = now
                eye, cam_up = view_math.orbit(xyz(cam.eye), xyz(cam.target), xyz(cam.upVector), front, up, az, el)
                cam.isSmoothTransition = False
                cam.eye = adsk.core.Point3D.create(*eye)
                cam.upVector = adsk.core.Vector3D.create(*cam_up)
                view.camera = cam
                view.refresh()  # without this Fusion keeps the new camera but may not draw it until later
            report()
        except Exception:
            app.log("Smart Puck: " + traceback.format_exc())


class CameraHandler(adsk.core.CameraEventHandler):
    def notify(self, args):
        try:
            report()
        except Exception:
            app.log("Smart Puck: " + traceback.format_exc())


class DocumentHandler(adsk.core.DocumentEventHandler):
    def notify(self, args):
        try:
            report()
        except Exception:
            app.log("Smart Puck: " + traceback.format_exc())


def run(context):
    global app, link, event
    app = adsk.core.Application.get()
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "puck_address.txt")) as f:
            address = f.read().strip() or "smart-puck.local"
        app.unregisterCustomEvent(EVENT_ID)  # left over if Fusion stopped the add-in uncleanly
        event = app.registerCustomEvent(EVENT_ID)
        for source, handler in ((event, TurnHandler()), (app.cameraChanged, CameraHandler()),
                                (app.documentActivated, DocumentHandler()), (app.documentClosed, DocumentHandler())):
            source.add(handler)
            handlers.append((source, handler))
        link = puck_link.PuckLink(address, lambda: app.fireCustomEvent(EVENT_ID))
        report()
        link.start()
    except Exception:
        app.log("Smart Puck: " + traceback.format_exc())


def stop(context):
    global link
    try:
        if link:
            link.stop()
            link.join(2)
            link = None
        for source, handler in handlers:
            source.remove(handler)
        handlers.clear()
        app.unregisterCustomEvent(EVENT_ID)
    except Exception:
        app.log("Smart Puck: " + traceback.format_exc())
