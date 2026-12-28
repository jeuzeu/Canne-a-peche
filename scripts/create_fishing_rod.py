import math
import zipfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "livrables" / "Canne_a_peche_3D"
TEXTURES = OUT / "textures"
TEXTURES.mkdir(parents=True, exist_ok=True)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for blocks in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.materials, bpy.data.images, bpy.data.actions):
    for block in list(blocks):
        if block.users == 0:
            blocks.remove(block)

scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "METERS"
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = 121

model_collection = bpy.data.collections.new("Canne_a_peche")
scene.collection.children.link(model_collection)


def move_to_model(obj):
    for collection in list(obj.users_collection):
        collection.objects.unlink(obj)
    model_collection.objects.link(obj)


def make_texture(name, base, kind, seed):
    size = 512
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size]
    noise = rng.random((size, size))
    pixels = np.ones((size, size, 4), dtype=np.float32)
    if kind == "cork":
        pattern = 0.055 * np.sin(x * 0.19) + 0.035 * np.sin(y * 0.11 + x * 0.03)
        speckles = rng.random((size, size)) > 0.982
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + pattern + (noise - 0.5) * 0.16
        pixels[speckles, :3] *= 0.32
    elif kind == "carbon":
        weave = 0.022 * np.sin((x + y) * math.pi / 8) * np.sin((x - y) * math.pi / 8)
        threads = 0.012 * (((x % 6) < 3) ^ ((y % 6) < 3))
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + weave + threads + (noise - 0.5) * 0.018
    elif kind == "metal":
        brushing = 0.045 * np.sin(y * 0.72) + 0.025 * np.sin(y * 2.1)
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + brushing + (noise - 0.5) * 0.035
    else:
        stripes = ((x + y) % 72) < 10
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + (noise - 0.5) * 0.08
        pixels[stripes, 0] = 0.83
        pixels[stripes, 1] = 0.55
        pixels[stripes, 2] = 0.12
    pixels[:, :, :3] = np.clip(pixels[:, :, :3], 0, 1)
    image = bpy.data.images.new(name, width=size, height=size, alpha=True)
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw = str(TEXTURES / f"{name}.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    return image


cork_image = make_texture("textile_liege", (0.58, 0.34, 0.16), "cork", 11)
carbon_image = make_texture("textile_carbone", (0.035, 0.045, 0.055), "carbon", 22)
metal_image = make_texture("textile_metal_brosse", (0.42, 0.46, 0.50), "metal", 33)
wrap_image = make_texture("textile_fil_rouge", (0.42, 0.025, 0.035), "wrap", 44)


def make_material(name, color, metallic=0.0, roughness=0.5, image=None):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = (*color, 1)
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if image is not None:
        texture = material.node_tree.nodes.new("ShaderNodeTexImage")
        texture.image = image
        material.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    return material


cork = make_material("M_Liege", (0.58, 0.34, 0.16), roughness=0.78, image=cork_image)
carbon = make_material("M_Carbone", (0.035, 0.045, 0.055), metallic=0.28, roughness=0.32, image=carbon_image)
metal = make_material("M_Metal_brosse", (0.42, 0.46, 0.50), metallic=0.86, roughness=0.24, image=metal_image)
wrap = make_material("M_Fil_rouge_or", (0.42, 0.025, 0.035), roughness=0.58, image=wrap_image)
rubber = make_material("M_Caoutchouc", (0.012, 0.018, 0.022), roughness=0.82)
reel_body = make_material("M_Moulinet_bleu", (0.018, 0.075, 0.12), metallic=0.68, roughness=0.27)
line_material = make_material("M_Fil_nylon", (0.68, 0.78, 0.82), metallic=0.08, roughness=0.34)

arm_data = bpy.data.armatures.new("Rig_Canne_a_peche")
rig = bpy.data.objects.new("Rig_Canne_a_peche", arm_data)
model_collection.objects.link(rig)
rig.show_in_front = True
arm_data.display_type = "WIRE"
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")

control_points = [
    Vector((0, 0, 0.85)),
    Vector((0, 0.02, 1.55)),
    Vector((0, 0.05, 2.25)),
    Vector((0, 0.09, 2.95)),
    Vector((0, 0.12, 3.60)),
]


def add_bone(name, head, tail, parent=None):
    bone = arm_data.edit_bones.new(name)
    bone.head = head
    bone.tail = tail
    if parent:
        bone.parent = arm_data.edit_bones[parent]
    return bone


add_bone("root", (0, 0, 0), (0, 0, 0.12))
add_bone("manche", (0, 0, 0.12), control_points[0], "root")
for index in range(4):
    add_bone(f"blanc_{index + 1:02d}", control_points[index], control_points[index + 1], "manche" if index == 0 else f"blanc_{index:02d}")
add_bone("moulinet", (0, -0.05, 0.62), (0, -0.35, 0.62), "manche")
add_bone("manivelle", (0, -0.46, 0.62), (0, -0.58, 0.62), "moulinet")
add_bone("fil_superieur", (0, 0.14, 3.60), (0, 0.14, 2.60), "blanc_04")
add_bone("hamecon", (0, 0.14, 2.60), (0, 0.14, 2.25), "fil_superieur")
bpy.ops.object.mode_set(mode="OBJECT")
rig.select_set(False)


def bind(obj, bone=None, weights=None):
    move_to_model(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    if weights is None:
        group = obj.vertex_groups.new(name=bone)
        group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    else:
        groups = {}
        for vertex_index, vertex_weights in enumerate(weights):
            for bone_name, value in vertex_weights.items():
                if value <= 0:
                    continue
                if bone_name not in groups:
                    groups[bone_name] = obj.vertex_groups.new(name=bone_name)
                groups[bone_name].add([vertex_index], value, "REPLACE")
    modifier = obj.modifiers.new("Armature", "ARMATURE")
    modifier.object = rig
    obj.parent = rig
    return obj


def finish_primitive(obj, name, material, bone):
    obj.name = name
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return bind(obj, bone)


def cylinder(name, start, end, radius, material, bone, radius_end=None, vertices=32):
    start = Vector(start)
    end = Vector(end)
    direction = end - start
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices,
        radius1=radius,
        radius2=radius if radius_end is None else radius_end,
        depth=direction.length,
        location=(start + end) * 0.5,
    )
    obj = bpy.context.object
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    return finish_primitive(obj, name, material, bone)


def sphere(name, location, scale, material, bone):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=location)
    obj = bpy.context.object
    obj.scale = scale
    return finish_primitive(obj, name, material, bone)


def torus(name, location, major_radius, minor_radius, material, bone, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=48,
        minor_segments=12,
        location=location,
        rotation=rotation,
        major_radius=major_radius,
        minor_radius=minor_radius,
    )
    return finish_primitive(bpy.context.object, name, material, bone)


def catmull_rom(points, parameter):
    index = min(int(parameter), len(points) - 2)
    t = parameter - index
    p0 = points[max(index - 1, 0)]
    p1 = points[index]
    p2 = points[index + 1]
    p3 = points[min(index + 2, len(points) - 1)]
    return 0.5 * (
        2 * p1
        + (-p0 + p2) * t
        + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
        + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t
    )


def blank_weights(parameter):
    segment = min(int(parameter), 3)
    fraction = parameter - segment
    current = f"blanc_{segment + 1:02d}"
    if segment == 0 and fraction == 0:
        return {current: 1.0}
    if segment == 3 and fraction == 1:
        return {current: 1.0}
    weight = 0.5 + 0.5 * math.sin(math.pi * fraction)
    if fraction <= 0.5:
        if segment == 0:
            return {current: 1.0}
        return {current: weight, f"blanc_{segment:02d}": 1 - weight}
    if segment == 3:
        return {current: 1.0}
    return {current: weight, f"blanc_{segment + 2:02d}": 1 - weight}


def create_blank():
    sides = 20
    rings = 80
    vertices = []
    faces = []
    uvs = []
    weights = []
    for ring in range(rings + 1):
        parameter = 4 * ring / rings
        position = catmull_rom(control_points, parameter)
        before = catmull_rom(control_points, max(0, parameter - 0.002))
        after = catmull_rom(control_points, min(4, parameter + 0.002))
        tangent = (after - before).normalized()
        side = tangent.cross(Vector((0, 1, 0))).normalized()
        other = tangent.cross(side).normalized()
        radius = 0.035 * (1 - parameter / 4) + 0.008 * (parameter / 4)
        ring_weights = blank_weights(parameter)
        for side_index in range(sides):
            angle = 2 * math.pi * side_index / sides
            vertex = position + radius * (side * math.cos(angle) + other * math.sin(angle))
            vertices.append(tuple(vertex))
            uvs.append((side_index / sides, parameter / 4))
            weights.append(ring_weights)
    for ring in range(rings):
        for side_index in range(sides):
            next_side = (side_index + 1) % sides
            a = ring * sides + side_index
            b = ring * sides + next_side
            c = (ring + 1) * sides + next_side
            d = (ring + 1) * sides + side_index
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(sides))))
    faces.append(tuple(rings * sides + side_index for side_index in range(sides)))
    mesh = bpy.data.meshes.new("Blanc_carbone_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        uv_layer.data[loop.index].uv = uvs[loop.vertex_index]
    obj = bpy.data.objects.new("Blanc_carbone", mesh)
    model_collection.objects.link(obj)
    obj.data.materials.append(carbon)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    return bind(obj, weights=weights)


def point_at_z(z):
    for index in range(len(control_points) - 1):
        start = control_points[index]
        end = control_points[index + 1]
        if start.z <= z <= end.z:
            factor = (z - start.z) / (end.z - start.z)
            return start.lerp(end, factor)
    return control_points[0] if z < control_points[0].z else control_points[-1]


def bone_at_z(z):
    if z < 1.55:
        return "blanc_01"
    if z < 2.25:
        return "blanc_02"
    if z < 2.95:
        return "blanc_03"
    return "blanc_04"


cylinder("Embout", (0, 0, 0.08), (0, 0, 0.15), 0.065, rubber, "manche", radius_end=0.06)
cylinder("Manche_liege", (0, 0, 0.14), (0, 0, 0.86), 0.055, cork, "manche", radius_end=0.047, vertices=48)
sphere("Manche_arrondi_bas", (0, 0, 0.15), (0.055, 0.055, 0.035), cork, "manche")
sphere("Manche_arrondi_haut", (0, 0, 0.85), (0.047, 0.047, 0.03), cork, "manche")
for index in range(9):
    z = 0.20 + index * 0.065
    torus(f"Liege_rainure_{index + 1:02d}", (0, 0, z), 0.054, 0.0018, cork, "manche")
cylinder("Siege_moulinet", (0, 0, 0.52), (0, 0, 0.82), 0.049, carbon, "manche", vertices=48)
for z in (0.52, 0.82):
    torus(f"Anneau_siege_{z:.2f}", (0, 0, z), 0.05, 0.006, metal, "manche")
create_blank()
sphere("Pointe_blanc", control_points[-1], (0.009, 0.009, 0.018), carbon, "blanc_04")
cylinder("Embase_blanc", (0, 0, 0.82), (0, 0.005, 0.94), 0.039, carbon, "blanc_01", radius_end=0.034)

guide_centers = []
for index, z in enumerate((1.20, 1.65, 2.10, 2.55, 3.00, 3.43)):
    point = point_at_z(z)
    center = point + Vector((0, 0.055, 0))
    guide_centers.append(center)
    bone = bone_at_z(z)
    radius = 0.036 - index * 0.0035
    cylinder(f"Pied_anneau_{index + 1}", point, center, 0.004, metal, bone, vertices=16)
    torus(f"Anneau_{index + 1}", center, radius, 0.0038, metal, bone)
    blank_radius = 0.035 * (1 - (z - 0.85) / 2.75) + 0.008 * ((z - 0.85) / 2.75)
    torus(f"Fil_rouge_{index + 1}", point, blank_radius + 0.003, 0.003, wrap, bone)

cylinder("Fil_moulinet", (0, -0.34, 0.76), guide_centers[0], 0.0015, line_material, "moulinet", vertices=12)
for index in range(len(guide_centers) - 1):
    cylinder(
        f"Fil_anneaux_{index + 1}",
        guide_centers[index],
        guide_centers[index + 1],
        0.0015,
        line_material,
        bone_at_z(guide_centers[index].z),
        vertices=12,
    )
cylinder("Fil_pointe", guide_centers[-1], (0, 0.14, 3.60), 0.0015, line_material, "blanc_04", vertices=12)
cylinder("Fil_descendant", (0, 0.14, 3.60), (0, 0.14, 2.60), 0.0015, line_material, "fil_superieur", vertices=12)
cylinder("Fil_hamecon", (0, 0.14, 2.60), (0, 0.14, 2.25), 0.0015, line_material, "hamecon", vertices=12)

cylinder("Pied_moulinet", (0, 0, 0.62), (0, -0.18, 0.62), 0.025, metal, "moulinet")
sphere("Corps_moulinet", (0, -0.20, 0.62), (0.14, 0.11, 0.16), reel_body, "moulinet")
cylinder("Bobine", (0, -0.27, 0.62), (0, -0.43, 0.62), 0.105, metal, "moulinet", vertices=48)
torus("Bord_bobine", (0, -0.43, 0.62), 0.105, 0.012, metal, "moulinet", rotation=(math.pi / 2, 0, 0))
torus("Fil_bobine", (0, -0.35, 0.62), 0.096, 0.018, line_material, "moulinet", rotation=(math.pi / 2, 0, 0))
torus("Arc_moulinet", (0, -0.44, 0.62), 0.13, 0.005, metal, "moulinet", rotation=(math.pi / 2, 0, 0))
cylinder("Axe_manivelle", (0, -0.43, 0.62), (0, -0.52, 0.62), 0.018, metal, "manivelle")
cylinder("Bras_manivelle", (0, -0.52, 0.62), (0.12, -0.52, 0.78), 0.014, metal, "manivelle")
cylinder("Bouton_manivelle", (0.12, -0.52, 0.78), (0.12, -0.60, 0.78), 0.032, rubber, "manivelle")
cylinder("Bouton_frein", (0, -0.20, 0.78), (0, -0.20, 0.88), 0.035, metal, "moulinet")

hook_points = [
    Vector((0, 0.14, 2.25)),
    Vector((0, 0.14, 2.14)),
    Vector((0, 0.14, 2.07)),
    Vector((0.035, 0.14, 2.03)),
    Vector((0.07, 0.14, 2.06)),
    Vector((0.08, 0.14, 2.12)),
    Vector((0.08, 0.14, 2.17)),
]
for index in range(len(hook_points) - 1):
    cylinder(f"Hamecon_{index + 1}", hook_points[index], hook_points[index + 1], 0.005, metal, "hamecon", vertices=16)
cylinder("Pique_hamecon", hook_points[-1], (0.08, 0.14, 2.21), 0.005, metal, "hamecon", radius_end=0.001, vertices=16)
torus("Oeil_hamecon", (0, 0.14, 2.25), 0.012, 0.003, metal, "hamecon", rotation=(math.pi / 2, 0, 0))


def new_action(name):
    rig.animation_data_create()
    for pose_bone in rig.pose.bones:
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = (0, 0, 0)
        pose_bone.location = (0, 0, 0)
        pose_bone.scale = (1, 1, 1)
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    rig.animation_data.action = action
    return action


def key_rotation(bone, frame, rotation):
    pose_bone = rig.pose.bones[bone]
    pose_bone.rotation_euler = rotation
    pose_bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone)


def key_location(bone, frame, location):
    pose_bone = rig.pose.bones[bone]
    pose_bone.location = location
    pose_bone.keyframe_insert(data_path="location", frame=frame, group=bone)


idle = new_action("Repos")
for frame in (1, 31, 61, 91, 121):
    phase = (frame - 1) / 120 * 2 * math.pi
    key_rotation("blanc_02", frame, (0.018 * math.sin(phase), 0, 0.008 * math.sin(phase)))
    key_rotation("blanc_03", frame, (0.026 * math.sin(phase + 0.4), 0, 0.012 * math.sin(phase)))
    key_rotation("blanc_04", frame, (0.035 * math.sin(phase + 0.8), 0, 0.015 * math.sin(phase)))
    key_rotation("fil_superieur", frame, (0.07 * math.sin(phase + 1.2), 0, 0.04 * math.sin(phase)))
    key_rotation("hamecon", frame, (0.09 * math.sin(phase + 1.6), 0, 0.06 * math.sin(phase)))

lance = new_action("Lancer")
frames = (1, 15, 30, 45, 60, 80, 100)
handle_values = (0, -0.25, 0.35, 0.55, 0.15, 0, 0)
blank_1_values = (0, 0.12, -0.18, 0.28, 0.12, 0, 0)
blank_2_values = (0, 0.20, -0.32, 0.42, 0.18, 0, 0)
blank_3_values = (0, 0.28, -0.45, 0.55, 0.24, 0, 0)
blank_4_values = (0, 0.35, -0.55, 0.65, 0.30, 0, 0)
line_values = (0, 0.35, -0.75, 0.55, 0.20, 0, 0)
for index, frame in enumerate(frames):
    key_rotation("manche", frame, (handle_values[index], 0, 0))
    key_rotation("blanc_01", frame, (blank_1_values[index], 0, 0))
    key_rotation("blanc_02", frame, (blank_2_values[index], 0, 0))
    key_rotation("blanc_03", frame, (blank_3_values[index], 0, 0))
    key_rotation("blanc_04", frame, (blank_4_values[index], 0, 0))
    key_rotation("fil_superieur", frame, (line_values[index], 0, 0))
    key_rotation("hamecon", frame, (line_values[index] * 1.3, 0, 0))
    key_location("hamecon", frame, (0, 0, -0.08 * math.sin(index / 6 * math.pi)))

enroulement = new_action("Enroulement")
for index, frame in enumerate((1, 16, 31, 46, 61)):
    phase = index * math.pi / 2
    key_rotation("manivelle", frame, (0, phase, 0))
    key_rotation("blanc_03", frame, (0.018 * math.sin(phase), 0, 0))
    key_rotation("blanc_04", frame, (0.025 * math.sin(phase + 0.5), 0, 0))
    key_rotation("fil_superieur", frame, (0.035 * math.sin(phase), 0, 0))

for action in (idle, lance, enroulement):
    try:
        for fcurve in action.fcurves:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = "LINEAR" if action == enroulement else "BEZIER"
    except (AttributeError, RuntimeError):
        pass

rig.animation_data.action = idle
scene.frame_set(1)
bpy.ops.object.select_all(action="DESELECT")
for obj in model_collection.objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = rig

blend_path = OUT / "Canne_a_peche.blend"
glb_path = OUT / "Canne_a_peche.glb"
fbx_path = OUT / "Canne_a_peche.fbx"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
bpy.ops.export_scene.gltf(
    filepath=str(glb_path),
    export_format="GLB",
    use_selection=True,
    export_apply=False,
    export_animations=True,
    export_animation_mode="ACTIONS",
    export_skins=True,
)
bpy.ops.export_scene.fbx(
    filepath=str(fbx_path),
    use_selection=True,
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_NONE",
    use_mesh_modifiers=True,
    add_leaf_bones=False,
    bake_anim=True,
    bake_anim_use_all_actions=True,
    bake_anim_use_nla_strips=False,
    bake_anim_force_startend_keying=True,
    path_mode="COPY",
    embed_textures=True,
)

readme = """# Canne à pêche 3D

Asset original créé avec Blender 4.5.3 LTS.

## Contenu

- `Canne_a_peche.blend` : scène Blender complète, squelette, actions et textures incorporées.
- `Canne_a_peche.glb` : modèle GLB avec peau, matériaux, textures et animations.
- `Canne_a_peche.fbx` : modèle FBX avec squelette, animations et textures incorporées.
- `textures/` : textures PNG utilisées par les matériaux.
- `apercu.png` : aperçu du modèle, si le rendu a pu être généré.

## Rig

Le squelette `Rig_Canne_a_peche` comprend la racine, le manche, quatre sections du blanc, le moulinet, la manivelle, le fil descendant et l'hameçon.

## Animations

- `Repos` : images 1 à 121, mouvement discret du blanc et du fil.
- `Lancer` : images 1 à 100, mouvement de lancer avec flexion du blanc.
- `Enroulement` : images 1 à 61, rotation de la manivelle et vibration légère du blanc.

La scène utilise le système métrique et 30 images par seconde. Les textures sont également incorporées dans les fichiers Blender, GLB et FBX.
"""
(OUT / "LISEZMOI.md").write_text(readme, encoding="utf-8")

try:
    bpy.ops.object.camera_add(location=(4.2, -6.5, 2.5))
    camera = bpy.context.object
    camera.name = "Camera_apercu"
    camera.rotation_euler = (Vector((0, 0, 1.8)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 55
    scene.camera = camera
    for name, location, energy, size in (
        ("Cle", (2, -3, 5), 900, 4),
        ("Remplissage", (-3, -1, 3), 650, 3),
        ("Contre", (0, 4, 4), 1000, 3),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = f"Lumiere_{name}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.rotation_euler = (Vector((0, 0, 1.8)) - light.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.render.resolution_x = 700
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(OUT / "apercu.png")
    scene.world.color = (0.08, 0.08, 0.08)
    bpy.ops.render.render(write_still=True)
except Exception as error:
    print(f"APERCU_ECHEC: {error}")

archive_path = ROOT / "livrables" / "Canne_a_peche_3D.zip"
with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            archive.write(path, Path("Canne_a_peche_3D") / path.relative_to(OUT))

print("LIVRABLES")
for path in (blend_path, glb_path, fbx_path, archive_path):
    print(path, path.stat().st_size)
print("OBJECTS", len(model_collection.objects))
print("BONES", len(arm_data.bones))
print("ACTIONS", [action.name for action in bpy.data.actions])
print("IMAGES", [(image.name, bool(image.packed_file)) for image in bpy.data.images if image.type == "IMAGE"])
