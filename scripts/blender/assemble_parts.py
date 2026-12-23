"""Put separately generated parts together by a placement file (0 credits, run through bl.py).

    bl.py assemble_parts.py -- --plan <place.json> --out-model <x.glb>
    bl.py assemble_parts.py -- --plan <place.json> --measure

The placement is judged by eye from renders and corrected in the file, never by an automatic
assembly. All models face -Y; lengths are in units of the finished character's height.

place.json: {"parts": [{"name": "jacket", "file": "p_jacket.glb",     path next to the plan
    "scale": 0.42,        one number, or [x, y, z]
    "at": [0, 0, 0.47],   where the middle of its underside goes
    "pair": [x, y, z],    instead of "at", for two mirrored pieces in one file (hands, boots):
                          the middle of each piece's upper end; x is mirrored
    "cut_above": 0.565,   drop faces above this height (a forearm hidden in a sleeve)
    "strip": {"half_width": 0.055, "z": [0.572, 0.822]},   keep only this front strip (the
                          shirt of the dressed body, to stand behind an open jacket)
    "stretch": [0.665, 1.5],   stretch what lies below this height
    "skin_like": "head"   turn its median colour into that of the named part's lowest skin
  }]}
--measure prints each part's width and depth per height, to choose the numbers from.
-> {"tris", "parts": {name: {"tris", "min", "max"}}, "skin": {name: [r, g, b gains]}}
"""
import json
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

import skill_io as sio

KEYS = {"name", "file", "scale", "at", "pair", "cut_above", "strip", "stretch", "skin_like"}


def cfg(p):
    p.add_argument("--plan", required=True)
    p.add_argument("--out-model")
    p.add_argument("--measure", action="store_true")


def coords(o):
    return np.array([v.co for v in o.data.vertices]).reshape(-1, 3)


def load(path, name):
    old = set(bpy.data.objects)
    sio.load_model(path, keep=True)
    new = [o for o in bpy.data.objects if o not in old]
    ms = [o for o in new if o.type == "MESH"]
    if len(ms) != 1:
        raise SystemExit(f"{path}: expected one mesh, found {len(ms)}")
    m = ms[0]
    m.data.transform(m.matrix_world)
    m.parent, m.matrix_world = None, Matrix()
    m.name = m.data.name = name
    for o in new:
        if o is not m:
            bpy.data.objects.remove(o)
    return m


def drop(o, test):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if test(f.calc_center_median())], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def place(o, p):
    P = coords(o)
    s = np.array(p["scale"] if isinstance(p["scale"], list) else [p["scale"]] * 3, float)
    if "pair" in p:
        t = p["pair"]
        for k in (-1, 1):
            m = np.sign(P[:, 0]) == k
            if not m.any():
                raise SystemExit(f"{p['name']}: \"pair\" needs a piece on both sides of x = 0")
            q = P[m] * s
            P[m] = q - q[q[:, 2] > q[:, 2].max() - 0.02].mean(0) + [k * t[0], t[1], t[2]]
    else:
        c = (P.max(0) + P.min(0)) / 2
        c[2] = P[:, 2].min()
        P = (P - c) * s + p["at"]
    if "stretch" in p:
        z, k = p["stretch"]
        low = P[:, 2] < z
        P[low, 2] = z - (z - P[low, 2]) * k
    o.data.vertices.foreach_set("co", P.ravel())
    if "strip" in p:
        w, (z0, z1) = p["strip"]["half_width"], p["strip"]["z"]
        drop(o, lambda c: abs(c.x) > w or not z0 < c.z < z1 or c.y > p["at"][1])
    if "cut_above" in p:
        drop(o, lambda c: c.z > p["cut_above"])
    o.data.update()


def base_image(o):
    for m in o.data.materials:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].links:
                f = n.inputs["Base Color"].links[0].from_node
                if f.type == "TEX_IMAGE":
                    return f.image
    return None


def median_colour(o, test):
    im = base_image(o)
    if im is None:
        raise SystemExit(f"{o.name}: skin_like needs a base colour texture")
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    uv = o.data.uv_layers.active.data
    c = []
    for f in o.data.polygons:
        if test(f.center):
            u = np.mean([uv[i].uv for i in f.loop_indices], 0) % 1
            c.append(px[int(u[1] * (h - 1)), int(u[0] * (w - 1)), :3])
    return np.median(c, 0), im, px


def match_skin(o, ref):
    z = coords(ref)[:, 2]
    top = z.min() + 0.25 * np.ptp(z)
    want = median_colour(ref, lambda c: c.z < top and c.y < 0)[0]
    have, im, px = median_colour(o, lambda c: True)
    g = np.clip(want / np.maximum(have, 1e-3), 0.6, 1.7)
    px[:, :, :3] = np.clip(px[:, :, :3] * g, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return [round(float(x), 3) for x in g]


def profile(o):
    P = coords(o)
    h = np.ptp(P[:, 2])
    out = []
    for z in np.linspace(P[:, 2].min(), P[:, 2].max(), 13):
        q = P[abs(P[:, 2] - z) < 0.02 * h]
        if len(q):
            out.append([round(float(x), 3) for x in (z, q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max())])
    return out


def run(a):
    with open(a.plan) as fh:
        plan = json.load(fh)["parts"]
    if not a.measure and not a.out_model:
        raise SystemExit("--out-model or --measure is needed")
    sio.clear_scene()
    objs, skin = {}, {}
    for p in plan:
        bad = set(p) - KEYS
        if bad:
            raise SystemExit(f"{p.get('name')}: unknown keys {sorted(bad)}")
        if not a.measure and ("at" in p) == ("pair" in p) or "strip" in p and "at" not in p:
            raise SystemExit(f"{p['name']}: give \"at\" or \"pair\" (a strip needs \"at\")")
        o = load(os.path.join(os.path.dirname(os.path.abspath(a.plan)), p["file"]), p["name"])
        objs[p["name"]] = o
        if not a.measure:
            place(o, p)
    if a.measure:
        return {"columns": ["z", "x_min", "x_max", "y_min", "y_max"], "parts": {k: profile(o) for k, o in objs.items()}}
    for p in plan:
        if "skin_like" in p:
            skin[p["name"]] = match_skin(objs[p["name"]], objs[p["skin_like"]])
    bpy.ops.export_scene.gltf(filepath=a.out_model, export_format="GLB", export_animations=False)
    r = lambda v: [round(float(x), 4) for x in v]
    parts = {k: {"tris": sum(len(f.vertices) - 2 for f in o.data.polygons), "min": r(coords(o).min(0)),
                 "max": r(coords(o).max(0))} for k, o in objs.items()}
    return {"out_model": a.out_model, "tris": sum(p["tris"] for p in parts.values()), "parts": parts, "skin": skin}


if __name__ == "__main__":
    sio.main(run, cfg)
