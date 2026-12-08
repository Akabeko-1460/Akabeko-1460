"""Cover object (Blender 5.3, Cycles): a crimson chrome ring that rotates, lit by a CC0 Poly Haven HDRI.

ring    the band with three half-twists on a circle, rotating without changing shape (used on the cover)
ribbon  the earlier study that morphs into a trefoil knot (not used: its twist frame jumps mid-loop)

blender -b -P crimson_motion.py -- --frame K --frames N --out PNG [--look ring] [--res 1200x520]
        [--samples 48] [--hdri studio_small_09] [--shift-x -0.22] [--scale 0.86]
The HDRI file is expected at hdri/<name>.hdr next to this script (download from polyhaven.com).
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_linear(h, a=1.0):
    h = h.lstrip("#")
    return (*[srgb_to_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)], a)


def args_():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--look", default="ring", choices=["ring", "ribbon"])
    p.add_argument("--hdri-strength", type=float, default=1.6)
    p.add_argument("--frame", type=int, default=0)
    p.add_argument("--frames", type=int, default=160)
    p.add_argument("--out", required=True)
    p.add_argument("--res", default="1200x520")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--mask", action="store_true")
    p.add_argument("--hdri", default="studio_small_03")
    p.add_argument("--hdri-rotation", type=float, default=110.0)
    p.add_argument("--shift-x", type=float, default=-0.2)
    p.add_argument("--shift-y", type=float, default=-0.02)
    p.add_argument("--lens", type=float, default=50)
    p.add_argument("--scale", type=float, default=1.0)
    return p.parse_args(argv)


def scene_setup(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = a.samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 10
    s.cycles.glossy_bounces = 8
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    w, h = (int(v) for v in a.res.split("x"))
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.film_transparent = True  # the cover's own ground goes behind; the HDRI only lights and reflects
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.color_depth = "16"
    # world: CC0 studio HDRI, invisible to the camera
    world = bpy.data.worlds.new("Studio")
    s.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(HERE / "hdri" / f"{a.hdri}.hdr"))
    mapping = nt.nodes.new("ShaderNodeMapping")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(a.hdri_rotation))
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = a.hdri_strength
    # transparent film already keeps the HDRI out of the picture; it still lights and reflects
    # camera
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = a.lens
    cam_data.shift_x, cam_data.shift_y = a.shift_x, a.shift_y
    cam = bpy.data.objects.new("Camera", cam_data)
    s.collection.objects.link(cam)
    cam.location = (0.0, -11.5, 1.2)
    direction = Vector((0, 0, 0.05)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    s.camera = cam
    return s


def crimson_material():
    m = bpy.data.materials.new("CrimsonLiquid")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_linear("#9C0A22")
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.12
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.02
    b.inputs["Coat IOR"].default_value = 1.6
    return m


def knot_path(u, s):
    """A closed path that morphs from a circle (s=0) toward a trefoil knot (s=1)."""
    circle = Vector((1.55 * math.cos(u), 1.55 * math.sin(u), 0.0))
    trefoil = Vector((math.sin(u) + 2 * math.sin(2 * u), math.cos(u) - 2 * math.cos(2 * u), -math.sin(3 * u))) * 0.52
    trefoil = Vector((trefoil.y, trefoil.x, trefoil.z))  # same direction of travel as the circle
    return circle.lerp(trefoil, s)


def build_ribbon(t, material, segments=900, section=28, half_twists=3, width=0.30, thickness=0.028):
    """A ribbon that ties itself toward a knot and loosens back to a ring once per loop, while turning.
    Frames are rotation-minimizing (parallel transport) with the closure angle spread along the band."""
    s = 0.82 * (0.5 - 0.5 * math.cos(2 * math.pi * t))
    pts = [knot_path(2 * math.pi * i / segments, s) for i in range(segments)]
    tangents = [(pts[(i + 1) % segments] - pts[i - 1]).normalized() for i in range(segments)]
    normal = tangents[0].orthogonal().normalized()
    normals = [normal]
    for i in range(1, segments + 1):  # double reflection method
        v1 = pts[i % segments] - pts[i - 1]
        c1 = v1.dot(v1)
        r_l = normals[-1] - (2 / c1) * v1.dot(normals[-1]) * v1
        t_l = tangents[i - 1] - (2 / c1) * v1.dot(tangents[i - 1]) * v1
        v2 = tangents[i % segments] - t_l
        c2 = v2.dot(v2)
        normals.append((r_l - (2 / c2) * v2.dot(r_l) * v2).normalized() if c2 > 1e-12 else r_l.normalized())
    end, start = normals[-1], normals[0]
    closure = math.atan2(tangents[0].dot(end.cross(start)), end.dot(start))
    verts = []
    for i in range(segments):
        tan, n0 = tangents[i], normals[i]
        b0 = tan.cross(n0).normalized()
        angle = closure * i / segments + half_twists * math.pi * i / segments
        ca, sa = math.cos(angle), math.sin(angle)
        n, b = n0 * ca + b0 * sa, -n0 * sa + b0 * ca
        for j in range(section):
            a = 2 * math.pi * j / section
            c, si = math.cos(a), math.sin(a)
            x = width * math.copysign(abs(c) ** (2 / 6), c)
            y = thickness * math.copysign(abs(si) ** (2 / 6), si)
            verts.append(tuple(pts[i] + n * x + b * y))
    faces = []
    seam = section // 2 if half_twists % 2 else 0
    for i in range(segments):
        i2 = (i + 1) % segments
        shift = seam if i2 == 0 else 0
        for j in range(section):
            j2 = (j + 1) % section
            faces.append((i * section + j, i * section + j2, i2 * section + (j2 + shift) % section, i2 * section + (j + shift) % section))
    mesh = bpy.data.meshes.new("Ribbon")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("Ribbon", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    sub = obj.modifiers.new("Smooth", "SUBSURF")
    sub.levels = sub.render_levels = 1
    # one full turn per loop around a tilted axis, plus a slow counter-roll: the silhouette never repeats within a loop
    obj.rotation_euler = (math.radians(62) + 0.25 * math.sin(2 * math.pi * t), math.radians(-12), 2 * math.pi * t)
    return obj


def build_ring(t, material, scale):
    """The clean ring (a band with three half-twists on a circle) that only rotates — no morphing, so
    nothing can jump. Per loop: a full turn about a slightly tilted vertical axis, and a 120-degree spin
    about the ring's own axis (the band is symmetric under 120 degrees, so the loop closes seamlessly)."""
    from mathutils import Matrix
    obj = build_ribbon(0.0, material)
    spin = Matrix.Rotation(2 * math.pi / 3 * t, 4, "Z")
    face_camera = Matrix.Rotation(math.radians(74), 4, "X")
    axis = Vector((math.sin(math.radians(14)), 0.0, math.cos(math.radians(14))))
    turn = Matrix.Rotation(2 * math.pi * t, 4, axis)
    obj.matrix_world = turn @ face_camera @ spin @ Matrix.Diagonal((scale, scale, scale, 1.0))
    return obj


def main():
    a = args_()
    s = scene_setup(a)
    t = (a.frame % a.frames) / a.frames
    mat = crimson_material()
    if a.look == "ring":
        build_ring(t, mat, a.scale)
    else:  # the morphing study, kept for reference; the cover uses the ring
        build_ribbon(t, mat)
    if a.mask:
        s.cycles.samples = 8
        s.cycles.use_denoising = False
    s.render.filepath = a.out
    bpy.ops.render.render(write_still=True)


main()
