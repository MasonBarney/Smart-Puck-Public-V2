"""
Round Smart Puck case: 103450 LiPo + TP4056 USB-C charger + MT3608 5 V booster + SS12D10 slide switch.
Reuses the knob pocket (size, depth, tilt, cord opening) from shell_model.py. Needs: numpy, manifold3d.

    python round_model.py      -> ../stl/round/round_tub.stl, round_lid.stl, and a fit check on stdout

Axes: +y is the back (USB-C), -y the front, z = 0 the desk. All sizes in mm.
MEASURE YOUR PARTS and edit the "parts" block before printing: board sizes vary between sellers.
"""
import os
import numpy as np
import manifold3d as mf
from shell_model import (cyl, write_stl, POCKET_D, POCKET_DEPTH, KNOB_D, KNOB_H, KNOB_INSERT)

TILT_DEG = 17.5                     # top face (and knob) leans toward the user; the original case uses 7.5
CORD_NOTCH_W = 16.0                 # gap in the lip at the back for the knob's USB plug and cord
SEAT_LIP = 1.5                      # the knob rests on a ring this wide; the middle is open so it can be pushed out from inside

# ---------------- parts (measure these) ----------------
BAT = (53.0, 35.0, 11.0)            # 103450 LiPo; 50 nominal, protected cells often run 51-52
TP = (27.0, 17.6, 1.0)              # TP4056 USB-C board: length (USB end to pad end), width, PCB thickness
TP_USB_H = 3.0                      # height of the USB-C connector on top of the PCB
                                    # ruler-measured 28 x 17 x 4 mm overall; sized up ~0.5 mm for ruler error; PCB/connector split assumed
MT = (36.5, 16.1, 1.6)              # MT3608 board: length, width, PCB thickness (ruler-measured 37 x 17, sized up)
MT_H = 8.0                          # tallest part including the PCB: measured 7 mm, plus ~1 mm for the trimmer screw
SW = (13.0, 6.8, 6.8)               # SS12D10 slide switch body: length, height (across the slider), depth behind the wall
SW_KNOB = (4.0, 3.6, 5.0)           # its slider: width, height, how far it sticks out of the body
SW_TRAVEL = 4.0                     # how far the slider moves
SW_PINS = 4.0                       # pins behind the body

# ---------------- case ----------------
R_IN, WALL = 45.2, 2.4
R = R_IN + WALL                     # 95.2 mm across
H, SPLIT, FLOOR = 41.0, 13.0, 2.0   # height at the centre (raised 2.5 mm for the steeper tilt), tub/lid joint, tub floor
R_TOP, CURVE_Z, FILLET = 41.5, 16.0, 4.0   # the lid curves in from R at CURVE_Z to R_TOP at the top
LID_REC = 15.0                      # underside of the lid inside the case (wire space over the boards)
CLEAR = 0.4                         # gap around the battery and boards
FENCE = 1.2                         # locating walls
BOARD_Z = FLOOR + 1.2               # boards ride above the floor so solder joints clear

# layout, from a packing search
BAT_C = (-10.1, -6.1)
MT_C = (27.2, -6.3)                 # long side runs front to back
SW_ANG = 45.8                       # switch direction, degrees from +x
POSTS, POST_R, POST_D = (68.8, 155.5, 266.6), 41.8, 9.5
SCREW_L = 12.0                      # M3 x 12 from below, threading straight into the lid (no heat-set inserts)
SCREW_D, HEAD_D, HEAD_DEPTH, PILOT_D, PILOT_DEPTH = 3.4, 6.2, 8.5, 2.5, 9.0   # deep counterbore so 7.5 mm of thread bites the lid

SW_WALL = 1.2                       # wall left in front of the switch, thin so the slider sticks out
SW_Z = 10.9                         # slider centre; the slot is open at the top and the lid closes it
USB_W, USB_H = 10.0, 4.8          # taller than the plug so a guessed connector height still lines up
USB_Z = BOARD_Z + TP[2] + TP_USB_H/2
USB_REC = (13.0, 7.4)               # outside recess for the cable's plug body
TP_FACE = np.sqrt(R**2 - (USB_REC[0]/2)**2) - 2.6   # inner flat the board's front edge butts against
FEET = tuple((33, 37 + 90*k) for k in range(4))   # evenly spaced, clear of the screw heads and vents
FOOT_D = 10.0

def box(x0, x1, y0, y1, z0, z1):
    return mf.Manifold.cube((x1-x0, y1-y0, z1-z0)).translate((x0, y0, z0))

def polar(r, a):
    return r*np.cos(np.radians(a)), r*np.sin(np.radians(a))

def seat(m):
    return m.rotate((TILT_DEG, 0, 0)).translate((0, 0, H))

def body():
    """Puck profile, revolved, then sheared so the top face leans toward the user."""
    zs = np.linspace(CURVE_Z, H - FILLET, 24)
    curve = [(R - (R - R_TOP)*((z - CURVE_Z)/(H - CURVE_Z))**2, z) for z in zs]
    r0 = curve[-1][0]
    fil = [(r0 - FILLET*(1 - np.cos(a)), H - FILLET + FILLET*np.sin(a)) for a in np.linspace(0, np.pi/2, 12)[1:]]
    prof = [(0, 0), (R - 0.8, 0), (R, 0.8)] + curve + fil + [(0, H)]
    b = mf.Manifold.revolve(mf.CrossSection([prof]), 192)
    k = np.tan(np.radians(TILT_DEG))
    def f(v):
        v = np.array(v, copy=True); v[:, 2] += k*v[:, 1]*v[:, 2]/H; return v
    return b.warp_batch(f)

def switch_tools():
    """(cut from the tub, holder added to the tub, cut from the lid), in place, plus the outside flat's radius."""
    flat = np.sqrt(R**2 - 10.0**2)                       # 20 mm wide flat on the outside
    face = flat - SW_WALL                                # the switch body sits against this
    hl = SW[0]/2 + .2
    slot = SW_KNOB[0] + SW_TRAVEL + 1.0
    cut = box(flat, R + 5, -10, 10, SW_Z - 6, SPLIT + 1)
    cut += box(face - 3, R + 5, -slot/2, slot/2, SW_Z - SW_KNOB[1]/2 - .3, SPLIT + 1)
    room = box(face - 5, face, -hl, hl, SW_Z - SW[1]/2, LID_REC)
    z0, back = SW_Z - SW[1]/2, face - SW[2] - .4
    hold = box(back - FENCE, face + .3, -hl - FENCE, hl + FENCE, FLOOR - .01, z0)       # shelf
    hold += box(back - FENCE, back, -hl - FENCE, hl + FENCE, FLOOR - .01, SW_Z - 1.2)  # stop, below the pins
    for a, b in ((-hl - FENCE, -hl), (hl, hl + FENCE)):
        hold += box(back - FENCE, face + .3, a, b, FLOOR - .01, SPLIT)
    return [t.rotate((0, 0, SW_ANG)) for t in (cut + room, hold, room)], flat

def fence(cx, cy, lx, ly, z1, arm):
    """Four L-shaped corners around an lx x ly part."""
    a, b = lx/2 + CLEAR, ly/2 + CLEAR
    ring = box(-a-FENCE, a+FENCE, -b-FENCE, b+FENCE, FLOOR-.01, z1) - box(-a, a, -b, b, 0, z1+1)
    ring = ring - box(-a+arm, a-arm, -99, 99, 0, 99) - box(-99, 99, -b+arm, b-arm, 0, 99)
    return ring.translate((cx, cy, 0))

def make_tub():
    b = body()
    inner = cyl(2*R_IN, FLOOR, SPLIT + 1)
    tub = b ^ cyl(2*R + 10, -1, SPLIT)
    tub = tub - inner
    add = mf.Manifold()
    # battery: low ribs under it, corners around it
    for x in np.linspace(-BAT[0]/2 + 4, BAT[0]/2 - 4, 5):
        add += box(x-.8, x+.8, -BAT[1]/2, BAT[1]/2, FLOOR-.01, FLOOR+1).translate((*BAT_C, 0))
    add += fence(*BAT_C, BAT[0], BAT[1], 8.0, 7.0)
    # MT3608: corners, plus ledges under the middle of its long edges (pads are at the ends)
    add += fence(*MT_C, MT[1], MT[0], BOARD_Z + 3.0, 4.0)
    for s in (-1, 1):
        x = s*(MT[1]/2 - .4)
        add += box(x-.8, x+.8, -8, 8, FLOOR-.01, BOARD_Z).translate((*MT_C, 0))
    # TP4056: side walls with ledges, and a stop behind it that takes the push of plugging in
    yb = TP_FACE - TP[0]
    for s in (-1, 1):
        w0, w1 = sorted((s*(TP[1]/2 + CLEAR/2), s*(TP[1]/2 + CLEAR/2 + FENCE)))
        add += box(w0, w1, yb + 6, TP_FACE - 4, FLOOR-.01, BOARD_Z + 3.0)
        l0, l1 = sorted((s*(TP[1]/2 - 1.2), s*(TP[1]/2 + CLEAR)))
        add += box(l0, l1, yb + 6, TP_FACE - 4, FLOOR-.01, BOARD_Z)
    add += box(-2.5, 2.5, yb - CLEAR - 2.0, yb - CLEAR, FLOOR-.01, BOARD_Z + 3.0)
    for a in POSTS:
        add += cyl(POST_D, FLOOR-.01, SPLIT, *polar(POST_R, a))
    (sw_cut, sw_hold, _), _f = switch_tools()
    tub = tub + ((add + sw_hold) ^ cyl(2*R_IN + .5, 0, SPLIT))
    # USB-C: flat for the board edge, slot, outside recess
    tub = tub - box(-TP[1]/2 - .6, TP[1]/2 + .6, TP_FACE - 5, TP_FACE, BOARD_Z, SPLIT + 1)
    tub = tub - box(-USB_W/2, USB_W/2, TP_FACE - 1, R + 5, USB_Z - USB_H/2, USB_Z + USB_H/2)
    tub = tub - box(-USB_REC[0]/2, USB_REC[0]/2, R_IN + 1.0, R + 5, USB_Z - USB_REC[1]/2, USB_Z + USB_REC[1]/2)
    # floor vents under the charger, which runs warm
    for x in (-5, -1.7, 1.7, 5):
        tub = tub - box(x-.9, x+.9, yb + 7, yb + 21, -1, FLOOR + .5)
    tub = tub - sw_cut
    for a in POSTS:
        x, y = polar(POST_R, a)
        tub = tub - cyl(SCREW_D, -1, SPLIT + 1, x, y) - cyl(HEAD_D, -1, HEAD_DEPTH, x, y)
    for r, a in FEET:
        tub = tub - cyl(FOOT_D, -1, 0.8, *polar(r, a))
    return tub

def make_lid():
    lid = body() ^ cyl(2*R + 10, SPLIT, 99)
    pr = POCKET_D/2
    lid = lid - seat(cyl(POCKET_D, -POCKET_DEPTH, 20))
    # the knob's power plug sits at the back of its base: a notch through the lip there lets the cord drop
    lid = lid - seat(box(-CORD_NOTCH_W/2, CORD_NOTCH_W/2, 0, pr + 1, -POCKET_DEPTH - 40, 0))
    lid = lid - seat(cyl(POCKET_D - 2*SEAT_LIP, -POCKET_DEPTH - 40, 0))   # open floor, lip ring left
    rec = cyl(2*R_IN, SPLIT - 1, LID_REC)
    for a in POSTS:
        rec = rec - cyl(POST_D, 0, 99, *polar(POST_R, a))
    lid = lid - rec - switch_tools()[0][2]
    for a in POSTS:
        lid = lid - cyl(PILOT_D, SPLIT - 1, SPLIT + PILOT_DEPTH, *polar(POST_R, a))
    return lid

def standins():
    """Simple solids for the real parts, for the fit check and the renders."""
    yb = TP_FACE - TP[0]
    _t, flat = switch_tools()
    c = lambda l, w, h, x, y, z: mf.Manifold.cube((l, w, h), True).translate((x, y, z + h/2))
    f = flat - SW_WALL - .02
    sw = box(f - SW[2], f, -SW[0]/2, SW[0]/2, SW_Z - SW[1]/2 + .02, SW_Z + SW[1]/2)
    sw += box(f - SW[2] - SW_PINS, f - SW[2] + .1, -5.2, 5.2, SW_Z - .5, SW_Z + .5)
    ends = [box(f - .1, f + SW_KNOB[2], o - SW_KNOB[0]/2, o + SW_KNOB[0]/2, SW_Z - SW_KNOB[1]/2, SW_Z + SW_KNOB[1]/2) for o in (-SW_TRAVEL/2, SW_TRAVEL/2)]
    travel = mf.Manifold.batch_hull(ends)                # everywhere the slider can be, for the fit check
    return {
        "battery": c(*BAT, *BAT_C, FLOOR + 1.02),
        "TP4056": box(-TP[1]/2, TP[1]/2, yb + .02, TP_FACE - .02, BOARD_Z + .02, BOARD_Z + TP[2])
                  + box(-4.5, 4.5, TP_FACE - 6.3, TP_FACE + 1.0, BOARD_Z + TP[2] - .01, BOARD_Z + TP[2] + TP_USB_H),
        "MT3608": c(MT[1], MT[0], MT[2], *MT_C, BOARD_Z + .02) + c(MT[1] - 3, MT[0] - 8, MT_H, *MT_C, BOARD_Z + .03),
        "switch": (sw + travel).rotate((0, 0, SW_ANG)),
        "knob": seat(cyl(POCKET_D - .02, -POCKET_DEPTH + .02, 0) + cyl(KNOB_D, .02, KNOB_H - KNOB_INSERT)),
        "screws": sum((cyl(3, HEAD_DEPTH, HEAD_DEPTH + SCREW_L, *polar(POST_R, a)) + cyl(5.5, HEAD_DEPTH - 3, HEAD_DEPTH, *polar(POST_R, a)) for a in POSTS), mf.Manifold()),
    }

def check(tub, lid):
    ok = True
    parts = standins()
    names = list(parts)
    for n, m in (("tub", tub), ("lid", lid)):
        k = len(m.decompose()); ok &= k == 1
        print(f"{n}: {m.volume()/1000:.1f} cm3, {k} piece(s)")
    for i, a in enumerate(names):
        for n, m in (("tub", tub), ("lid", lid)):
            v = (parts[a] ^ m).volume()
            if a == "screws" and n == "lid":
                continue                                 # screws are meant to bite the lid
            if v > 0.05:
                ok = False; print(f"  CLASH {a} / {n}: {v:.2f} mm3")
        for b in names[i+1:]:
            g = parts[a].min_gap(parts[b], 30)
            if g < 1.0 or {a, b} <= {"battery", "TP4056", "MT3608", "switch"}:
                print(f"  gap {a} - {b}: {g:.1f} mm"); ok &= g > 0.5
    v = (tub ^ lid).volume(); ok &= v < 0.05
    print("tub/lid overlap %.3f mm3" % v)
    print("FIT CHECK", "PASSED" if ok else "FAILED")
    return ok

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stl", "round")
    os.makedirs(out, exist_ok=True)
    tub, lid = make_tub(), make_lid()
    ok = check(tub, lid)
    write_stl(os.path.join(out, "round_tub.stl"), tub)                       # floor down
    write_stl(os.path.join(out, "round_lid.stl"), lid.translate((0, 0, -SPLIT)))   # joint face down
    raise SystemExit(0 if ok else 1)
