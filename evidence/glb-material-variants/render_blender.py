"""Blender --background --factory-startup --python-exit-code 1 --python render_blender.py -- scene.json asset.glb output_directory"""
import hashlib
import json
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector

scene_file, asset, output = map(Path, sys.argv[sys.argv.index("--") + 1:])
source = json.loads(scene_file.read_text())
output.mkdir(parents=True, exist_ok=True)


def import_objects(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path.resolve()))
    objects = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        geometry = hashlib.sha256()
        for vertex in mesh.vertices:
            geometry.update(struct.pack("<3f", *vertex.co))
        for triangle in mesh.loop_triangles:
            geometry.update(struct.pack("<3I", *triangle.vertices))
        material = obj.material_slots[0].material
        shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        color = shader.inputs["Base Color"]
        if color.is_linked:
            multiply = color.links[0].from_node
            assert multiply.type == "MIX" and multiply.blend_type == "MULTIPLY"
            color = next(s for s in multiply.inputs if s.type == "RGBA" and s.enabled and not s.is_linked)
            assert all(tuple(c.color) == (1, 1, 1, 1) for c in mesh.color_attributes[0].data)
        objects[obj.name] = {
            "mesh_sha256": geometry.hexdigest(),
            "triangles": len(mesh.loop_triangles),
            "world_matrix": [list(row) for row in obj.matrix_world],
            "material": material.name,
            "color": list(color.default_value),
        }
    assert len(objects) == len(source["nodes"]) == 12
    for node in source["nodes"]:
        obj = objects[node["name"]]
        name = node["materials"][0]
        assert obj["material"] == name
        expected = source["materials"][name]["inputs"]["base_color"]
        assert max(abs(a-b) for a, b in zip(expected, obj["color"])) < 1e-6
        x, y, z = node["translation"]
        assert max(abs(row[3]-v) for row, v in zip(obj["world_matrix"], (x, -z, y))) < 1e-6
    return objects


def render(path):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.seed = 19
    scene.render.resolution_x = 840
    scene.render.resolution_y = 560
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -.45
    scene.world = bpy.data.worlds.new("Studio ambient")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.23, .25, .30, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .45
    target = Vector((1.8, 0, 1.2))

    def aim(obj):
        obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.camera_add(location=(1.8, -10, 1.2))
    camera = bpy.context.object
    aim(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 5.75
    for location, power, size in [((-2, -4, 5.5), 550, 4), ((5, -3, 3), 310, 3)]:
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.data.energy = power
        light.data.shape = "DISK"
        light.data.size = size
        aim(light)

    bpy.ops.mesh.primitive_plane_add(size=30, location=(1.8, .7, 1.2), rotation=(1.57079632679, 0, 0))
    backdrop = bpy.data.materials.new("Matte backdrop")
    backdrop.use_nodes = True
    shader = next(n for n in backdrop.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (.035, .045, .065, 1)
    shader.inputs["Roughness"].default_value = .92
    bpy.context.object.data.materials.append(backdrop)
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(path.resolve())
    bpy.ops.render.render(write_still=True)


objects = import_objects(asset)
render(output / "render.png")
(output / "blender-scene.json").write_text(json.dumps({
    "blender": bpy.app.version_string, "objects": objects
}, sort_keys=True, indent=2) + "\n")
