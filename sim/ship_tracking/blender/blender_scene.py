import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from sim.ship_tracking.blender import aerial_materials
from sim.ship_tracking.routes import FPS, RESOLUTION, ship_routes


ASSETS = Path.home() / '.cache/harbor-sentinel/models'


def add_water(aerial_assets):
    paint = bpy.data.materials.new('Harbor water')
    paint.use_nodes = True
    graph = paint.node_tree
    if aerial_assets:
        aerial_materials.water_material(graph, aerial_assets)
    else:
        baseline_water_material(graph)
    bpy.ops.mesh.primitive_plane_add(size=1800)
    water = bpy.context.object
    water.name = 'Water surface'
    water.data.materials.append(paint)


def baseline_water_material(graph):
    shader = graph.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = 0.18
    shader.inputs['IOR'].default_value = 1.333
    shader.inputs['Specular IOR Level'].default_value = 0.63
    texcoord = graph.nodes.new('ShaderNodeTexCoord')
    wind = graph.nodes.new('ShaderNodeVectorMath')
    wind.operation = 'MULTIPLY'
    wind.inputs[1].default_value = (0.95, 1.74, 1)
    graph.links.new(texcoord.outputs['Object'], wind.inputs[0])
    ripple = graph.nodes.new('ShaderNodeTexNoise')
    ripple.inputs['Scale'].default_value = 2.15
    ripple.inputs['Detail'].default_value = 4
    graph.links.new(wind.outputs[0], ripple.inputs['Vector'])
    colors = graph.nodes.new('ShaderNodeValToRGB')
    colors.color_ramp.elements[0].color = (0.011, 0.043, 0.047, 1)
    colors.color_ramp.elements[1].color = (0.036, 0.100, 0.104, 1)
    graph.links.new(ripple.outputs['Fac'], colors.inputs[0])
    graph.links.new(colors.outputs['Color'], shader.inputs['Base Color'])
    bump = graph.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.27
    bump.inputs['Distance'].default_value = 0.058
    graph.links.new(ripple.outputs['Fac'], bump.inputs['Height'])
    graph.links.new(bump.outputs['Normal'], shader.inputs['Normal'])


def foam_material():
    paint = bpy.data.materials.new('Broken propeller foam')
    paint.use_nodes = True
    graph = paint.node_tree
    graph.nodes.clear()
    uv = graph.nodes.new('ShaderNodeTexCoord')
    axes = graph.nodes.new('ShaderNodeSeparateXYZ')
    graph.links.new(uv.outputs['UV'], axes.inputs[0])
    grain = graph.nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 26
    grain.inputs['Detail'].default_value = 3
    graph.links.new(uv.outputs['UV'], grain.inputs['Vector'])
    patches = graph.nodes.new('ShaderNodeValToRGB')
    patches.color_ramp.elements[0].position = 0.39
    patches.color_ramp.elements[1].position = 0.68
    graph.links.new(grain.outputs['Fac'], patches.inputs[0])
    fade = graph.nodes.new('ShaderNodeMath')
    fade.operation = 'SUBTRACT'
    fade.inputs[0].default_value = 1
    graph.links.new(axes.outputs['Y'], fade.inputs[1])
    edge = graph.nodes.new('ShaderNodeMath')
    edge.operation = 'PINGPONG'
    edge.inputs[1].default_value = 0.5
    graph.links.new(axes.outputs['X'], edge.inputs[0])
    opacity = graph.nodes.new('ShaderNodeMath')
    opacity.operation = 'MULTIPLY'
    graph.links.new(fade.outputs[0], opacity.inputs[0])
    graph.links.new(edge.outputs[0], opacity.inputs[1])
    pattern = graph.nodes.new('ShaderNodeMath')
    pattern.operation = 'MULTIPLY'
    graph.links.new(opacity.outputs[0], pattern.inputs[0])
    graph.links.new(patches.outputs['Color'], pattern.inputs[1])
    mix = graph.nodes.new('ShaderNodeMixShader')
    white = graph.nodes.new('ShaderNodeBsdfDiffuse')
    white.inputs['Color'].default_value = (0.73, 0.80, 0.77, 1)
    graph.links.new(pattern.outputs[0], mix.inputs[0])
    graph.links.new(graph.nodes.new('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
    graph.links.new(white.outputs[0], mix.inputs[2])
    graph.links.new(mix.outputs[0], graph.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    return paint


def add_wake(carrier, length, paint):
    stern = -length/2 + 0.12
    mesh = bpy.data.meshes.new('Wake mesh')
    mesh.from_pydata([
        (-0.22, stern, 0.018), (0.22, stern, 0.018),
        (1.12, stern-length*0.62, 0.018), (-1.12, stern-length*0.62, 0.018),
    ], [], [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new()
    for index, value in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[index].uv = value
    wake = bpy.data.objects.new('Dispersing wake', mesh)
    bpy.context.collection.objects.link(wake)
    wake.parent = carrier
    wake.data.materials.append(paint)


def add_ship(path, label, length, draft, route, frames, foam, aerial_assets, heading_offset=0):
    previous = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects = set(bpy.data.objects) - previous
    bpy.context.view_layer.update()
    corners = [obj.matrix_world @ Vector(corner) for obj in objects if obj.type == 'MESH'
               for corner in obj.bound_box]
    if not corners:
        raise RuntimeError(f'No geometry imported from {path.name}')
    lo = Vector(tuple(min(point[i] for point in corners) for i in range(3)))
    hi = Vector(tuple(max(point[i] for point in corners) for i in range(3)))
    dimensions = hi - lo
    rotation = heading_offset + (math.pi / 2 if dimensions.x >= dimensions.y else 0.0)
    scale = length / max(dimensions.x, dimensions.y)
    center = Vector(((hi.x+lo.x)/2, (hi.y+lo.y)/2, lo.z))
    print(f'{label}: imported bounds {tuple(round(v, 3) for v in dimensions)}', flush=True)

    carrier = bpy.data.objects.new(label, None)
    bpy.context.collection.objects.link(carrier)
    alignment = bpy.data.objects.new(f'{label} mesh alignment', None)
    bpy.context.collection.objects.link(alignment)
    alignment.parent = carrier
    for obj in objects:
        if obj.parent not in objects:
            obj.parent = alignment
    alignment.rotation_euler.z = rotation
    alignment.scale = (scale,) * 3
    alignment.location = -(Matrix.Rotation(rotation, 3, 'Z') @ center) * scale
    if draft is None:
        draft = -lo.z * scale
    alignment.location.z -= draft
    if foam is not None:
        if aerial_assets:
            aerial_materials.add_wake(carrier, length, foam)
        else:
            add_wake(carrier, length, foam)

    x, start, end, yaw = route
    carrier.rotation_euler.z = yaw
    for frame, y in ((1, start), (frames, end)):
        carrier.location = (x, y, 0)
        carrier.keyframe_insert(data_path='location', frame=frame)
    for curve in carrier.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'
    return carrier, objects


def lighting_and_camera(scene, sky, rotation):
    world = bpy.data.worlds.new('Coastal daylight')
    world.use_nodes = True
    graph = world.node_tree
    environment = graph.nodes.new('ShaderNodeTexEnvironment')
    environment.image = bpy.data.images.load(str(sky), check_existing=True)
    mapping = graph.nodes.new('ShaderNodeMapping')
    mapping.inputs['Rotation'].default_value.z = math.radians(rotation)
    direction = graph.nodes.new('ShaderNodeVectorMath')
    direction.operation = 'SCALE'
    direction.inputs['Scale'].default_value = -1
    graph.links.new(graph.nodes.new('ShaderNodeTexCoord').outputs['Normal'], direction.inputs[0])
    graph.links.new(direction.outputs[0], mapping.inputs['Vector'])
    graph.links.new(mapping.outputs['Vector'], environment.inputs['Vector'])
    graph.links.new(environment.outputs['Color'], graph.nodes.get('Background').inputs['Color'])
    graph.nodes.get('Background').inputs['Strength'].default_value = 0.85
    scene.world = world

    camera_data = bpy.data.cameras.new('CAM01')
    camera = bpy.data.objects.new('CAM01', camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = (1.2, -11.0, 12.7)
    camera.rotation_euler = (Vector((31, 0.2, 0.65)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera_data.lens = 31
    camera_data.clip_end = 1100
    scene.camera = camera


def configure_render(scene, args):
    if args.ray_traced:
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 6
        scene.render.use_persistent_data = True
        preferences = bpy.context.preferences.addons['cycles'].preferences
        scene.cycles.device = 'CPU'
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        if 'OPTIX' in {item[0] for item in preferences.get_device_types(bpy.context)}:
            preferences.compute_device_type = 'OPTIX'
            preferences.refresh_devices()
            if any(device.type == 'OPTIX' for device in preferences.devices):
                for device in preferences.devices:
                    device.use = device.type == 'OPTIX'
                scene.cycles.device = 'GPU'
                scene.cycles.denoiser = 'OPTIX'
    else:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
        scene.eevee.taa_render_samples = args.samples
        scene.eevee.use_raytracing = True
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = args.resolution_scale
    scene.render.fps = FPS
    scene.frame_end = args.seconds * FPS
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = 0.50


def main(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_render(scene, args)
    add_water(args.aerial_materials)
    lighting_and_camera(scene, args.sky, args.sky_rotation)
    if args.aerial_materials:
        aerial_materials.adjust_camera(scene.camera, args.profile)
        aerial_materials.soften_daylight(scene.world)
        scene.view_settings.look = "AgX - Medium Low Contrast"
        scene.view_settings.exposure = 0.91
        foam = aerial_materials.wake_material()
    else:
        foam = foam_material()
    container = (ASSETS/'panamax-container.glb', 'A Panamax container ship', 12.4, 0.46, 0)
    bulk = (ASSETS/'supramax-bulk.glb', 'B Supramax bulk carrier', 8.4, 0.42, 0)
    if args.aerial_materials:
        container = (args.aerial_materials/'feeder-container.glb', 'A Feeder container ship', 12.4, None, math.pi)
        bulk = (args.aerial_materials/'tugboat.glb', 'B Harbour tug', 2.75, None, math.pi)
    for (model, label, length, draft, heading_offset), route in zip(
        (container, bulk), ship_routes(args.profile),
    ):
        add_ship(model, label, length, draft, route, scene.frame_end, foam, args.aerial_materials, heading_offset)

    args.output.mkdir(parents=True, exist_ok=True)
    if args.preview_frame is not None:
        scene.frame_set(args.preview_frame)
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = str(args.output / 'preview.png')
        bpy.ops.render.render(write_still=True)
        return
    if args.aerial_materials:
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.compression = 15
    else:
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.quality = 95
    scene.render.filepath = str(args.output / 'frame_')
    if args.blend:
        args.blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.context.preferences.filepaths.save_version = 0
        output_path = scene.render.filepath
        scene.render.filepath = f'//{args.profile}-frames/frame_'
        bpy.ops.wm.save_as_mainfile(filepath=str(args.blend))
        scene.render.filepath = output_path
    scene.frame_start = args.first_frame
    if args.last_frame is not None:
        scene.frame_end = args.last_frame
    bpy.ops.render.render(animation=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Render the two scripted ship routes with CC0 vessel models')
    parser.add_argument('profile', choices=('demo', 'crossing'))
    parser.add_argument('output', type=Path)
    parser.add_argument('--seconds', type=int, default=16)
    parser.add_argument('--samples', type=int, default=12)
    parser.add_argument('--resolution-scale', type=int, default=100)
    parser.add_argument('--sky', type=Path, default=ASSETS/'simons_town_harbour.exr')
    parser.add_argument('--sky-rotation', type=float, default=200)
    parser.add_argument('--ray-traced', action='store_true')
    parser.add_argument('--aerial-materials', nargs='?', const=ASSETS/'aerial-textures', type=Path)
    parser.add_argument('--preview-frame', type=int)
    parser.add_argument('--first-frame', type=int, default=1)
    parser.add_argument('--last-frame', type=int)
    parser.add_argument('--blend', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    last_frame = args.last_frame if args.last_frame is not None else args.seconds * FPS
    if not 1 <= args.first_frame <= last_frame <= args.seconds * FPS:
        parser.error('Render range must fit inside the full clip')
    main(args)
