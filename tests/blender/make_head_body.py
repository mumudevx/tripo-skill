"""Writes body.glb (torso, neck, skull, open collar reaching the jaw), head.glb (same skull and
neck, 5x bigger, moved, darker skin) and box.glb (not a head) into the folder after `--`."""
import math
import sys

import bmesh
import bpy

OUT = sys.argv[sys.argv.index("--") + 1]
SKULL = [(.075, 1.47), (.06, 1.50), (.052, 1.54), (.058, 1.57), (.085, 1.60), (.10, 1.66), (.10, 1.72),
         (.07, 1.78), (.02, 1.80)]
TORSO = [(.12, 0), (.14, .8), (.16, 1.1), (.2, 1.38), (.12, 1.45)]
COLLAR = [(.13, 1.42), (.115, 1.60), (.108, 1.60), (.12, 1.42)]


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def material(name, rgb):
    img = bpy.data.images.new(name, 8, 8)
    img.pixels = [*rgb, 1.0] * 64
    img.pack()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = img
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


def atlas(name, cells):
    """One 8x1 image, one colour per cell; returns (material, u centre per cell)."""
    img = bpy.data.images.new(name, 8, 1)
    px = []
    for i in range(8):
        px += [*cells[min(i, len(cells) - 1)], 1.0]
    img.pixels = px
    img.pack()
    m = material(name + "_m", (1, 1, 1))
    next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE").image = img
    return m, [(i + .5) / 8 for i in range(len(cells))]


def lathe(parts, mat, seg=48, scale=1.0, off=(0, 0, 0), nose=True):
    """parts: [(profile, u, cap)]"""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    def face(vs, u):
        f = bm.faces.new(vs)
        for k in f.loops:
            k[uv].uv = (u, .5)
    for prof, u, cap in parts:
        rings = []
        for r, z in prof:
            ring = []
            for i in range(seg):
                a = 2 * math.pi * i / seg
                x, y = r * math.cos(a), .9 * r * math.sin(a)
                if nose and 1.62 < z < 1.70 and abs(a - 1.5 * math.pi) < .15:
                    y -= .03
                ring.append(bm.verts.new((scale * x + off[0], scale * y + off[1], scale * z + off[2])))
            rings.append(ring)
        for a, b in zip(rings, rings[1:]):
            for i in range(seg):
                face((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]), u)
        if cap:
            face(rings[-1], u)
    me = bpy.data.meshes.new("m")
    bm.to_mesh(me)
    me.materials.append(mat)
    o = bpy.data.objects.new("m", me)
    bpy.context.collection.objects.link(o)


SKIN, CLOTH = (.80, .56, .42), (.30, .36, .22)
clear()
mat, (us, uc) = atlas("body", [SKIN, CLOTH])
lathe([(TORSO, uc, False), ([(.12, 1.45)] + SKULL, us, True), (COLLAR, uc, False)], mat)
bpy.ops.export_scene.gltf(filepath=OUT + "/body.glb")
clear()
mat, (us,) = atlas("head", [(.70, .47, .34)])
lathe([(SKULL, us, True)], mat, seg=96, scale=5, off=(.3, .1, -7))
bpy.ops.export_scene.gltf(filepath=OUT + "/head.glb")
clear()
bpy.ops.mesh.primitive_cube_add(size=1)
bpy.context.object.scale = (3, .2, 1)
bpy.context.object.data.materials.append(mat)
bpy.ops.export_scene.gltf(filepath=OUT + "/box.glb")
