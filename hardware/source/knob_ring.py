"""
Printed replacement for the knob display's silver dial ring: wider, with a finger dip on top.
Slides over the same spot as the stock aluminium ring and keys onto it with four inside notches.
Needs: numpy, manifold3d.

    python knob_ring.py      -> ../stl/round/knob_ring.stl (print bottom down, no supports)

Axes: z = 0 is the ring's bottom (the side that faces the case), +z its top. All sizes in mm.
Stock ring (measured with calipers): 42.7 inside, 47.3 outside, 12.1 tall, with four notches
inside at 90 degrees, rising from the bottom: 1 deep, 1 wide, 3 tall.
"""
import os
import numpy as np
import manifold3d as mf

ID = 42.7                 # stock ring's inside diameter: the fit onto the knob
FIT = 0.15                # added to the inside diameter so a printed hole, which comes out small, still slides on
OD = 67.3                 # 10 mm walls
HEIGHT = 12.1
NOTCH = (1.0, 1.0, 3.0)   # depth into the wall, width, height from the bottom (stock ring)
NOTCH_FIT = 0.2           # extra on notch width, depth and height for printing
NOTCH_ANGLES = (0, 90, 180, 270)
CHAMFER = 0.8             # outside top and bottom edges
IN_CHAMFER = 0.4          # inside bottom edge, to help it start onto the knob
DIP_W, DIP_D, DIP_R = 9.5, 2.5, 26.6    # finger dip on top: width, depth, distance from the centre (fits inside the top face)
RIB_W, RIB_GAP, RIB_D = 2.0, 2.0, 1.0   # straight grip ribs up the outside: width, gap between, how far they stand out
SEG = 256

def cone(d0, d1, z0, z1):
    return mf.Manifold.cylinder(z1 - z0, d0/2, d1/2, SEG).translate((0, 0, z0))

def ribs(z0, z1, r_base):
    """Straight ribs, RIB_W wide, standing RIB_D proud of r_base (their faces reach OD/2), between z0 and z1."""
    n = int(round(2*np.pi*OD/2 / (RIB_W + RIB_GAP)))
    rib = mf.Manifold.cube((RIB_D + 1, RIB_W, z1 - z0)).translate((r_base - 1, -RIB_W/2, z0))
    rib = rib ^ cone(OD, OD, z0 - 1, z1 + 1)          # round the outer face onto the OD circle
    return sum((rib.rotate((0, 0, 360*k/n)) for k in range(n)), mf.Manifold()), n

def make_ring():
    c = CHAMFER
    base = OD - 2*RIB_D                                    # between the ribs; the chamfered edges stay smooth
    body = cone(base - 2*c, base, 0, c) + cone(base, base, c, HEIGHT - c) + cone(base, base - 2*c, HEIGHT - c, HEIGHT)
    body = body + ribs(c, HEIGHT - c, base/2)[0]
    bore = ID + FIT
    ring = body - cone(bore, bore, -1, HEIGHT + 1) - cone(bore + 2*IN_CHAMFER + 2, bore, -1, IN_CHAMFER)
    d, w, h = NOTCH[0] + NOTCH_FIT, NOTCH[1] + NOTCH_FIT, NOTCH[2] + NOTCH_FIT
    for a in NOTCH_ANGLES:
        slot = mf.Manifold.cube((d + 1, w, h + 1)).translate((bore/2 - 1, -w/2, -1))
        ring = ring - slot.rotate((0, 0, a))
    # finger dip: a sphere sunk into the top so its opening is DIP_W wide and DIP_D deep, set between two notches
    rs = (DIP_W**2/4 + DIP_D**2) / (2*DIP_D)
    a = np.radians(45)
    ball = mf.Manifold.sphere(rs, 96).translate((DIP_R*np.cos(a), DIP_R*np.sin(a), HEIGHT - DIP_D + rs))
    return ring - ball

def write_stl(path, m):
    mesh = m.to_mesh()
    v, t = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as f:
        f.write(b"knob_ring".ljust(80, b" "))
        f.write(np.uint32(len(t)).tobytes())
        f.write(rec.tobytes())

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stl", "round")
    os.makedirs(out, exist_ok=True)
    r = make_ring()
    wall = (OD - ID - FIT) / 2
    print(f"ring: {r.volume()/1000:.1f} cm3, {len(r.decompose())} piece(s), wall {wall:.2f} mm, "
          f"wall behind each notch {wall - NOTCH[0] - NOTCH_FIT:.2f} mm")
    write_stl(os.path.join(out, "knob_ring.stl"), r)
