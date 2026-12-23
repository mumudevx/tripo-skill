"""Writes person.glb (A-pose Body + Head objects, known joints) , ball.glb and pair.glb into the folder after `--`."""
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = sys.argv[sys.argv.index("--") + 1]


def capsule(bm, a, b, r0, r1):
    a, b = Vector(a), Vector(b)
    d = b - a
    M = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r0, radius2=r1, depth=d.length, matrix=M)
    for p, r in ((a, r0), (b, r1)):
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=r, matrix=Matrix.Translation(p))


def obj(name, parts):
    bm = bmesh.new()
    for p in parts:
        capsule(bm, *p)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def save(name):
    bpy.ops.export_scene.gltf(filepath=f"{OUT}/{name}", export_format="GLB")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
body = [((0, 0, 1.0), (0, 0, 1.3), .13, .13), ((-.12, 0, 1.38), (.12, 0, 1.38), .06, .06)]
for s in (1, -1):
    body += [((s * .17, 0, 1.38), (s * .33, 0, 1.13), .05, .045), ((s * .33, 0, 1.13), (s * .46, 0, .92), .045, .035),
             ((s * .46, 0, .92), (s * .52, 0, .82), .035, .03), ((s * .1, 0, .93), (s * .12, 0, .1), .08, .05),
             ((s * .12, .03, .04), (s * .12, -.14, .04), .04, .04)]
obj("Body", body)
obj("Head", [((0, 0, 1.42), (0, 0, 1.52), .05, .05), ((0, 0, 1.64), (0, 0, 1.68), .11, .11)])
save("person.glb")
obj("Ball", [((0, 0, .5), (0, 0, .6), .5, .5)])
save("ball.glb")
obj("Pair", [((s * .4, 0, .1), (s * .3, 0, .9), .05, .05) for s in (1, -1)])
save("pair.glb")
