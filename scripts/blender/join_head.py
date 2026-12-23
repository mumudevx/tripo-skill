"""Put a separately generated head on a full-body character (0 credits, run through bl.py).

    bl.py join_head.py -- --body <full character> --head <head + neck> --out-model <x.glb>
        [--neck 0..1] [--blend 0.6] [--yaw-body deg] [--yaw-head deg] [--max-rms 6] [--no-color]
        [--no-seam]

Both models come from the same reference (body multiview, head multiview). The full-body
model still has its own rough head: that head is the placement guide and is then removed.

  1. The new head is fitted onto the body's head: trimmed ICP with uniform scale from
     several start heights, scored both ways.
  2. The white skirt Tripo closes a head with is removed. The head is cut at its own bare neck:
     the narrowest slice, or just under the beard when a beard hangs lower (--neck overrides:
     0 = the end of the head model, 1 = its narrowest slice). A beard that covers the whole
     neck is not cut: only the skin under it is. Not at the body's narrowest slice: a collar
     that reaches the jaw hides the neck there and the cut would go through the chin.
  3. The lower neck is laid onto the body's neck skin, fading out over --blend neck radii.
  4. On the body the old head is deleted; below the chin only skin-coloured faces go, split
     on a clean line just above the cut. A collar, scarf or hood around the neck stays.
  5. The head's skin gets one gain per channel, so its neck matches the body's skin; hair keeps
     its own colour. Skin or beard painted on the collar becomes the garment's colour.
  6. The seam (neck_seam.py): one surface, one colour and one set of normals on both sides.

-> {"tris", "parts", "scale", "fit_rms_pct", "cut_z", "rim_gap_pct", "color_delta_before",
    "color_delta_after", "seam_step_before", "seam_step_after", "beard_z", "warnings", ...}; percentages are of the head height. Exit 2 when the
fit is worse than --max-rms: wrong yaw, or two different characters.
The parts stay separate objects with their own materials (`Body`, `Head`), so the head can be
bound 100% to the Head bone (references/rigging.md 6).
"""
import math
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import neck_seam as seam
import skill_io as sio

CHROMA = 0.06  # two colours this close (rgb / sum) are the same skin
SAME = 0.12    # rgb difference under which a body face is the same thing as the head beside it
GAIN = (0.7, 1.35)
NEAR = 0.045   # of the head height: body skin this close to the new head is the old head


def fail(msg, code):
    print(f"join_head: {msg}", file=sys.stderr)
    sys.exit(code)


def cfg(p):
    p.add_argument("--body", required=True)
    p.add_argument("--head", required=True)
    p.add_argument("--out-model", required=True)
    p.add_argument("--neck", type=float, default=None)
    p.add_argument("--blend", type=float, default=0.6)
    p.add_argument("--yaw-body", type=float, default=0.0)
    p.add_argument("--yaw-head", type=float, default=0.0)
    p.add_argument("--max-rms", type=float, default=6.0)
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--no-seam", action="store_true")


def load(path, name, yaw, keep=False):
    """Import one model as a single welded mesh object in world space, feet at z=0."""
    objs = [o for o in sio.load_model(path, keep=keep) if o.type == "MESH"]
    for o in objs:
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    if yaw:
        o.data.transform(Matrix.Rotation(math.radians(yaw), 4, "Z"))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(o.data)
    bm.free()
    P = coords(o)
    o.data.transform(Matrix.Translation((0, 0, -P[:, 2].min())))
    return o


def coords(o):
    P = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", P)
    return P.reshape(-1, 3)


def edges(o):
    E = np.empty(len(o.data.edges) * 2, int)
    o.data.edges.foreach_get("vertices", E)
    return E.reshape(-1, 2)


def slice_points(P, E, z):
    a, b = P[E[:, 0]], P[E[:, 1]]
    hit = (a[:, 2] - z) * (b[:, 2] - z) < 0
    a, b = a[hit], b[hit]
    t = (z - a[:, 2]) / (b[:, 2] - a[:, 2])
    return a + (b - a) * t[:, None]


def neck_z(o, lo, hi, n=60):
    """Height of the slice with the smallest x-width between two fractions of the height."""
    P, E = coords(o), edges(o)
    H = P[:, 2].max()
    best = None
    for f in np.linspace(lo, hi, n):
        s = slice_points(P, E, f * H)
        if len(s) < 8:
            continue
        w = np.ptp(s[:, 0]) + np.ptp(s[:, 1])
        if best is None or w < best[0]:
            best = (w, f * H)
    if best is None:
        fail("no neck slice found", 2)
    return best[1]


def similarity(A, B):
    """Umeyama: s, R, t with B ~ s R A + t."""
    ma, mb = A.mean(0), B.mean(0)
    U, S, Vt = np.linalg.svd((B - mb).T @ (A - ma) / len(A))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / ((A - ma) ** 2).sum(1).mean()
    return s, R, mb - s * R @ ma


def bvh_of(P, o):
    return BVHTree.FromPolygons([tuple(p) for p in P], [tuple(f.vertices) for f in o.data.polygons])


def distances(bvh, Q):
    hits = [bvh.find_nearest(Vector(p)) for p in Q]
    return np.array([h[0] for h in hits]), np.array([h[3] for h in hits])


def icp(src, bvh, s0, t0, iters):
    """Trimmed ICP with uniform scale from (s0, t0): s, R, t, rms."""
    s, R, t, rms = s0, np.eye(3), t0, None
    for _ in range(iters):
        cur = s * src @ R.T + t
        q, d = distances(bvh, cur)
        keep = d <= np.quantile(d, 0.8)
        new = float(np.sqrt((d[keep] ** 2).mean()))
        s, R, t = similarity(src[keep], q[keep])
        s = float(np.clip(s, 0.85 * s0, 1.15 * s0))
        t = q[keep].mean(0) - s * R @ src[keep].mean(0)
        if rms is not None and abs(rms - new) < 1e-6:
            break
        rms = new
    return s, R, t, new


def fit_head(head, hz, body):
    """Fit the head model (above its neck slice hz) onto the body's own head.

    Where the body's head starts is unknown (a collar can hide the neck), so several heights
    are tried and the error is measured both ways: head to body, and the body above the
    fitted neck to the head. One way alone prefers a head shrunk into the skull."""
    H, B = coords(head), coords(body)
    top = B[:, 2].max()
    h = H[H[:, 2] > hz]
    c = lambda q: np.array([*(q.min(0) + q.max(0))[:2] / 2, q[:, 2].max()])
    rng = np.random.default_rng(0)
    pick = lambda q, n: q[rng.choice(len(q), min(n, len(q)), replace=False)]
    body_bvh, head_bvh = bvh_of(B, body), bvh_of(H, head)
    few, best = pick(h, 500), None
    for f in np.linspace(0.45, 0.93, 17):
        b = B[B[:, 2] > f * top]
        if len(b) < 20:
            continue
        s0 = float((top - f * top) / np.ptp(h[:, 2]))
        try:
            s, R, t, _ = icp(few, body_bvh, s0, c(b) - s0 * c(h), 10)
        except (TypeError, np.linalg.LinAlgError):   # the shapes have nothing in common
            continue
        inv = lambda q: (q - t) @ R / s
        own = B[inv(B)[:, 2] > hz]
        if len(own) < 20:
            continue
        d1 = distances(body_bvh, s * few @ R.T + t)[1]
        d2 = distances(head_bvh, inv(pick(own, 500)))[1] * s
        # trimmed: hair strands, a bun or a collar differ between the two models
        e = (np.sort(d1)[: int(.85 * len(d1))].mean() + np.sort(d2)[: int(.85 * len(d2))].mean()) / s
        if best is None or e < best[0]:
            best = (e, s, R, t)
    if best is None:
        fail("the body model has no head to place the new one on", 2)
    _, s0, R, t = best
    s, R, t, rms = refine(pick(h, 3000), body_bvh, s0, R, t)
    M = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            M[i][j] = s * R[i, j]
        M[i][3] = t[i]
    head.data.transform(M)
    angle = math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2))))
    return s, rms, angle


def refine(src, bvh, s0, R0, t0):
    """ICP on more points, starting from the best candidate."""
    s, R, t, rms = icp(src @ R0.T, bvh, s0, t0, 40)
    return s, R @ R0, t, rms


def face_arrays(o):
    n = len(o.data.polygons)
    c, m = np.empty(n * 3), np.empty(n * 3)
    o.data.polygons.foreach_get("center", c)
    o.data.polygons.foreach_get("normal", m)
    return c.reshape(-1, 3), m.reshape(-1, 3)


def delete_faces(o, mask, neck, chin):
    """Delete masked faces, then the leftover islands of the old head: wholly
    above the neck cut, or centred above the chin."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(mask)[0]], context="FACES")
    seen, drop, comps = set(), [], []
    for f in bm.faces:
        if f in seen:
            continue
        stack, comp = [f], []
        seen.add(f)
        while stack:
            g = stack.pop()
            comp.append(g)
            for v in g.verts:
                for k in v.link_faces:
                    if k not in seen:
                        seen.add(k)
                        stack.append(k)
        comps.append(comp)
    comps.sort(key=len)
    for comp in comps[:-1]:
        if min(v.co.z for g in comp for v in g.verts) > neck or \
                np.mean([g.calc_center_median().z for g in comp]) > chin:
            drop += comp
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return len(drop)


def cut_below(o, z, keep=None):
    """Drop everything under z, except the faces in the mask `keep` (a beard hanging over the
    neck); returns the indices of the rim vertices."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    held = bm.faces.layers.int.new("held")
    bm.faces.ensure_lookup_table()
    for i in np.nonzero(keep)[0] if keep is not None else ():
        bm.faces[i][held] = 1
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6,
                           plane_co=(0, 0, z), plane_no=(0, 0, 1))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not f[held] and f.calc_center_median().z < z], context="FACES")
    bm.faces.layers.int.remove(held)
    bm.verts.index_update()
    rim = sorted({v.index for e in bm.edges if e.is_boundary for v in e.verts if abs(v.co.z - z) < 1e-5})
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return rim


def base_image(o):
    mat = o.active_material
    if not mat or not mat.use_nodes:
        return None
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b and b.inputs["Base Color"].links:
        n = b.inputs["Base Color"].links[0].from_node
        if n.type == "TEX_IMAGE":
            return n.image
    return next((n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)


def pixels(img):
    px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(img.size[1], img.size[0], 4)


def face_colors(o, faces):
    """Base colour (sRGB 0-1) at the centre of each of `faces`, or None."""
    img = base_image(o)
    if img is None or not len(faces) or not o.data.uv_layers:
        return None
    px, uv = pixels(img), o.data.uv_layers.active.data
    h, w = px.shape[:2]
    got = []
    for i in faces:
        q = np.mean([uv[k].uv for k in o.data.polygons[i].loop_indices], axis=0)
        got.append(px[int(q[1] * h) % h, int(q[0] * w) % w, :3])
    return np.array(got)


def chroma(c):
    return c / np.maximum(c.sum(-1, keepdims=True), 1e-3)


def split_faces(o, mask, z):
    """Bisect only the masked faces at z, so deleting above it leaves a straight edge."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    fs = [bm.faces[i] for i in np.nonzero(mask)[0]]
    geom = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(0, 0, z), plane_no=(0, 0, 1))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def patches(o, use):
    """Label the faces in `use` by connected patch (faces that share a position); -1 elsewhere."""
    at, parent = {}, list(range(len(o.data.polygons)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in np.nonzero(use)[0]:
        for v in o.data.polygons[i].vertices:
            k = tuple(round(x, 5) for x in o.data.vertices[v].co)
            parent[root(int(i))] = root(at.setdefault(k, int(i)))
    return np.array([root(i) if use[i] else -1 for i in range(len(parent))])


def drop_specks(o, mask, high):
    """Unmask patches that never reach `high` and sit in a larger piece: spots on a collar."""
    spot, piece = patches(o, mask), patches(o, np.ones(len(mask), bool))
    for k in set(spot[mask]):
        here = spot == k
        if not (here & high).any() and here.sum() < 0.5 * (piece == piece[here][0]).sum():
            mask = mask & ~here
    return mask


def run(a):
    warnings = []
    body = load(a.body, "Body", a.yaw_body)
    head = load(a.head, "Head", a.yaw_head, keep=True)
    himg, bimg = base_image(head), base_image(body)
    hpx, bpx = (None if i is None else pixels(i) for i in (himg, bimg))
    textured = hpx is not None and bpx is not None and bool(head.data.uv_layers) and bool(body.data.uv_layers)
    flange, hair, beard, tone = 0, None, None, None
    if textured:
        flange = seam.strip_flange(head, hpx)
        if flange:
            head.data.transform(Matrix.Translation((0, 0, -coords(head)[:, 2].min())))
        tone = seam.face_skin(head, hpx)
        if tone is not None:
            hair = seam.hair_faces(head, hpx, tone)
            beard = seam.beard_bottom(head, hair)
    hz = neck_z(head, 0.14, 0.45)  # lower slices only catch a slanted neck end
    top = float(coords(body)[:, 2].max())
    scale, rms, angle = fit_head(head, hz, body)
    H = coords(head)
    low, high = float(H[:, 2].min()), float(H[:, 2].max())
    narrow = low + hz * scale
    height = high - narrow
    rms_pct = 100 * rms / height
    if rms_pct > a.max_rms:
        fail(f"head does not fit the body's head (rms {rms_pct:.1f}% of the head height, limit "
             f"{a.max_rms}); check --yaw-head/--yaw-body and that both show one character", 2)
    if angle > 12:
        warnings.append(f"the fit turned the head by {angle:.0f} degrees: check the front")
    z = low + (narrow - low) * (1.0 if a.neck is None else a.neck)
    hold = None
    if beard is not None:
        beard = low + beard * scale
        if a.neck is None and beard - 0.012 * height < z:
            if beard - 0.012 * height > low + 0.05 * height:
                z = beard - 0.012 * height
            else:                                # the beard covers the neck: cut the skin only
                C, _, _ = seam.arrays(head)
                hold = hair & (C[:, 1] < np.median(C[:, 1]))
                warnings.append("the beard covers the whole neck: it was kept below the cut, look at it")
        elif beard < z:
            warnings.append(f"--neck cuts through the beard, which ends at {beard / top:.4f} of the height")
    # the body's own rough beard can hang lower than the new one
    look = (low - 0.1 * height, narrow + 0.25 * height, height)
    if beard is not None and a.neck is None:
        old, _ = seam.old_beard(body, bpx, head, hpx, hair, tone, *look)
        if old is not None and hold is None:
            z = min(z, max(old - 0.004 * height, low + 0.03 * height))
    chin = narrow + 0.22 * height
    edge = z + 0.012 * height
    bpy.context.view_layer.update()
    full_head = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())
    near = NEAR * height
    HC, _ = face_arrays(head)
    band = 0.12 * height
    ch = face_colors(head, np.nonzero(abs(HC[:, 2] - z) < band)[0])
    ch = None if ch is None else np.median(ch, axis=0)

    head_col = face_colors(head, range(len(HC)))

    def old_head(ref):
        """Masks on the current body faces: (old head and neck, skin) and their colours."""
        C, N = face_arrays(body)
        close, inside = np.zeros(len(C), bool), np.zeros(len(C), bool)
        idx = np.nonzero(C[:, 2] > low - near)[0]
        there, dist = np.zeros(len(C), int), np.zeros(len(C))
        for i in idx:
            co, no, k, d = full_head.find_nearest(Vector(C[i]))
            there[i], dist[i] = k, d
            close[i] = d < near and no.dot(Vector(N[i])) > 0.3
            inside[i] = (Vector(C[i]) - co).dot(no) < 0
        col = np.zeros((len(C), 3))
        got = face_colors(body, idx)
        if got is None or ref is None:
            skin = close | inside
        else:
            col[idx] = got
            skin = np.zeros(len(C), bool)
            skin[idx] = np.abs(chroma(got) - chroma(ref)).max(1) < CHROMA
        # hair, ears, hats: coloured like the piece of the new head they lie next to
        alike = np.zeros(len(C), bool)
        if got is not None and head_col is not None:
            gain = 1.0 if ch is None else np.clip(ref / np.maximum(ch, 1e-3), *GAIN)
            mate = head_col[there[idx]]          # hair is compared ungained too: only skin gets the gain
            alike[idx] = np.minimum(np.abs(got - mate * gain).max(1), np.abs(got - mate).max(1)) < SAME
            alike &= (dist < 0.3 * height) & (C[:, 2] > edge)
        return C, (close | inside | (C[:, 2] > chin + 0.5 * height)), skin & (close | inside), col, alike

    # 5. the body's own skin colour at the neck: the faces closest to the head's skin colour
    C, _, skin, col, _ = old_head(ch)
    pick = np.nonzero(skin & (abs(C[:, 2] - z) < 1.5 * band))[0]
    cb = np.median(col[pick], axis=0) if len(pick) and ch is not None else None
    if cb is not None:
        C, _, skin, col, _ = old_head(cb)
    if not skin.any():
        fail("no neck skin found on the body near the head: is the neck covered?", 2)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(~skin)[0]], context="FACES")
    old_skin = BVHTree.FromBMesh(bm)
    bm.free()

    # 2. and 3. cut the head, lay its lower neck on the body's skin
    beard_v = set()
    if hold is not None:
        beard_v = {tuple(round(x, 5) for x in head.data.vertices[v].co) for i in np.nonzero(hold)[0] for v in head.data.polygons[i].vertices}
    rim = cut_below(head, z, hold)
    if len(rim) < 6:
        fail("the head model has no closed neck at the cut; pass another --neck", 2)
    H = coords(head)
    axis = H[rim][:, :2].mean(0)
    radius = float(np.ptp(H[rim][:, :2], 0).mean() / 2)
    reach = a.blend * radius
    gaps = []
    for i in np.nonzero(H[:, 2] < z + reach)[0]:
        if beard_v and tuple(round(x, 5) for x in H[i]) in beard_v:
            continue
        co, no, _, d = old_skin.find_nearest(Vector(H[i]))
        if d > 2.5 * near or no.dot(Vector((*(H[i, :2] - axis), 0))) < 0:
            continue             # a collar or nothing there: keep the head's own shape
        f = 1 - (H[i, 2] - z) / reach
        f = f * f * (3 - 2 * f)
        if f > 0.999:
            gaps.append(d)
        H[i] += f * (np.array(co) - H[i])
    head.data.vertices.foreach_set("co", H.ravel())
    head.data.update()

    split_faces(body, skin, z)
    _, _, skin, _, _ = old_head(cb)
    split_faces(body, skin, edge)
    C, part, skin, _, alike = old_head(cb)
    mask = (skin & (C[:, 2] > edge)) | alike | (part & (C[:, 2] > chin))
    if hair is not None and beard is not None and not a.no_seam:
        # found while it is still one piece: a rest of it alone looks like a pale collar
        _, old = seam.old_beard(body, bpx, head, hpx, seam.hair_faces(head, hpx, tone), tone, *look)
        old = np.array(old, int)
        mask[old[C[old, 2] > edge]] = True
    islands = delete_faces(body, drop_specks(body, mask, C[:, 2] > chin), narrow, chin)

    before = after = None
    gain = np.ones(3)
    if cb is not None and ch is not None:
        before = after = float(np.abs(cb - ch).max())
        if not a.no_color:
            gain = np.clip(cb / np.maximum(ch, 1e-3), *GAIN)
            w = seam.ss(.12, .26, seam.saturation(hpx[..., :3]))[..., None]   # grey hair stays grey
            hpx[..., :3] = np.clip(hpx[..., :3] * (1 + (gain - 1) * w), 0, 1)
            after = float(np.abs(cb - np.clip(ch * gain, 0, 1)).max())
    else:
        warnings.append("no base colour to compare at the neck")

    # 6. one surface, one colour, one set of normals
    step, painted = None, 0
    if textured and cb is not None and not a.no_seam:
        bpy.context.view_layer.update()
        new_head = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())
        now = face_colors(head, range(len(head.data.polygons)))
        drop, painted = seam.clean_collar(body, bpx, edge, height, new_head, now / np.maximum(gain, 1e-3), gain, cb)
        if drop:
            seam.delete(body, drop)
        C, part, skin, _, _ = old_head(cb)
        skin &= C[:, 2] < edge + 1e-4
        # everything of the old head goes under the new one, its painted beard too, not only skin
        seam.lay_seam(body, skin | (part & (C[:, 2] < edge + 1e-4)), z, edge, height, new_head)
        odd = seam.stray(body, bpx, z, edge, height, new_head, cb)
        if odd:
            seam.delete(body, odd)
            skin = np.delete(skin, odd)
        if not a.no_color:
            step = seam.blend_colour(body, bpx, head, hpx, z, axis, radius, cb)
        seam.blend_normals(body, skin, head, z, axis, radius)
    for img, px in ((himg, hpx), (bimg, bpx)):
        if img is not None:
            img.pixels.foreach_set(px.ravel())
            img.update()
            img.pack()
    if after is not None and after > 0.06:
        warnings.append(f"skin colours still differ by {after:.2f} at the seam")
    if step and step[1] is not None and step[1] > 0.03:
        warnings.append(f"a colour step of {step[1]:.3f} is left along the cut: look at it")
    if not gaps:
        warnings.append("the neck rim never reached the body's skin: it ends inside clothing")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=a.out_model, export_format="GLB", use_selection=True)
    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (body, head)}
    r = lambda v, n=3: None if v is None else round(v, n)
    return {"out_model": a.out_model, "tris": sum(tris.values()), "parts": tris, "scale": r(scale, 4),
            "fit_rms_pct": r(rms_pct, 2), "fit_angle_deg": r(angle, 1), "cut_z": r(z / top, 4),
            "rim_gap_pct": r(100 * max(gaps) / height, 2) if gaps else None, "leftover_faces": islands,
            "color_delta_before": r(before), "color_delta_after": r(after),
            "seam_step_before": r(step and step[0]), "seam_step_after": r(step and step[1]),
            "beard_z": r(None if beard is None else beard / top, 4), "skirt_faces": flange, "collar_texels": painted, "warnings": warnings}


if __name__ == "__main__":
    sio.main(run, cfg)
