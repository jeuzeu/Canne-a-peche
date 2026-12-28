import math
import zipfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "livrables" / "Appats_leurres_3D"
TEXTURES = OUT / "textures"
INDIVIDUELS = OUT / "Individuels"
TEXTURES.mkdir(parents=True, exist_ok=True)
INDIVIDUELS.mkdir(parents=True, exist_ok=True)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for blocks in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.materials, bpy.data.images, bpy.data.actions, bpy.data.collections):
    for block in list(blocks):
        if block.users == 0:
            blocks.remove(block)

scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "METERS"
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = 61


def make_texture(name, base, kind, seed):
    size = 512
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size]
    noise = rng.random((size, size))
    pixels = np.ones((size, size, 4), dtype=np.float32)
    if kind == "scales":
        scale_pattern = 0.09 * np.sin(x * 0.22) * np.sin(y * 0.22)
        gradient = 0.12 * (y / size - 0.5)
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + scale_pattern + gradient + (noise - 0.5) * 0.07
    elif kind == "hammered":
        hammered = 0.08 * np.sin(x * 0.31 + np.sin(y * 0.17)) * np.sin(y * 0.29)
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + hammered + (noise - 0.5) * 0.04
    elif kind == "stripes":
        stripes = ((x + y) % 96) < 28
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + (noise - 0.5) * 0.06
        pixels[stripes, 0] = 0.82
        pixels[stripes, 1] = 0.48
        pixels[stripes, 2] = 0.08
    else:
        grain = 0.055 * np.sin(x * 0.4) * np.sin(y * 0.4)
        for channel in range(3):
            pixels[:, :, channel] = base[channel] + grain + (noise - 0.5) * 0.12
    pixels[:, :, :3] = np.clip(pixels[:, :, :3], 0, 1)
    image = bpy.data.images.new(name, width=size, height=size, alpha=True)
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw = str(TEXTURES / f"{name}.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    return image


crank_image = make_texture("textile_crankbait_orange", (0.82, 0.20, 0.035), "scales", 101)
shad_image = make_texture("textile_shad_argent", (0.30, 0.48, 0.58), "scales", 102)
spoon_image = make_texture("textile_cuillere_martele", (0.58, 0.62, 0.68), "hammered", 103)
lead_image = make_texture("textile_plomb", (0.12, 0.13, 0.15), "grain", 104)
spinner_image = make_texture("textile_spinner_or", (0.55, 0.32, 0.06), "stripes", 105)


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


crank_material = make_material("M_Crankbait_orange", (0.82, 0.20, 0.035), metallic=0.18, roughness=0.34, image=crank_image)
shad_material = make_material("M_Shad_argent", (0.30, 0.48, 0.58), metallic=0.42, roughness=0.30, image=shad_image)
spoon_material = make_material("M_Cuillere_martele", (0.58, 0.62, 0.68), metallic=0.88, roughness=0.20, image=spoon_image)
lead_material = make_material("M_Plomb", (0.12, 0.13, 0.15), metallic=0.72, roughness=0.42, image=lead_image)
spinner_material = make_material("M_Spinner_or", (0.55, 0.32, 0.06), metallic=0.82, roughness=0.22, image=spinner_image)
metal = make_material("M_Hameçons_inox", (0.48, 0.52, 0.58), metallic=0.92, roughness=0.18)
black = make_material("M_Noir", (0.008, 0.010, 0.014), roughness=0.36)
white = make_material("M_Blanc", (0.88, 0.90, 0.92), roughness=0.28)
blue_plastic = make_material("M_Lèvre_bleue", (0.025, 0.16, 0.32), metallic=0.15, roughness=0.28)
soft_tail = make_material("M_Queue_souple", (0.16, 0.36, 0.46), metallic=0.05, roughness=0.48)


def move_to_collection(obj, collection):
    for current in list(obj.users_collection):
        current.objects.unlink(obj)
    collection.objects.link(obj)


def create_rig(collection, prefix):
    arm_data = bpy.data.armatures.new(f"Rig_{prefix}")
    rig = bpy.data.objects.new(f"Rig_{prefix}", arm_data)
    collection.objects.link(rig)
    rig.show_in_front = True
    arm_data.display_type = "WIRE"
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    root = arm_data.edit_bones.new(f"{prefix}_root")
    root.head = (-0.45, 0, 0)
    root.tail = (0, 0, 0)
    spine = arm_data.edit_bones.new(f"{prefix}_spine")
    spine.head = (0, 0, 0)
    spine.tail = (0.25, 0, 0)
    spine.parent = root
    tail = arm_data.edit_bones.new(f"{prefix}_tail")
    tail.head = (0.25, 0, 0)
    tail.tail = (0.62, 0, 0)
    tail.parent = spine
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.select_set(False)
    return rig


def bind(obj, collection, rig, bone=None):
    move_to_collection(obj, collection)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    group = obj.vertex_groups.new(name=bone)
    group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    modifier = obj.modifiers.new("Armature", "ARMATURE")
    modifier.object = rig
    obj.parent = rig
    return obj


def finish_primitive(obj, name, material, collection, rig, bone):
    obj.name = name
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return bind(obj, collection, rig, bone)


def sphere(name, location, scale, material, collection, rig, bone, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.scale = scale
    return finish_primitive(obj, name, material, collection, rig, bone)


def cylinder(name, start, end, radius, material, collection, rig, bone, radius_end=None, vertices=24):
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
    return finish_primitive(obj, name, material, collection, rig, bone)


def torus(name, location, major_radius, minor_radius, material, collection, rig, bone, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=40,
        minor_segments=10,
        location=location,
        rotation=rotation,
        major_radius=major_radius,
        minor_radius=minor_radius,
    )
    return finish_primitive(bpy.context.object, name, material, collection, rig, bone)


def cube(name, location, scale, material, collection, rig, bone, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.scale = scale
    bevel = obj.modifiers.new("Bords_adoucis", "BEVEL")
    bevel.width = 0.015
    bevel.segments = 3
    return finish_primitive(obj, name, material, collection, rig, bone)


def fin(name, points, material, collection, rig, bone, thickness=0.008):
    vertices = []
    for y in (-thickness, thickness):
        vertices.extend((x, y, z) for x, y, z in points)
    count = len(points)
    faces = [tuple(range(count)), tuple(reversed(range(count, count * 2)))]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, next_index + count, index + count))
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        vertex = mesh.vertices[loop.vertex_index].co
        uv_layer.data[loop.index].uv = (vertex.x + 0.5, vertex.z + 0.5)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    return bind(obj, collection, rig, bone)


def eyes(prefix, collection, rig, x=-0.30, y=0.13, z=0.07, scale=0.035):
    for side in (-1, 1):
        sphere(f"{prefix}_oeil_blanc_{side}", (x, side * y, z), (scale, scale * 0.45, scale), white, collection, rig, f"{prefix}_root")
        sphere(f"{prefix}_oeil_noir_{side}", (x - 0.008, side * (y + 0.018), z), (scale * 0.48, scale * 0.25, scale * 0.48), black, collection, rig, f"{prefix}_root")


def treble(prefix, index, center, collection, rig, bone, size=1.0):
    center = Vector(center)
    for prong in range(3):
        angle = prong * 2 * math.pi / 3
        direction = Vector((math.cos(angle), math.sin(angle), 0))
        start = center
        middle = center + direction * 0.035 * size + Vector((0, 0, -0.07 * size))
        end = center + direction * 0.065 * size + Vector((0, 0, -0.15 * size))
        cylinder(f"{prefix}_hamecon_{index}_{prong}_1", start, middle, 0.005 * size, metal, collection, rig, bone, vertices=12)
        cylinder(f"{prefix}_hamecon_{index}_{prong}_2", middle, end, 0.005 * size, metal, collection, rig, bone, radius_end=0.001, vertices=12)
    torus(f"{prefix}_anneau_hamecon_{index}", center + Vector((0, 0, 0.025 * size)), 0.018 * size, 0.004 * size, metal, collection, rig, bone, rotation=(math.pi / 2, 0, 0))


def new_action(rig, prefix):
    rig.animation_data_create()
    for pose_bone in rig.pose.bones:
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = (0, 0, 0)
        pose_bone.location = (0, 0, 0)
    action = bpy.data.actions.new(f"Nage_{prefix}")
    action.use_fake_user = True
    rig.animation_data.action = action
    return action


def key_rotation(rig, bone, frame, rotation):
    pose_bone = rig.pose.bones[bone]
    pose_bone.rotation_euler = rotation
    pose_bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone)


def animate_rig(rig, prefix):
    action = new_action(rig, prefix)
    for index, frame in enumerate((1, 16, 31, 46, 61)):
        phase = index * math.pi / 2
        key_rotation(rig, f"{prefix}_root", frame, (0.025 * math.sin(phase), 0, 0.04 * math.sin(phase)))
        key_rotation(rig, f"{prefix}_spine", frame, (0, 0, 0.14 * math.sin(phase + 0.4)))
        key_rotation(rig, f"{prefix}_tail", frame, (0, 0, 0.32 * math.sin(phase + 0.8)))
    rig.animation_data.action = None
    track = rig.animation_data.nla_tracks.new()
    track.name = f"Nage_{prefix}"
    track.strips.new(track.name, 1, action)
    return action


def build_crankbait(collection, rig, prefix):
    sphere("Crankbait_corps", (0, 0, 0), (0.42, 0.16, 0.20), crank_material, collection, rig, f"{prefix}_spine")
    sphere("Crankbait_ventre", (-0.03, 0, -0.07), (0.32, 0.14, 0.12), shad_material, collection, rig, f"{prefix}_root")
    cube("Crankbait_lèvre", (-0.47, 0, -0.13), (0.20, 0.24, 0.035), blue_plastic, collection, rig, f"{prefix}_root", rotation=(0, -0.35, 0))
    eyes(prefix, collection, rig)
    fin("Crankbait_queue", [(0.34, 0, 0), (0.62, 0, 0.20), (0.55, 0, 0), (0.62, 0, -0.20)], crank_material, collection, rig, f"{prefix}_tail")
    fin("Crankbait_dos", [(-0.10, 0, 0.16), (0.16, 0, 0.30), (0.24, 0, 0.15)], blue_plastic, collection, rig, f"{prefix}_spine")
    treble(prefix, 1, (-0.18, 0, -0.20), collection, rig, f"{prefix}_root", 0.85)
    treble(prefix, 2, (0.28, 0, -0.16), collection, rig, f"{prefix}_tail", 0.85)


def build_spinner(collection, rig, prefix):
    sphere("Spinner_corps", (0.05, 0, 0), (0.34, 0.10, 0.12), spinner_material, collection, rig, f"{prefix}_spine")
    cylinder("Spinner_tige", (-0.48, 0, 0), (0.48, 0, 0), 0.008, metal, collection, rig, f"{prefix}_root")
    sphere("Spinner_lame", (-0.08, 0.13, 0.06), (0.28, 0.025, 0.16), spinner_material, collection, rig, f"{prefix}_spine", rotation=(0.25, 0, -0.20))
    fin("Spinner_queue", [(0.34, 0, 0), (0.55, 0, 0.13), (0.50, 0, 0), (0.55, 0, -0.13)], spinner_material, collection, rig, f"{prefix}_tail")
    eyes(prefix, collection, rig, x=-0.20, y=0.09, z=0.05, scale=0.026)
    treble(prefix, 1, (0.38, 0, -0.14), collection, rig, f"{prefix}_tail", 0.9)


def build_shad(collection, rig, prefix):
    sphere("Shad_corps", (0, 0, 0), (0.40, 0.13, 0.18), shad_material, collection, rig, f"{prefix}_spine")
    sphere("Shad_tete", (-0.34, 0, 0), (0.16, 0.12, 0.15), shad_material, collection, rig, f"{prefix}_root")
    eyes(prefix, collection, rig, x=-0.34, y=0.11, z=0.06, scale=0.030)
    fin("Shad_queue", [(0.32, 0, 0), (0.66, 0, 0.24), (0.56, 0, 0), (0.66, 0, -0.24)], soft_tail, collection, rig, f"{prefix}_tail", thickness=0.006)
    fin("Shad_dos", [(-0.12, 0, 0.15), (0.15, 0, 0.29), (0.25, 0, 0.14)], soft_tail, collection, rig, f"{prefix}_spine", thickness=0.006)
    cylinder("Shad_tête_plomb", (-0.48, 0, -0.02), (-0.34, 0, -0.02), 0.07, lead_material, collection, rig, f"{prefix}_root", radius_end=0.10)
    treble(prefix, 1, (-0.36, 0, -0.14), collection, rig, f"{prefix}_root", 0.8)


def build_spoon(collection, rig, prefix):
    sphere("Cuillere_lame", (0, 0, 0), (0.46, 0.035, 0.22), spoon_material, collection, rig, f"{prefix}_spine", rotation=(0.18, 0, 0))
    cylinder("Cuillere_tige", (-0.52, 0, 0), (0.52, 0, 0), 0.007, metal, collection, rig, f"{prefix}_root")
    torus("Cuillere_pivot", (0.50, 0, 0), 0.035, 0.007, metal, collection, rig, f"{prefix}_tail", rotation=(math.pi / 2, 0, 0))
    treble(prefix, 1, (0.52, 0, -0.10), collection, rig, f"{prefix}_tail", 1.0)
    fin("Cuillere_queue", [(0.42, 0, 0), (0.58, 0, 0.08), (0.58, 0, -0.08)], spinner_material, collection, rig, f"{prefix}_tail", thickness=0.004)


def build_jig(collection, rig, prefix):
    sphere("Jig_tête_plomb", (-0.34, 0, 0), (0.17, 0.14, 0.16), lead_material, collection, rig, f"{prefix}_root")
    sphere("Jig_corps_souple", (0.05, 0, 0), (0.34, 0.11, 0.14), shad_material, collection, rig, f"{prefix}_spine")
    eyes(prefix, collection, rig, x=-0.38, y=0.12, z=0.06, scale=0.028)
    fin("Jig_queue", [(0.30, 0, 0), (0.66, 0, 0.22), (0.56, 0, 0), (0.66, 0, -0.22)], soft_tail, collection, rig, f"{prefix}_tail", thickness=0.006)
    fin("Jig_dos", [(-0.05, 0, 0.12), (0.18, 0, 0.24), (0.26, 0, 0.11)], soft_tail, collection, rig, f"{prefix}_spine", thickness=0.006)
    cylinder("Jig_hamecon_tige", (-0.36, 0, -0.12), (-0.36, 0, -0.30), 0.007, metal, collection, rig, f"{prefix}_root")
    cylinder("Jig_hamecon_courbe", (-0.36, 0, -0.30), (-0.24, 0, -0.34), 0.007, metal, collection, rig, f"{prefix}_root")
    cylinder("Jig_hamecon_pointe", (-0.24, 0, -0.34), (-0.22, 0, -0.26), 0.007, metal, collection, rig, f"{prefix}_root", radius_end=0.001)


specs = [
    ("01_Crankbait", "cb", build_crankbait),
    ("02_Spinner", "sp", build_spinner),
    ("03_Shad", "sh", build_shad),
    ("04_Cuillere", "cu", build_spoon),
    ("05_Jig", "ji", build_jig),
]

all_collections = []
all_rigs = []
all_actions = []
for index, (slug, prefix, builder) in enumerate(specs):
    collection = bpy.data.collections.new(slug)
    scene.collection.children.link(collection)
    rig = create_rig(collection, prefix)
    builder(collection, rig, prefix)
    action = animate_rig(rig, prefix)
    all_collections.append(collection)
    all_rigs.append(rig)
    all_actions.append(action)
    individual_dir = INDIVIDUELS / slug
    individual_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in collection.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(
        filepath=str(individual_dir / f"{slug}.glb"),
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_skins=True,
    )
    bpy.ops.export_scene.fbx(
        filepath=str(individual_dir / f"{slug}.fbx"),
        use_selection=True,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=True,
        bake_anim_force_startend_keying=True,
        path_mode="COPY",
        embed_textures=True,
    )
    datablocks = set(collection.objects)
    datablocks.add(collection)
    datablocks.add(rig.data)
    datablocks.add(action)
    for obj in collection.objects:
        if obj.type == "MESH":
            datablocks.add(obj.data)
    datablocks.update(bpy.data.materials)
    datablocks.update(bpy.data.images)
    bpy.data.libraries.write(str(individual_dir / f"{slug}.blend"), datablocks, compress=True)
    rig.location = (0, (index - 2) * 1.05, 0)

bpy.ops.object.select_all(action="DESELECT")
for collection in all_collections:
    for obj in collection.objects:
        obj.select_set(True)
bpy.context.view_layer.objects.active = all_rigs[0]
scene.frame_set(1)

combined_blend = OUT / "Appats_leurres_3D.blend"
combined_glb = OUT / "Appats_leurres_3D.glb"
combined_fbx = OUT / "Appats_leurres_3D.fbx"
bpy.ops.wm.save_as_mainfile(filepath=str(combined_blend))
bpy.ops.export_scene.gltf(
    filepath=str(combined_glb),
    export_format="GLB",
    use_selection=True,
    export_apply=False,
    export_animations=True,
    export_animation_mode="NLA_TRACKS",
    export_skins=True,
)
bpy.ops.export_scene.fbx(
    filepath=str(combined_fbx),
    use_selection=True,
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_NONE",
    use_mesh_modifiers=True,
    add_leaf_bones=False,
    bake_anim=True,
    bake_anim_use_all_actions=False,
    bake_anim_use_nla_strips=True,
    bake_anim_force_startend_keying=True,
    path_mode="COPY",
    embed_textures=True,
)

readme = """# Cinq appâts et leurres 3D

Cinq modèles originaux créés avec Blender 4.5.3 LTS :

1. `01_Crankbait` : leurre à nage avec lèvre, yeux, nageoires et hameçons triples.
2. `02_Spinner` : leurre avec lame tournante, tige métallique et hameçon triple.
3. `03_Shad` : leurre souple argenté avec queue et tête plomb.
4. `04_Cuillere` : cuillère martelée avec pivot et hameçon triple.
5. `05_Jig` : tête plomb et corps souple avec queue animée.

## Contenu

- `Appats_leurres_3D.blend`, `.glb` et `.fbx` : les cinq leurres réunis dans une même scène.
- `Individuels/` : un dossier par leurre avec ses fichiers `.blend`, `.glb` et `.fbx`.
- `textures/` : les textures PNG utilisées par les matériaux.
- `apercu.png` : aperçu des cinq leurres.

## Rig et animation

Chaque leurre possède son propre squelette à trois os et une action NLA nommée `Nage_<nom>`, sur 61 images à 30 images par seconde. Les textures sont incorporées dans les fichiers Blender, GLB et FBX.
"""
(OUT / "LISEZMOI.md").write_text(readme, encoding="utf-8")

try:
    bpy.ops.object.camera_add(location=(4.5, -7.5, 4.0))
    camera = bpy.context.object
    camera.name = "Camera_apercu"
    target = Vector((0, 0, 0))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 52
    scene.camera = camera
    for name, location, energy, size in (
        ("Cle", (2, -4, 5), 1000, 4),
        ("Remplissage", (-3, 1, 3), 750, 3),
        ("Contre", (0, 5, 4), 1100, 3),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = f"Lumiere_{name}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.rotation_euler = (target - light.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(OUT / "apercu.png")
    scene.world.color = (0.08, 0.08, 0.08)
    bpy.ops.render.render(write_still=True)
except Exception as error:
    print(f"APERCU_ECHEC: {error}")

archive_path = ROOT / "livrables" / "Appats_leurres_3D.zip"
with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            archive.write(path, Path("Appats_leurres_3D") / path.relative_to(OUT))

print("LIVRABLES")
for path in (combined_blend, combined_glb, combined_fbx, archive_path):
    print(path, path.stat().st_size)
print("COLLECTIONS", [collection.name for collection in all_collections])
print("RIGS", [(rig.name, len(rig.data.bones)) for rig in all_rigs])
print("ACTIONS", [action.name for action in all_actions])
print("IMAGES", [(image.name, bool(image.packed_file)) for image in bpy.data.images if image.type == "IMAGE"])
