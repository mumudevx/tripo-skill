"""Everything join_head.py needs to make the head/body joint invisible. Imported, never run.

A joint shows for four separate reasons, and fixing one leaves the others visible:
  geometry  two edges that miss each other      -> lay_seam: both sides meet on one surface
  colour    two textures                        -> blend_colour: coarse to fine, by angle
  shading   two sets of normals                 -> blend_normals: one normal field for both
  leftovers skin or beard painted on the collar -> clean_collar
Colours are sRGB 0-1. Lengths come from the neck radius or the head height, never metres.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def chroma(c):
    return c / np.maximum(c.sum(-1, keepdims=True), 1e-3)


def saturation(c):
    return (c.max(-1) - c.min(-1)) / np.maximum(c.max(-1), 1e-3)


def skin_like(c, ref):
    """0..1: how much colour c is the skin `ref` (same hue, not black, not white)."""
    d = np.abs(chroma(c) - chroma(ref)).max(-1)
    lum = c.sum(-1) / max(float(ref.sum()), 1e-3)
    return (1 - ss(.05, .09, d)) * ss(.35, .55, lum) * (1 - ss(1.7, 2.1, lum))


BARY = np.array([(1/3, 1/3, 1/3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.45, .45, .1), (.45, .1, .45), (.1, .45, .45)])


def samples(o, px, faces):
    """Colours at 7 points inside each face: (n, 7, 3). A centre alone misreads mixed faces."""
    uv, h, w = o.data.uv_layers.active.data, *px.shape[:2]
    out = np.empty((len(faces), len(BARY), 3))
    for n, i in enumerate(faces):
        k = o.data.polygons[i].loop_indices
        q = BARY @ np.array([uv[k[0]].uv, uv[k[1]].uv, uv[k[len(k) - 1]].uv])
        out[n] = px[(q[:, 1] * h).astype(int) % h, (q[:, 0] * w).astype(int) % w, :3]
    return out


def texels(o, size, faces, pad=2.0):
    """Texels covered by `faces` (plus a margin for mipmaps): y, x, world position, face."""
    h, w = size
    o.data.calc_loop_triangles()
    want, uv, V = set(int(i) for i in faces), o.data.uv_layers.active.data, o.data.vertices
    Y, X, P, F = [], [], [], []
    for t in o.data.loop_triangles:
        if t.polygon_index not in want:
            continue
        U = np.array([uv[k].uv for k in t.loops]) * (w, h)
        e1, e2 = U[1] - U[0], U[2] - U[0]
        d = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(d) < 1e-9:
            continue
        a, b = np.floor(U.min(0) - pad).astype(int), np.ceil(U.max(0) + pad).astype(int)
        if (b - a).max() > max(h, w):
            continue
        x, y = np.meshgrid(np.arange(a[0], b[0]), np.arange(a[1], b[1]))
        qx, qy = x + .5 - U[0, 0], y + .5 - U[0, 1]
        w1, w2 = (qx * e2[1] - qy * e2[0]) / d, (e1[0] * qy - e1[1] * qx) / d
        longest = max(np.hypot(*e1), np.hypot(*e2), np.hypot(*(e2 - e1)))
        m = pad * longest / abs(d)                      # `pad` pixels in barycentric units
        ok = (w1 > -m) & (w2 > -m) & (w1 + w2 < 1 + m)
        C = np.array([V[k].co for k in t.vertices])
        w1, w2 = np.clip(w1[ok], 0, 1), np.clip(w2[ok], 0, 1)
        Y.append(y[ok] % h); X.append(x[ok] % w)
        P.append(C[0] + w1[:, None] * (C[1] - C[0]) + w2[:, None] * (C[2] - C[0]))
        F.append(np.full(int(ok.sum()), t.polygon_index))
    if not Y:
        return np.zeros(0, int), np.zeros(0, int), np.zeros((0, 3)), np.zeros(0, int)
    return np.concatenate(Y), np.concatenate(X), np.concatenate(P), np.concatenate(F)


def arrays(o):
    n = len(o.data.polygons)
    c, m, a = np.empty(n * 3), np.empty(n * 3), np.empty(n)
    o.data.polygons.foreach_get("center", c)
    o.data.polygons.foreach_get("normal", m)
    o.data.polygons.foreach_get("area", a)
    return c.reshape(-1, 3), m.reshape(-1, 3), a


def delete(o, faces):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[int(i)] for i in faces], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


# ---- before the cut: what the head model really contains -------------------------------

def strip_flange(head, px):
    """Delete the background-coloured skirt Tripo closes a head with: near-white, unsaturated
    faces connected to the bottom edge. Returns the number of faces removed."""
    C, _, _ = arrays(head)
    H = C[:, 2].max()
    low = np.nonzero(C[:, 2] < .30 * H)[0]
    if not len(low):
        return 0
    S = samples(head, px, low)
    white = low[((S.min(-1) > .86) & (saturation(S) < .06)).mean(1) >= .5]
    at = {}
    key = lambda v: tuple(round(x, 5) for x in head.data.vertices[v].co)
    for i in white:
        for v in head.data.polygons[i].vertices:
            at.setdefault(key(v), []).append(int(i))
    seen = {int(i) for i in white if C[i, 2] < .05 * H}
    todo = list(seen)
    while todo:
        for v in head.data.polygons[todo.pop()].vertices:
            for k in at[key(v)]:
                if k not in seen:
                    seen.add(k)
                    todo.append(k)
    if not seen or len(seen) > .5 * len(C):
        return 0
    delete(head, sorted(seen))
    return len(seen)


def face_skin(head, px):
    """The face's own skin colour: the more saturated half of the front between chin and brow."""
    C, N, _ = arrays(head)
    H = C[:, 2].max()
    f = np.nonzero((C[:, 2] > .35 * H) & (C[:, 2] < .75 * H) & (N[:, 1] < -.4))[0]
    if len(f) < 8:
        return None
    c = np.median(samples(head, px, f), axis=1)
    s = saturation(c)
    return np.median(c[s >= np.median(s)], axis=0)


def hair_faces(head, px, ref):
    """Mask of the faces that are not bare skin (beard, hair, scarf)."""
    n = len(head.data.polygons)
    return np.median(skin_like(samples(head, px, range(n)), ref), axis=1) < .5


def beard_bottom(head, hair):
    """Lowest height of a beard on the front of the neck, or None. A few stray faces do not count."""
    C, _, A = arrays(head)
    H = C[:, 2].max()
    mid = np.median(C[C[:, 2] < .4 * H][:, :2], axis=0)
    d = C[:, :2] - mid
    front = np.abs(np.arctan2(d[:, 0], -d[:, 1])) < math.radians(75)
    f = np.nonzero(hair & front & (C[:, 2] < .45 * H))[0]
    f = f[np.argsort(C[f, 2])]
    enough = np.nonzero(np.cumsum(A[f]) > .004 * H * H)[0]
    if not len(enough):
        return None
    V = head.data.vertices
    return min(V[v].co.z for i in f[enough[0]:enough[0] + 5] for v in head.data.polygons[i].vertices)


def old_beard(body, px, head, hpx, hair, tone, z0, z1, height):
    """The beard on the body model's own rough head: (lowest height or None, its faces). It often hangs
    lower than the new one and would stay behind as a second chin. z0..z1: where to look."""
    C, _, _ = arrays(head)
    f = np.nonzero(hair & (C[:, 2] < z1) & (C[:, 1] < np.median(C[:, 1])))[0]
    if len(f) < 8:
        return None, []
    beard = np.median(samples(head, hpx, f), axis=1)
    beard = np.median(beard, axis=0)
    # hue first, brightness second: a pale neck is still skin next to a white beard
    far = lambda c, ref: 2 * np.abs(chroma(c) - chroma(ref)).max(-1) + np.abs(c.mean(-1) - ref.mean()) / 2
    B, _, A = arrays(body)
    near = np.linalg.norm(B[:, :2] - C[f][:, :2].mean(0), axis=1) < .35 * height
    g = np.nonzero(near & (B[:, 2] > z0) & (B[:, 2] < z1))[0]
    if not len(g):
        return None, []
    c = np.median(samples(body, px, g), axis=1)
    g = g[(far(c, beard) < .6 * far(c, tone)) & (far(c, beard) < .22)]
    # only what hangs together with the beard higher up: a light shirt further down is not beard
    at, seen = {}, set()
    key = lambda v: tuple(round(x, 5) for x in body.data.vertices[v].co)
    for i in g:
        for v in body.data.polygons[i].vertices:
            at.setdefault(key(v), []).append(int(i))
    todo = [int(i) for i in g if B[i, 2] > z1 - .10 * height]
    seen.update(todo)
    while todo:
        for v in body.data.polygons[todo.pop()].vertices:
            for k in at[key(v)]:
                if k not in seen:
                    seen.add(k)
                    todo.append(k)
    if A[sorted(seen)].sum() < .004 * height * height:
        return None, []
    return min(body.data.vertices[v].co.z for i in seen for v in body.data.polygons[i].vertices), sorted(seen)


# ---- after the cut --------------------------------------------------------------------

def clean_collar(body, px, edge, height, head_bvh, head_col, gain, skin):
    """Above the cut the body is clothing only. Faces that are mostly old head go; on the ones
    that stay, painted skin or beard becomes the garment's colour. A face is judged by majority,
    so the collar keeps its outline instead of losing every mixed triangle.
    Returns (faces to delete, texels repainted)."""
    C, _, _ = arrays(body)
    under = np.nonzero((C[:, 2] > edge - .6 * height) & (C[:, 2] < edge))[0]
    above = np.nonzero(C[:, 2] > edge)[0]
    if not len(under) or not len(above):
        return [], 0
    S = samples(body, px, under).reshape(-1, 3)
    cloth = S[skin_like(S, skin) < .3]
    if len(cloth) < 30:
        return [], 0
    cloth = cloth[np.random.default_rng(0).choice(len(cloth), min(300, len(cloth)), replace=False)]

    def old(c, near, d):
        far = np.sort(np.abs(c[:, None] - cloth[None]).max(-1), axis=1)[:, 2]
        mine = np.minimum(np.abs(c - near).max(-1), np.abs(c - near * gain).max(-1))
        mine = np.minimum(mine, np.where(skin_like(c, skin) > .5, .02, 9))
        # right beside the head, smears that match nothing on the garment are old head too
        return (mine < far - .02) | ((far > .13) & (d < .15 * height))

    drop, paint, tone = [], [], {}
    for i, s in zip(above, samples(body, px, above)):
        _, _, k, d = head_bvh.find_nearest(Vector(C[i]))
        if d > .3 * height:
            continue
        o = old(s, head_col[k][None], d)
        if o.mean() > .5:
            drop.append(int(i))
        elif o.any():
            paint.append(int(i))
            tone[int(i)] = np.median(s[~o], axis=0)
    n = 0
    if paint:
        y, x, P, F = texels(body, px.shape[:2], paint)
        for i in paint:
            m = F == i
            _, _, k, d = head_bvh.find_nearest(Vector(C[i]))
            m = np.nonzero(m)[0][old(px[y[m], x[m], :3], head_col[k][None], d)]
            px[y[m], x[m], :3] = tone[i]
            n += len(m)
    return drop, n


def stray(body, px, z, edge, height, head_bvh, skin):
    """Body faces above the cut that are neither clothing nor against the new head: slivers of
    the old chin or beard. Above the cut the body may only be clothing, or lie on the head."""
    C, _, _ = arrays(body)
    under = np.nonzero((C[:, 2] > edge - .6 * height) & (C[:, 2] < z))[0]
    up = np.nonzero(C[:, 2] > z + 1e-5)[0]
    if not len(under) or not len(up):
        return []
    S = samples(body, px, under).reshape(-1, 3)
    cloth = S[skin_like(S, skin) < .3]
    if len(cloth) < 30:
        return []
    cloth = cloth[np.random.default_rng(1).choice(len(cloth), min(300, len(cloth)), replace=False)]
    out = []
    for i, s in zip(up, samples(body, px, up)):
        off = max(head_bvh.find_nearest(body.data.vertices[v].co)[3] for v in body.data.polygons[i].vertices)
        if .02 * height < off < .5 * height:
            far = np.sort(np.abs(s[:, None] - cloth[None]).max(-1), axis=1)[:, 2]
            if (far > .10).mean() > .5:
                out.append(int(i))
    return out


def lay_seam(body, mask, z, edge, height, head_bvh):
    """The body's strip above the cut goes just under the head's surface: at the cut both lie on
    the same surface, above it only the head shows, and the strip closes any hairline gap."""
    vs = {v for i in np.nonzero(mask)[0] for v in body.data.polygons[i].vertices}
    n = 0
    for v in vs:
        p = body.data.vertices[v].co
        if z + 1e-5 < p.z < edge + 1e-4:
            q, no, _, d = head_bvh.find_nearest(p)
            if d < .06 * height:
                t = (p.z - z) / (edge - z)
                flat = Vector((no.x, no.y, 0))
                flat = flat.normalized() if flat.length > .2 else no
                body.data.vertices[v].co = Vector((q.x, q.y, p.z)) - flat * (.010 * height * t)
                n += 1
    body.data.update()
    return n


def _by_angle(theta, val, wt, sigma, bins=180):
    """Smooth value per angle around the neck (circular Gaussian) and how well it is supported."""
    k = ((theta + math.pi) / (2 * math.pi) * bins).astype(int) % bins
    num = np.stack([np.bincount(k, wt * val[:, c], bins) for c in range(3)], 1)
    den = np.bincount(k, wt, bins)
    a = np.arange(bins) * 360 / bins
    g = np.exp(-.5 * (np.minimum(a, 360 - a) / sigma) ** 2)
    ker = np.stack([np.roll(g, i) for i in range(bins)])
    return (ker @ num) / np.maximum(ker @ den, 1e-9)[:, None], ker @ den


def blend_colour(body, bpx, head, hpx, z, axis, radius, ref, body_share=.6):
    """Make both textures agree along the cut, coarse to fine: a wide correction for tone, then
    narrower ones for blotches. Each is a gain per angle around the neck that fades away from
    the cut, applied to skin texels only. Returns the seam's colour step before and after."""
    side = []
    for o, px, sign in ((body, bpx, -1), (head, hpx, 1)):
        C, N, _ = arrays(o)
        out = ((C[:, :2] - axis) * N[:, :2]).sum(1) > 0
        near = out & (np.linalg.norm(C[:, :2] - axis, axis=1) < 2.2 * radius) & (np.abs(C[:, 2] - z) < 1.6 * radius)
        y, x, P, _ = texels(o, px.shape[:2], np.nonzero(near)[0])
        key = y * px.shape[1] + x
        # a texel also used far from the neck (mirrored or shared UVs) must not change
        fy, fx, _, _ = texels(o, px.shape[:2], np.nonzero(~near)[0], pad=0)
        keep = ~np.isin(key, np.unique(fy * px.shape[1] + fx))
        _, first = np.unique(key, return_index=True)
        pick = np.zeros(len(key), bool)
        pick[first] = True
        m = keep & pick
        y, x, P = y[m], x[m], P[m]
        d = np.maximum((P[:, 2] - z) * sign, 0)
        side.append(dict(px=px, y=y, x=x, d=d, on=(P[:, 2] - z) * sign > -.02 * radius,
                         th=np.arctan2(P[:, 0] - axis[0], -(P[:, 1] - axis[1]))))
    if min(len(s["y"]) for s in side) < 50:
        return None

    def rim(s, band, sigma):
        c = s["px"][s["y"], s["x"], :3]
        w = skin_like(c, ref) * s["on"] * (s["d"] < band)
        return _by_angle(s["th"], np.log(np.maximum(c, .02)), w, sigma)

    def step():
        (b, nb), (h, nh) = (rim(s, .10 * radius, 8) for s in side)
        ok = (nb > 5) & (nh > 5)
        return float(np.abs(np.exp(b[ok]) - np.exp(h[ok])).max(1).mean()) if ok.any() else None

    before = step()
    for sigma, band, reach in ((30, .30, 1.1), (12, .16, .6), (5, .08, .3)):
        (b, nb), (h, nh) = (rim(s, band * radius, sigma) for s in side)
        trust = np.minimum(ss(2, 30, nb), ss(2, 30, nh))[:, None]
        D = np.clip(h - b, -.5, .5) * trust
        for s, share in zip(side, (body_share, body_share - 1)):
            f = (s["th"] + math.pi) / (2 * math.pi) * len(D) - .5
            i = np.floor(f).astype(int)
            t = (f - i)[:, None]
            d = D[i % len(D)] * (1 - t) + D[(i + 1) % len(D)] * t
            c = s["px"][s["y"], s["x"], :3]
            w = skin_like(c, ref) * (1 - ss(0, reach * radius, s["d"]))
            s["px"][s["y"], s["x"], :3] = np.clip(c * np.exp(share * d * w[:, None]), 0, 1)
    return before, step()


def blend_normals(body, body_skin, head, z, axis, radius):
    """Both sides take their normals near the cut from one smooth field made of both surfaces."""
    reach, sigma = .55 * radius, .20 * radius
    src_p, src_n = [], []
    for o, use in ((body, body_skin), (head, np.ones(len(head.data.polygons), bool))):
        C, N, A = arrays(o)
        side = C[:, 2] <= z if o is body else C[:, 2] >= z
        m = use & side & (np.abs(C[:, 2] - z) < 1.3 * radius) & (((C[:, :2] - axis) * N[:, :2]).sum(1) > 0)
        src_p.append(C[m]); src_n.append(N[m] * A[m][:, None])
    if min(map(len, src_p)) < 3:
        return 0
    SP, SN, done = np.concatenate(src_p), np.concatenate(src_n), 0
    for o, use in ((body, body_skin), (head, np.ones(len(head.data.polygons), bool))):
        me = o.data
        cn = np.empty(len(me.loops) * 3)
        me.corner_normals.foreach_get("vector", cn)
        cn = cn.reshape(-1, 3)
        for i in np.nonzero(use)[0]:
            for k in me.polygons[i].loop_indices:
                p = np.array(me.vertices[me.loops[k].vertex_index].co)
                f = float(1 - ss(.15 * reach, reach, abs(p[2] - z)))
                if f <= 0:
                    continue
                g = np.exp(-.5 * ((SP - p) ** 2).sum(1) / sigma ** 2) @ SN
                q = np.linalg.norm(g)
                if q < 1e-12 or (g / q) @ cn[k] < .1:
                    continue
                m = cn[k] * (1 - f) + g / q * f
                cn[k] = m / np.linalg.norm(m)
                done += 1
        me.normals_split_custom_set([tuple(v) for v in cn])
        me.update()
    return done
