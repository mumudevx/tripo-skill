"""Prints one JSON line about the seam of a joined GLB: -- <joined.glb> <cut z, metres>"""
import json
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

path, z = sys.argv[sys.argv.index("--") + 1:]
z = float(z)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=path)
rim, out = {}, {}


def surface(name):
    o = bpy.data.objects[name]
    return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices],
                                [f.vertices[:] for f in o.data.polygons])


head_surface, body_surface = surface("Head"), surface("Body")
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    img = next(n for n in o.active_material.node_tree.nodes if n.type == "TEX_IMAGE").image
    w, h = img.size
    px = np.array(img.pixels[:]).reshape(h, w, 4)
    uv, me = o.data.uv_layers.active.data, o.data
    P, N, F = [], [], []
    for f in me.polygons:
        u = np.mean([uv[k].uv for k in f.loop_indices], axis=0)
        c = px[int(u[1] * h) % h, int(u[0] * w) % w, :3]
        F.append([*(o.matrix_world @ f.center), *c])
        for k in f.loop_indices:
            p = o.matrix_world @ me.vertices[me.loops[k].vertex_index].co
            if abs(p.z - z) < 2e-4 and c.max() - c.min() > .15:
                P.append(p[:])
                N.append((o.matrix_world.to_3x3() @ me.corner_normals[k].vector).normalized()[:])
    F = np.array(F)
    white = (F[:, 3:].min(1) > .6) & (F[:, 3:].max(1) - F[:, 3:].min(1) < .08)
    rim[o.name] = (np.array(P), np.array(N))
    # what a camera can see: a face tucked under the head does not count
    seen = 0
    for i in np.nonzero(white)[0]:
        q, n, _, _ = head_surface.find_nearest(F[i, :3])
        seen += (o.matrix_world @ me.polygons[i].center - q).dot(n) > 1e-4
    out[o.name] = {"pale_faces": int(white.sum()), "pale_seen": int(seen), "lowest_pale": float(F[white, 2].min()) if white.any() else None,
                   "pale_colour": np.median(F[white, 3:], axis=0).tolist() if white.any() else None,
                   "near_white": int((F[:, 3:].min(1) > .93).sum())}
(bp, bn), (hp, hn) = rim["Body"], rim["Head"]
gap, angle = [], []
axis = hp.mean(0)


def local(p, n):
    """Normal in the rim's own frame, so two corners a step apart on a round neck compare equal."""
    r = (p - axis) * (1, 1, 0)
    r /= np.linalg.norm(r)
    return np.array([n @ r, n @ np.cross((0, 0, 1), r), n[2]])


for p, n in zip(hp, hn):
    d = np.linalg.norm(bp - p, axis=1)
    i = d.argmin()
    gap.append(body_surface.find_nearest(p)[3])      # to the surface, not to the next vertex
    angle.append(np.degrees(np.arccos(np.clip(local(p, n) @ local(bp[i], bn[i]), -1, 1))))
out.update(rim_corners=len(hp), gap=float(np.max(gap)), normal_deg=float(np.max(angle)))
print("SEAM " + json.dumps(out))
