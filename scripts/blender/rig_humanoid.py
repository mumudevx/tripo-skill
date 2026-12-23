"""Rig a standing A- or T-pose person and give it simple clips (0 credits, run through bl.py).

    bl.py rig_humanoid.py -- --model <x.glb> --out-model <rigged.glb>
        [--clips idle,walk,run,wave] [--yaw deg] [--joints <joints.json>] [--arm-gap deg]

For characters joined in Blender (`join_head.py`, or canvas parts placed by hand) and for one
piece. The model faces -Y and stands on z = 0 (turn it with --yaw). Several mesh objects are
fine and stay separate; the one with "head" in its name is bound rigidly to the Head bone.

  1. Joints come from the front silhouette: armpits, fingertips, crotch, narrowest neck, feet.
     --joints replaces any of them: {"LeftArm": [x, y, z], ...} in units of the body height,
     names as in "joints" of the result; the right side is mirrored from the left if left out.
  2. Weights: all parts are fused into one filled volume, Blender's bone heat weights that copy,
     and every part reads its weights from the nearest point on it. So a jacket, the shirt
     under it and the arm inside its sleeve move together.
  3. Clips are computed, not captured: feet by two-bone IK, planted without sliding. In place.

Bones have Mixamo names (no fingers). Looping clips end in `-loop` for Godot.
-> {"tris", "bones", "joints", "max_influences", "head_off_pct", "unweighted", "clips":
    {name: {"frames", "slide_pct", "sink_pct"}}, "warnings"}; percentages are of the height.
"""
import json
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

import skill_io as sio

FPS = 24
P = "mixamorig:"
CHAIN = [  # bone, parent, head joint, tail joint
    ("Hips", None, "Hips", "Spine"), ("Spine", "Hips", "Spine", "Spine1"),
    ("Spine1", "Spine", "Spine1", "Spine2"), ("Spine2", "Spine1", "Spine2", "Neck"),
    ("Neck", "Spine2", "Neck", "Head"), ("Head", "Neck", "Head", "HeadTop")]
for _s in ("Left", "Right"):
    CHAIN += [(_s + "Shoulder", "Spine2", _s + "Shoulder", _s + "Arm"),
              (_s + "Arm", _s + "Shoulder", _s + "Arm", _s + "ForeArm"),
              (_s + "ForeArm", _s + "Arm", _s + "ForeArm", _s + "Hand"),
              (_s + "Hand", _s + "ForeArm", _s + "Hand", _s + "HandTip"),
              (_s + "UpLeg", "Hips", _s + "UpLeg", _s + "Leg"),
              (_s + "Leg", _s + "UpLeg", _s + "Leg", _s + "Foot"),
              (_s + "Foot", _s + "Leg", _s + "Foot", _s + "ToeBase"),
              (_s + "ToeBase", _s + "Foot", _s + "ToeBase", _s + "ToeTip")]
PARENT = {b: p for b, p, _, _ in CHAIN}
CLIPS = {"idle": ("idle-loop", 72), "walk": ("walk-loop", 26), "run": ("run-loop", 16), "wave": ("wave", 60)}


def cfg(p):
    p.add_argument("--model", required=True)
    p.add_argument("--out-model", required=True)
    p.add_argument("--clips", default="idle,walk,run,wave")
    p.add_argument("--yaw", type=float, default=0.0)
    p.add_argument("--joints")
    p.add_argument("--arm-gap", type=float, default=16.0)


# ------------------------------------------------------------------ mesh

def load(path, yaw):
    sio.clear_scene()
    sio.load_model(path)
    if any(o.type == "ARMATURE" for o in bpy.data.objects):
        raise SystemExit("already rigged: rig the unrigged model")
    ms = [o for o in bpy.data.objects if o.type == "MESH"]
    R = Matrix.Rotation(math.radians(yaw), 4, "Z")
    for o in ms:
        M = R @ o.matrix_world
        o.data = o.data.copy() if o.data.users > 1 else o.data
        o.data.transform(M)
        o.parent, o.matrix_world = None, Matrix()
        o.vertex_groups.clear()
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    return ms


def coords(o):
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def surface(ms):
    bm = bmesh.new()
    for o in ms:
        bm.from_mesh(o.data)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def solid(bvh, V, H):
    """One filled volume of all parts. Tripo parts are open, hollow shells (a jacket, a sleeve
    with half an arm in it): bone heat finds no way through those. A cell is inside when the
    model lies on both sides of it along x, y and z."""
    h = H / 130
    lo, hi = V.min(0) - 3 * h, V.max(0) + 3 * h
    n = np.ceil((hi - lo) / h).astype(int)
    skin, inside = np.zeros(n, bool), np.ones(n, bool)
    for ax in range(3):
        u, v = [k for k in range(3) if k != ax]
        d = Vector([float(k == ax) for k in range(3)])
        between = np.zeros(n, bool)
        for i in range(n[u]):
            for j in range(n[v]):
                p = np.zeros(3)
                p[u], p[v], p[ax] = lo[u] + (i + 0.5) * h, lo[v] + (j + 0.5) * h, lo[ax]
                hits, o = [], Vector(p)
                while len(hits) < 60:
                    q = bvh.ray_cast(o, d)[0]
                    if q is None:
                        break
                    hits.append(int((q[ax] - lo[ax]) / h))
                    o = q + d * (0.2 * h)
                if hits:
                    at = [0, 0, 0]
                    at[u], at[v] = i, j
                    at[ax] = slice(hits[0], hits[-1] + 1)
                    between[tuple(at)] = True
                    at[ax] = np.unique(hits)
                    skin[tuple(at)] = True
        inside &= between
    full = np.pad(skin | inside, 1)
    lo = lo - h
    verts, faces, ids = [], [], {}
    corners = ((0, 0), (1, 0), (1, 1), (0, 1))
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        for sgn in (1, -1):
            edge = full & ~np.roll(full, -sgn, ax)
            for c in np.argwhere(edge):
                f = []
                for a, b in (corners if sgn > 0 else corners[::-1]):
                    k = c.copy()
                    k[ax] += sgn > 0
                    k[u] += a
                    k[v] += b
                    k = tuple(int(x) for x in k)
                    if k not in ids:
                        ids[k] = len(verts)
                        verts.append([lo[m] + k[m] * h for m in range(3)])
                    f.append(ids[k])
                faces.append(f)
    me = bpy.data.meshes.new("proxy")
    me.from_pydata(verts, [], faces)
    p = bpy.data.objects.new("proxy", me)
    bpy.context.collection.objects.link(p)
    bpy.ops.object.select_all(action="DESELECT")
    p.select_set(True)
    bpy.context.view_layer.objects.active = p
    m = p.modifiers.new("v", "REMESH")
    m.mode, m.voxel_size = "VOXEL", h
    m = p.modifiers.new("s", "SMOOTH")
    m.iterations = 4
    for k in ("v", "s"):
        bpy.ops.object.modifier_apply(modifier=k)
    return p


# ------------------------------------------------------------------ joints

def silhouette(bvh, lo, hi, H, n=220):
    """mask[row z][col x], and the middle y of the first and last surface behind each cell."""
    zs = (np.arange(n) + 0.5) / n * H
    k = int(max(-lo[0], hi[0]) / H * n) + 2
    xs = (np.arange(-k, k + 1)) / n * H
    ym = np.full((len(zs), len(xs)), np.nan)
    y0, y1 = lo[1] - H, hi[1] + H
    for i, z in enumerate(zs):
        for j, x in enumerate(xs):
            a = bvh.ray_cast((x, y0, z), (0, 1, 0))[0]
            if a is not None:
                b = bvh.ray_cast((x, y1, z), (0, -1, 0))[0]
                ym[i, j] = (a.y + (b.y if b else a.y)) / 2
    return xs, zs, ym


def runs(row):
    on = np.flatnonzero(~np.isnan(row))
    return [] if not len(on) else [(r[0], r[-1]) for r in np.split(on, np.flatnonzero(np.diff(on) > 1) + 1)]


def find_joints(bvh, V, headV, H, warn):
    lo, hi = V.min(0), V.max(0)
    xs, zs, ym = silhouette(bvh, lo, hi, H)
    n, mid, J = len(zs), len(xs) // 2, {}
    R = [runs(r) for r in ym]
    # crotch: the end of the free column between the legs
    free = []
    for i in range(1, int(n * 0.55)):
        if not np.isnan(ym[i, mid - 1:mid + 2]).all():
            break
        free.append(i)
    crotch = zs[max(free)] if free else 0.45 * H
    if not free:
        warn.append("no gap between the legs: hips guessed, check the joints")
    # neck: narrowest central run in the band where a neck can be
    if headV is not None:                        # its own neck, whatever collar hides it
        z0 = headV[:, 2].min()
        cand = np.linspace(z0, z0 + 0.45 * (H - z0), 24)
        wide = []
        for z in cand:
            q = headV[abs(headV[:, 2] - z) < 0.012 * H]
            wide.append(np.ptp(q[:, 0]) if len(q) > 5 else 9e9)
        ok = np.flatnonzero(np.array(wide) <= 1.06 * min(wide))
        head_z = float(cand[ok[-1]])             # the jaw end of the narrow stretch
    else:
        band = range(n // 2, int(n * 0.93))

        def central(i):
            return next((xs[r[1]] - xs[r[0]] for r in R[i] if r[0] <= mid <= r[1]), 9e9)
        head_z = zs[min(band, key=lambda i: (central(i), -i))]
    neck_i = int(head_z / H * n)
    # arms: silhouette runs beside the body, joined upwards from the fingertips
    arm = {}
    for s, name in ((1, "Left"), (-1, "Right")):
        pts = []
        for i in range(int(crotch * 0.6 / H * n), neck_i):
            side = [r for r in R[i] if (xs[r[0]] if s > 0 else -xs[r[1]]) > 0.02 * H]
            # between the legs and the arm: an arm run lies outside of everything central
            if len(R[i]) >= 2 and side:
                r = side[-1] if s > 0 else side[0]
                inner = [q for q in R[i] if (q[1] < r[0] if s > 0 else q[0] > r[1])]
                if inner and abs(xs[r[0]] + xs[r[1]]) / 2 > 0.1 * H:
                    pts.append((i, r, xs[inner[-1][1] if s > 0 else inner[0][0]]))
        # one unbroken stretch, the one that goes down furthest from the armpit
        cuts = [0] + [k for k in range(1, len(pts)) if pts[k][0] - pts[k - 1][0] > 2
                      or abs(pts[k][1][0 if s > 0 else 1] - pts[k - 1][1][0 if s > 0 else 1]) > 0.05 * n] + [len(pts)]
        pts = max((pts[a:b] for a, b in zip(cuts, cuts[1:])), key=len) if pts else pts
        if len(pts) < 8:
            raise SystemExit(f"no free {name.lower()} arm in the silhouette: A- or T-pose needed, or --joints")
        i, r, edge = pts[-1]                     # the armpit row
        pit_x = abs(xs[r[0]] if s > 0 else xs[r[1]])
        cells = np.array([(xs[c], ym[i, c], zs[i]) for i, r, _ in pts for c in range(r[0], r[1] + 1)])
        c0 = cells.mean(0)
        d = np.linalg.svd(cells - c0, full_matrices=False)[2][0]
        d = d if d[0] * s > 0 else -d
        t = (cells - c0) @ d
        tip = c0 + d * t.max()

        def on(u, w=0.02):                       # centre of the arm at distance u along its axis
            m = abs(t - u) < w * H
            q = cells[m].mean(0) if m.any() else c0 + d * u
            return q
        # the shoulder lies further up the axis, three quarters of the way out at its height
        ush = (pit_x * 0.97 - abs(c0[0])) / abs(d[0])
        while True:
            q = c0 + d * ush
            row = R[min(n - 1, max(0, int(q[2] / H * n)))]
            half = max((abs(xs[r[1] if s > 0 else r[0]]) for r in row if r[0] <= mid <= r[1]), default=0)
            if abs(q[0]) <= 0.76 * half or abs(q[0]) < 0.05 * H or q[2] > head_z - 0.06 * H:
                break
            ush -= 0.004 * H
        sh = c0 + d * ush
        L = t.max() - ush
        arm[name] = (sh, on(ush + 0.43 * L), on(ush + 0.76 * L), tip)
    sx = np.mean([abs(arm[k][0][0]) for k in arm])
    sz = np.mean([arm[k][0][2] for k in arm])
    yc = lambda z: float(np.nanmean(ym[min(n - 1, int(z / H * n)), mid - 3:mid + 4])) \
        if not np.isnan(ym[min(n - 1, int(z / H * n)), mid - 3:mid + 4]).all() else 0.0
    hip_z = crotch + 0.045 * H
    neck_z = min(max(sz + 0.25 * (head_z - sz), sz), head_z - 0.015 * H)
    J["Hips"] = (0, yc(hip_z + 0.03 * H), hip_z + 0.015 * H)
    for i, k in enumerate(("Spine", "Spine1", "Spine2")):
        z = J["Hips"][2] + (neck_z - J["Hips"][2]) * (0.2, 0.45, 0.7)[i]
        J[k] = (0, yc(z), z)
    J["Neck"] = (0, yc(neck_z), neck_z)
    J["Head"] = (0, yc(head_z), head_z)
    J["HeadTop"] = (0, yc(head_z), hi[2])
    for s, name in ((1, "Left"), (-1, "Right")):
        sh, el, wr, tip = arm[name]
        J[name + "Shoulder"] = (s * sx * 0.25, (yc(sz) + sh[1]) / 2, sz + 0.01 * H)
        J[name + "Arm"], J[name + "ForeArm"], J[name + "Hand"], J[name + "HandTip"] = sh, el, wr, tip
        # legs: middle of the outer run at ankle and just under the crotch
        ank = 0.055 * H if crotch > 0.35 * H else 0.28 * crotch
        F = V[(V[:, 0] * s > 0.01 * H) & (V[:, 2] < ank)]

        def leg(z):
            i = int(z / H * n)
            q = [r for r in R[i] if (xs[r[0]] + xs[r[1]]) * s > 0]
            if not q:
                return None
            r = min(q, key=lambda r: abs(xs[r[0]] + xs[r[1]]))
            return (xs[r[0]] + xs[r[1]]) / 2, float(np.nanmean(ym[i, r[0]:r[1] + 1]))
        top, low = leg(crotch * 0.85), leg(ank * 1.3)
        if top is None or low is None:
            raise SystemExit("legs not found: give --joints")
        knee_z = ank + (hip_z - ank) * 0.48
        kn = leg(min(knee_z, crotch * 0.9)) or top
        J[name + "UpLeg"] = (top[0], J["Hips"][1], hip_z)
        J[name + "Leg"] = (kn[0], kn[1] - 0.004 * H, knee_z)
        heel, toe = F[:, 1].max(), F[:, 1].min()
        J[name + "Foot"] = (low[0], min(low[1], heel - 0.2 * (heel - toe)), ank)
        fx = float(np.median(F[:, 0]))
        J[name + "ToeBase"] = (fx, toe + 0.3 * (heel - toe), 0.014 * H)
        J[name + "ToeTip"] = (fx, toe, 0.014 * H)
        J["_heel" + name] = (fx, heel, 0.0)
    return {k: tuple(float(c) for c in v) for k, v in J.items()}


# ------------------------------------------------------------------ rig

def build(J):
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new("Armature"))
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b, par, h, t in CHAIN:
        e = arm.data.edit_bones.new(P + b)
        e.head, e.tail = J[h], J[t]
        if par:
            e.parent = arm.data.edit_bones[P + par]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def shells(o):
    """Vertex index lists of the connected pieces, largest first."""
    par = np.arange(len(o.data.vertices))
    e = np.empty(len(o.data.edges) * 2, int)
    o.data.edges.foreach_get("vertices", e)
    a, b = e.reshape(-1, 2).T
    while True:
        m = np.minimum(par[a], par[b])
        if (par[a] == m).all() and (par[b] == m).all():
            break
        np.minimum.at(par, a, m)
        np.minimum.at(par, b, m)
        par = par[par]
    order = np.argsort(par, kind="stable")
    parts = np.split(order, np.flatnonzero(np.diff(par[order])) + 1)
    return sorted(parts, key=len, reverse=True)


def heat(proxy, arm):
    """Bone heat, one shell at a time: a shell no bone can see makes the whole solve fail."""
    names = [b for b, *_ in CHAIN]
    W = np.zeros((len(proxy.data.vertices), len(names)))
    faces = [tuple(p.vertices) for p in proxy.data.polygons]
    PV = coords(proxy)
    for idx in shells(proxy):
        if len(idx) < 200:
            break
        new = np.full(len(PV), -1)
        new[idx] = np.arange(len(idx))
        me = bpy.data.meshes.new("shell")
        me.from_pydata(PV[idx].tolist(), [], [tuple(int(new[v]) for v in f) for f in faces if new[f[0]] >= 0])
        o = bpy.data.objects.new("shell", me)
        bpy.context.collection.objects.link(o)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        col = {o.vertex_groups[P + b].index: i for i, b in enumerate(names) if P + b in o.vertex_groups}
        for v in o.data.vertices:
            for g in v.groups:
                if g.group in col:
                    W[idx[v.index], col[g.group]] = g.weight
        bpy.data.objects.remove(o)
    return names, W


def fill_missing(proxy, W):
    """Heat leaves enclosed shells empty: take the nearest weighted vertex."""
    from mathutils.kdtree import KDTree
    ok = W.sum(1) > 1e-4
    if ok.all() or not ok.any():
        return int((~ok).sum())
    kd = KDTree(int(ok.sum()))
    for i in np.flatnonzero(ok):
        kd.insert(proxy.data.vertices[i].co, int(i))
    kd.balance()
    for i in np.flatnonzero(~ok):
        W[i] = W[kd.find(proxy.data.vertices[i].co)[1]]
    return int((~ok).sum())


def bind(ms, proxy, arm, names, W, J, H):
    bvh = BVHTree.FromObject(proxy, bpy.context.evaluated_depsgraph_get())
    tri = [tuple(p.vertices) for p in proxy.data.polygons]
    PV = coords(proxy)
    h, nk = names.index("Head"), names.index("Neck")
    heads = [o for o in ms if "head" in o.name.lower()]
    z0, z1 = J["Neck"][2], J["Head"][2]
    most, off, total = 0, 0.0, 0
    for o in ms:
        C = coords(o)
        A = np.zeros((len(C), len(names)))
        for i, c in enumerate(C):
            q, _, f, _ = bvh.find_nearest(Vector(c))
            vs = tri[f]
            w = 1 / (np.linalg.norm(PV[list(vs)] - np.array(q), axis=1) + 1e-5 * H)
            A[i] = (W[list(vs)] * w[:, None]).sum(0) / w.sum()
        if heads:
            # the head part turns as one piece, its neck fades into the body; clothing never
            # follows the head
            A[:, nk] += A[:, h]
            A[:, h] = 0
            if o in heads:
                s = np.clip((C[:, 2] - z0) / max(z1 - z0, 1e-6), 0, 1)
                s = s * s * (3 - 2 * s)
                A = A / np.maximum(A.sum(1, keepdims=True), 1e-9) * (1 - s)[:, None]
                A[:, h] += s
        else:
            up = C[:, 2] > z1 + 0.02 * H
            A[up & (abs(C[:, 0]) < abs(J["LeftArm"][0]))] = np.eye(len(names))[h]
        cut = np.sort(A, 1)[:, -4][:, None]
        A[A < cut] = 0
        A[A < 0.01] = 0
        A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
        most = max(most, int((A > 0).sum(1).max()))
        if o in heads or not heads:
            up = C[:, 2] > z1 + 0.02 * H
            off, total = off + float((1 - A[up, h]).sum()), total + int(up.sum())
        for k, b in enumerate(names):
            idx = np.flatnonzero(A[:, k] > 0)
            if len(idx):
                g = o.vertex_groups.new(name=P + b)
                for i in idx:
                    g.add([int(i)], float(A[i, k]), "REPLACE")
        o.parent = arm
        o.modifiers.new("Armature", "ARMATURE").object = arm
    return most, 100 * off / max(total, 1)


# ------------------------------------------------------------------ clips

def rx(d):
    return Quaternion((1, 0, 0), math.radians(d))


def ry(d):
    return Quaternion((0, 1, 0), math.radians(d))


def rz(d):
    return Quaternion((0, 0, 1), math.radians(d))


def wave01(x):
    return 0.5 - 0.5 * math.cos(math.pi * min(1, max(0, x)))


class Poser:
    """Poses are given as turns away from the rest pose in world axes. Forward is -Y, so a
    negative X turn swings a hanging limb forward; +X is the character's left."""

    def __init__(self, arm, J, H, gap, V):
        self.arm, self.H = arm, H
        self.J = {k: Vector(v) for k, v in J.items()}
        self.rest = {b: arm.data.bones[P + b].matrix_local.to_quaternion() for b, *_ in CHAIN}
        self.sole = {}
        for s, k in (("Left", 1), ("Right", -1)):
            q = V[(V[:, 0] * k > 0.01 * H) & (V[:, 2] < 0.6 * self.J[s + "Foot"].z)]
            self.sole[s] = q - np.array(self.J[s + "Foot"])
        d = self.J["LeftHand"] - self.J["LeftArm"]
        self.down = max(0.0, math.degrees(math.atan2(d.x, -d.z)) - gap)

    def leg(self, W, s, hip, ankle, pitch):
        J = self.J
        a, b = J[s + "Leg"] - J[s + "UpLeg"], J[s + "Foot"] - J[s + "Leg"]
        v = ankle - hip
        r = min(v.length, (a.length + b.length) * 0.999)
        u = v.normalized()
        c = (a.length ** 2 + r * r - b.length ** 2) / (2 * r)
        side = Vector((0, -1, 0))
        side = (side - u * side.dot(u)).normalized()
        knee = u * c + side * math.sqrt(max(0, a.length ** 2 - c * c))
        W[s + "UpLeg"] = a.rotation_difference(knee)
        W[s + "Leg"] = b.rotation_difference(u * r - knee)
        W[s + "Foot"] = W[s + "ToeBase"] = rx(pitch)

    def foot(self, s, y, pitch, lift, flat_toes=False):
        """Ankle place for a sole turned by `pitch` (+ = heel up) whose contact point is at the
        rest place moved by y and lifted."""
        J = self.J
        c = J[s + "ToeBase"].copy() if pitch > 0 else J["_heel" + s].copy()
        c.z = 0
        r = J[s + "Foot"] - c
        r = rx(pitch) @ r
        at = c + r + Vector((0, y, lift))
        q = self.sole[s]
        if flat_toes:                            # the toes stay down, only the rest turns
            q = q[q[:, 1] > J[s + "ToeBase"].y - J[s + "Foot"].y]
        t = math.radians(pitch)                  # nothing of the sole goes under the floor
        at.z = max(at.z, -float((q[:, 1] * math.sin(t) + q[:, 2] * math.cos(t)).min()))
        return at

    def key(self, f, W, move):
        W = {**{b: None for b, *_ in CHAIN}, **W}
        for b, par, *_ in CHAIN:
            if W[b] is None:
                W[b] = W[par].copy() if par else Quaternion()
            local = (W[par].inverted() @ W[b]) if par else W[b]
            pb = self.arm.pose.bones[P + b]
            pb.rotation_mode = "QUATERNION"
            q = self.rest[b].inverted() @ local @ self.rest[b]
            if f and q.dot(self.last.get(b, q)) < 0:
                q.negate()
            self.last[b] = q
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f)
        h = self.arm.pose.bones[P + "Hips"]
        h.location = self.rest["Hips"].inverted() @ move
        h.keyframe_insert("location", frame=f)

    def hip(self, W, s, move):
        J = self.J
        return J["Hips"] + move + W["Hips"] @ (J[s + "UpLeg"] - J["Hips"])

    def arms(self, W, swing, bend, breathe=0.0):
        for s, k in (("Left", 1), ("Right", -1)):
            side = ry(k * (self.down + breathe))
            W[s + "Shoulder"] = W["Spine2"].copy()
            W[s + "Arm"] = W["Spine2"] @ rx(swing * k) @ side
            W[s + "ForeArm"] = W["Spine2"] @ rx(swing * k - bend) @ side
            W[s + "Hand"] = W[s + "ForeArm"].copy()

    def torso(self, W, lean, yaw, pitch=0.0):
        W["Hips"] = rz(yaw) @ rx(lean * 0.3)
        W["Spine"] = rx(lean * 0.6)
        W["Spine1"] = rz(-yaw * 0.6) @ rx(lean * 0.9 + pitch * 0.5)
        W["Spine2"] = rz(-yaw) @ rx(lean + pitch)
        W["Neck"] = rx(lean * 0.5)
        W["Head"] = Quaternion()

    def gait(self, u, run):
        """u in 0..1. Left foot lands at 0, right foot at 0.5."""
        J, H = self.J, self.H
        L = J["LeftUpLeg"].z
        hold, step = (0.34, 0.27 * L) if run else (0.6, 0.27 * L)
        rise = (0.30 if run else 0.13) * L
        W, c = {}, math.cos(2 * math.pi * u)
        yaw = (9 if run else 5) * c              # the landing leg's hip is in front
        self.torso(W, 11 if run else 3, -yaw)
        bob = math.cos(4 * math.pi * (u - (hold / 2 if run else 0.0)))
        move = Vector((0, 0, (-0.075 * L - 0.035 * L * bob) if run else (-0.022 * L - 0.012 * L * bob)))
        for s, ph in (("Left", 0.0), ("Right", 0.5)):
            p = (u + ph) % 1
            if p < hold:
                q = p / hold
                y, lift = -step + 2 * step * q, 0.0
                pitch = -14 * (1 - q / 0.18) if q < 0.18 and not run else \
                    (34 if run else 26) * ((q - 0.6) / 0.4) ** 1.5 if q > 0.6 else 0.0
            else:
                q = (p - hold) / (1 - hold)
                y, lift = step - 2 * step * wave01(q), rise * math.sin(math.pi * q) ** 1.2
                p0, p1 = (34, 0) if run else (26, -14)
                pitch = p0 + (p1 - p0) * wave01(q * 1.15) + (24 if run else 8) * math.sin(math.pi * q)
            toes = 0.6 * hold < p < hold         # toes stay flat while the heel comes up
            a = self.foot(s, y, pitch, lift, toes)
            self.leg(W, s, self.hip(W, s, move), a, pitch)
            if toes:
                W[s + "ToeBase"] = Quaternion()
        self.arms(W, (34 if run else 20) * c, 78 if run else 14)
        return W, move

    def idle(self, u):
        W, L = {}, self.J["LeftUpLeg"].z
        b = math.sin(2 * math.pi * u)
        self.torso(W, 0, 0, -0.9 * b)
        W["Head"] = rx(0.8 * math.sin(2 * math.pi * u - 0.8)) @ rz(1.5 * b)
        move = Vector((0.006 * L * b, 0, -0.012 * L - 0.003 * L * b))
        for s in ("Left", "Right"):
            self.leg(W, s, self.hip(W, s, move), self.foot(s, 0, 0, 0), 0)
        self.arms(W, 0, 10, 1.2 * b)
        return W, move

    def wave(self, u):
        W, move = self.idle(0)
        k = wave01(u / 0.22) * wave01((1 - u) / 0.22)
        sh = math.sin((u - 0.2) / 0.6 * 6 * math.pi) if 0.2 < u < 0.8 else 0.0
        d = (self.J["RightHand"] - self.J["RightArm"])
        rest = math.degrees(math.atan2(-d.x, -d.z))    # angle of the arm from straight down
        up = lambda a: ry(a - rest)                    # right arm: + turns it outwards and up
        lo = rest - self.down
        a, f = lo + (78 - lo) * k, lo + (168 - lo) * k + 16 * sh * k
        W["RightArm"] = up(a)
        W["RightForeArm"] = rx(-10 * (1 - k)) @ up(f)
        W["RightHand"] = rx(-10 * (1 - k)) @ up(f + 8 * sh * k)
        W["RightShoulder"] = ry(8 * k)
        W["Head"] = rz(-6 * k) @ ry(4 * k)
        return W, move


def clip(ps, name, frames):
    arm = ps.arm
    arm.animation_data_create()
    label = CLIPS[name][0]
    arm.animation_data.action = bpy.data.actions.new(label)
    ps.last = {}
    for f in range(frames + 1):
        u = f / frames
        W, mv = {"idle": ps.idle, "walk": lambda u: ps.gait(u, False),
                 "run": lambda u: ps.gait(u, True), "wave": ps.wave}[name](u)
        ps.key(f, W, mv)
    act = arm.animation_data.action
    tr = arm.animation_data.nla_tracks.new()
    tr.name = label
    st = tr.strips.new(label, 0, act)
    st.name = label
    arm.animation_data.action = None
    return tr


def measure(ps, ms, track, name, frames, H):
    """Sliding of planted feet against the walking speed, and the deepest vertex under the floor."""
    arm, sc = ps.arm, bpy.context.scene
    for t in arm.animation_data.nla_tracks:
        t.mute = t != track
    low, slide = 0.0, 0.0
    L = ps.J["LeftUpLeg"].z
    hold, step = {"walk": (0.6, 0.27 * L), "run": (0.34, 0.27 * L)}.get(name, (1, 0))
    prev = {}
    for f in range(frames + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        if f % 2 == 0:
            for o in ms:
                e = o.evaluated_get(dg)
                a = np.empty(len(e.data.vertices) * 3)
                e.data.vertices.foreach_get("co", a)
                low = min(low, float(a.reshape(-1, 3)[:, 2].min()))
        for s, ph in (("Left", 0.0), ("Right", 0.5)):
            p = (f / frames + ph) % 1
            pb = arm.pose.bones[P + s + "ToeBase"]
            c = pb.matrix @ arm.data.bones[P + s + "ToeBase"].matrix_local.inverted() @ \
                Vector((ps.J[s + "ToeBase"].x, ps.J[s + "ToeBase"].y, 0))
            flat = 0.2 * hold < p < 0.95 * hold if step else True
            if flat and s in prev and prev[s][0]:
                want = 2 * step / hold / frames
                slide = max(slide, abs((c.y - prev[s][1].y) - want) + abs(c.x - prev[s][1].x))
            prev[s] = (flat, c)
    return {"frames": frames, "slide_pct": round(100 * slide / H, 2), "sink_pct": round(-100 * low / H, 2)}


def run(a):
    want = [c.strip() for c in a.clips.split(",") if c.strip()]
    bad = [c for c in want if c not in CLIPS]
    if bad:
        raise SystemExit(f"unknown clips {bad}: choose from {list(CLIPS)}")
    ms, warn = load(a.model, a.yaw), []
    V = np.concatenate([coords(o) for o in ms])
    base = V.min(0)[2]
    c = np.median(V[V[:, 2] > base + 0.6 * np.ptp(V[:, 2])][:, 0])
    for o in ms:
        o.data.transform(Matrix.Translation((0, 0, -base)))
    V[:, 2] -= base
    H = float(V[:, 2].max())
    if abs(c) > 0.05 * H:
        warn.append("the model is not centred on x = 0")
    heads = [o for o in ms if "head" in o.name.lower()]
    bvh = surface(ms)
    J = find_joints(bvh, V, np.concatenate([coords(o) for o in heads]) if heads else None, H, warn)
    if a.joints:
        with open(a.joints) as fh:
            given = json.load(fh)
        for k, v in given.items():
            if k not in J:
                raise SystemExit(f"unknown joint {k}: names are {sorted(J)}")
            J[k] = tuple(x * H for x in v)
            m = k.replace("Left", "Right")
            if m != k and m not in given:
                J[m] = (-v[0] * H, v[1] * H, v[2] * H)
    arm = build(J)
    proxy = solid(bvh, V, H)
    names, W = heat(proxy, arm)
    empty = fill_missing(proxy, W)
    if W.sum() == 0:
        raise SystemExit("bone heat found no solution: check the joints")
    if empty > 0.4 * len(W):
        warn.append(f"{100 * empty // len(W)}% of the fused copy had no heat weights (filled from the nearest)")
    most, off = bind(ms, proxy, arm, names, W, J, H)
    bpy.data.objects.remove(proxy)
    bpy.context.scene.render.fps = FPS
    ps, clips = Poser(arm, J, H, a.arm_gap, V), {}
    tracks = {c: clip(ps, c, CLIPS[c][1]) for c in want}
    for c, t in tracks.items():
        clips[CLIPS[c][0]] = m = measure(ps, ms, t, c, CLIPS[c][1], H)
        if m["sink_pct"] > 1.5:
            warn.append(f"{CLIPS[c][0]}: {m['sink_pct']}% of the height goes under the floor")
        if m["slide_pct"] > 0.5:
            warn.append(f"{CLIPS[c][0]}: a planted foot slides {m['slide_pct']}% of the height per frame")
    for t in arm.animation_data.nla_tracks:
        t.mute = False
    bpy.context.scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=a.out_model, export_format="GLB", export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_yup=True,
                              export_influence_nb=4, export_force_sampling=True)
    return {"out_model": a.out_model, "tris": sum(len(p.vertices) - 2 for o in ms for p in o.data.polygons),
            "parts": [o.name for o in ms], "bones": len(CHAIN), "max_influences": most,
            "head_off_pct": round(off, 2), "unweighted": empty,
            "joints": {k: [round(x / H, 4) for x in v] for k, v in J.items()},
            "clips": clips, "warnings": warn}


if __name__ == "__main__":
    sio.main(run, cfg)
