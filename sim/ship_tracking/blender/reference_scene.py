"""Build the editable single-ship bow view and render a still or a sequence."""

import argparse
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from sim.ship_tracking.blender import reference_sea, reference_ship, reference_wake
from sim.ship_tracking.blender.blender_scene import ASSETS, add_ship, configure_render, lighting_and_camera
from sim.ship_tracking.routes import ship_routes


def arrange_nodes(tree):
    """Keep generated shader controls accessible when the project is opened."""
    depth = {}
    def visit(node):
        if node not in depth:
            children = [link.to_node for output in node.outputs for link in output.links]
            depth[node] = 1 + max((visit(child) for child in children), default=-1)
        return depth[node]

    rows = {}
    for node in tree.nodes:
        column = visit(node)
        y = rows.get(column, 0)
        node.location = (400 - 330 * column, y)
        node.select = False
        rows[column] = y - (220 if node.type == 'MATH' else 530)


def build(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_render(scene, SimpleNamespace(ray_traced=True, samples=args.samples,
                                            resolution_scale=200, seconds=8))
    scene.render.fps = 24
    scene.frame_end = 8 * scene.render.fps
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.compression = 15
    scene.render.filepath = '//frames/frame_'
    lighting_and_camera(scene, args.assets / 'simons_town_harbour.exr', 200)
    reference_sea.bow_camera(scene.camera)
    reference_sea.daylight(scene)
    assets = args.assets / 'aerial-textures'
    length = 12.4
    carrier, objects = add_ship(assets / 'feeder-container.glb', 'A', length, None,
                                ship_routes('demo')[0], scene.frame_end, None, assets, math.pi)
    reference_ship.weather_ship(objects, carrier)
    sea = reference_sea.add_sea(carrier)
    reference_wake.add_wake(sea, carrier, length)
    reference_sea.add_haze(scene)
    for material in bpy.data.materials:
        if material.use_nodes:
            arrange_nodes(material.node_tree)
    arrange_nodes(scene.world.node_tree)
    arrange_nodes(scene.node_tree)
    scene.frame_set(97)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
            area.spaces.active.overlay.show_overlays = False
            area.spaces.active.shading.color_type = 'TEXTURE'
    args.output.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output / 'approach.blend'), compress=True)
    if args.still:
        scene.render.resolution_percentage = 400
        scene.cycles.samples = 64
        scene.render.filepath = str(args.output / 'reference-view.png')
        bpy.ops.render.render(write_still=True)
    if args.frames:
        # Start from the packed project, just like a resumed render. Do not
        # reuse Cycles state from the higher resolution still.
        bpy.ops.wm.open_mainfile(filepath=str(args.output / 'approach.blend'))
        scene = bpy.context.scene
        args.frames.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(args.frames / 'frame_')
        bpy.ops.render.render(animation=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--assets', type=Path, default=ASSETS)
    parser.add_argument('--samples', type=int, default=18)
    parser.add_argument('--still', action='store_true', help='Render frame 97 in 4K')
    parser.add_argument('--frames', type=Path, help='Render 192 full HD frames here')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    args.output = args.output.resolve()
    args.assets = args.assets.resolve()
    if args.frames:
        args.frames = args.frames.resolve()
    build(args)
