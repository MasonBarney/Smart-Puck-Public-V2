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
DIP_W, DIP_D, DIP_R = 11.0, 3.0, 28.0   # finger dip on top: width, depth, distance from the centre
KNURL_N = 90              # diamonds around the ring (about 2.3 mm apart): coarse enough for a 0.4 mm nozzle
KNURL_D = 0.9             # knurl depth; the diamond tips reach OD
SEG = 256

def knurl_band(z0, z1, r_in):
    """Solid band from r_in out to a diamond-knurled surface whose tips reach OD/2, between z0 and z1."""
    R, d = OD/2, KNURL_D
    nt = KNURL_N * 8
    pitch = 2*np.pi*R / KNURL_N                       # square diamonds: same pitch up the side as around it
    nz = max(8, int(round((z1 - z0) / pitch * 8)))
    th = np.linspace(0, 2*np.pi, nt, endpoint=False)
    zs = np.linspace(z0, z1, nz + 1)
    T, Z = np.meshgrid(th, zs)                        # (nz+1, nt)
    u = KNURL_N * T / (2*np.pi) + (Z - z0) / pitch
    v = KNURL_N * T / (2*np.pi) - (Z - z0) / pitch
    tri = lambda x: 1 - 2*np.abs(x - np.floor(x) - 0.5)   # 0 at the grooves, 1 midway
    r = R - d + d*np.minimum(tri(u), tri(v))
    outer = np.stack([r*np.cos(T), r*np.sin(T), Z], -1).reshape(-1, 3)
    ring = lambda z: np.stack([r_in*np.cos(th), r_in*np.sin(th), np.full(nt, z)], -1)
    verts = np.vstack([outer, ring(z0), ring(z1)])
    o = lambda i, j: i*nt + j % nt
    ib, it = (nz + 1)*nt, (nz + 1)*nt + nt
    f = []
    for i in range(nz):
        for j in range(nt):
            a, b, c, e = o(i, j), o(i, j+1), o(i+1, j+1), o(i+1, j)
            f += [(a, b, c), (a, c, e)]
    for j in range(nt):
        jn = (j + 1) % nt
        f += [(o(0, j), ib + j, ib + jn), (o(0, j), ib + jn, o(0, jn))]             # bottom
        f += [(o(nz, j), o(nz, jn), it + jn), (o(nz, j), it + jn, it + j)]         # top
        f += [(ib + j, it + j, it + jn), (ib + j, it + jn, ib + jn)]               # inner wall
    mesh = mf.Mesh(vert_properties=np.asarray(verts, np.float32), tri_verts=np.asarray(f, np.uint32))
    return mf.Manifold(mesh)

def cone(d0, d1, z0, z1):
    return mf.Manifold.cylinder(z1 - z0, d0/2, d1/2, SEG).translate((0, 0, z0))

def make_ring():
    c = CHAMFER
    base = OD - 2*KNURL_D                                  # knurl grooves; the chamfered edges stay smooth
    body = cone(base - 2*c, base, 0, c) + cone(base, base, c, HEIGHT - c) + cone(base, base - 2*c, HEIGHT - c, HEIGHT)
    body = body + knurl_band(c, HEIGHT - c, base/2 - 2)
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
