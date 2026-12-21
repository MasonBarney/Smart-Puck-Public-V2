"""Turning a camera around its target. Vectors are (x, y, z) tuples; no Fusion code in here.

"front" points from the model to the viewer in the view cube's Front view, and "up" is that view's up.
Azimuth: 0 = Front, 90 = Right, 180 = Back, -90 = Left. Elevation: 90 = Top, -90 = Bottom.
"""
import math


def dot(a, b): return sum(x * y for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def scale(a, k): return tuple(x * k for x in a)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a))
    return scale(a, 1 / n)


def rotate(v, axis, deg):
    """v turned around the unit vector axis (right-hand rule)."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return add(add(scale(v, c), scale(cross(axis, v), s)), scale(axis, dot(axis, v) * (1 - c)))


def angles(eye, target, cam_up, front, up):
    """(azimuth, elevation) in degrees."""
    d, front, up = unit(sub(eye, target)), unit(front), unit(up)
    right = cross(up, front)
    el = math.degrees(math.asin(max(-1.0, min(1.0, dot(d, up)))))
    if abs(el) > 89.5:  # straight above or below: the camera's own up says which way it faces
        d = scale(cam_up, -1 if el > 0 else 1)
    return math.degrees(math.atan2(dot(d, right), dot(d, front))), el


def orbit(eye, target, cam_up, front, up, az, el):
    """Camera moved by az and el degrees; returns (eye, up). The distance to the target stays the same."""
    up, cam_up = unit(up), unit(cam_up)
    arm = sub(eye, target)
    if az:
        arm, cam_up = rotate(arm, up, az), rotate(cam_up, up, az)
    if el:
        if dot(cam_up, up) > -1e-6:  # the right way up: stop at Top and Bottom
            now = angles(add(target, arm), target, cam_up, front, up)[1]
            el = max(-90.0, min(90.0, now + el)) - now
        right = unit(cross(cam_up, arm))
        arm, cam_up = rotate(arm, right, -el), rotate(cam_up, right, -el)
    return add(target, arm), unit(cam_up)
