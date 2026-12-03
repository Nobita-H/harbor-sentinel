"""Shade breaking water directly on the animated ocean, in fixed water coordinates."""

from pathlib import Path
import tempfile

import bpy

from sim.ship_tracking.blender.aerial_materials import arithmetic, color_mix, node, remap, set_input
from sim.ship_tracking.blender.wake_flow import bake, COLS, ROWS, COUNT, NX, NY, SPAN_X, SPAN_Y


def packed_flow(length, travel, duration):
    # A single packed data block survives moving the blend or rendering frames
    # out of order. No external simulation cache or Python driver is required.
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'water-transport.png'
        path.write_bytes(bake(length, travel, duration))
        image = bpy.data.images.load(str(path))
        image.colorspace_settings.name = 'Non-Color'
        image.pack()
        image.filepath = '//water-transport.png'
    return image


def sample_flow(graph, image, position, origin, scene):
    def op(kind, a, b=0):
        return arithmetic(graph, kind, a, b)

    xy = node(graph, 'SeparateXYZ', 'Fixed water coordinates', Vector=position)
    u = remap(graph, xy.outputs['X'], (origin[0]-SPAN_X/2, origin[0]+SPAN_X/2),
              (0, 1), 'Across chart')
    v = remap(graph, xy.outputs['Y'], (origin[1]-20, origin[1]-20+SPAN_Y),
              (0, 1), 'Along chart')
    u = op('MINIMUM', op('MAXIMUM', u, 2/NX), 1-2/NX)
    v = op('MINIMUM', op('MAXIMUM', v, 2/NY), 1-2/NY)
    time = node(graph, 'Value', 'Transport sample').outputs[0]
    time.driver_add('default_value').driver.expression = (
        f'min({COUNT-1},max(0,(frame-{scene.frame_start})*{COUNT-1}/{scene.frame_end-scene.frame_start}))'
    )
    first = op('FLOOR', time)

    def sample(index):
        col = op('MODULO', index, COLS)
        row = op('FLOOR', op('DIVIDE', index, COLS))
        uv = node(graph, 'CombineXYZ', 'Flow tile',
                  X=op('DIVIDE', op('ADD', col, u), COLS),
                  Y=op('DIVIDE', op('ADD', row, v), ROWS))
        tex = node(graph, 'TexImage', 'Foam, aeration and crest elevation', Vector=uv.outputs[0])
        tex.image = image
        tex.interpolation = 'Linear'
        tex.extension = 'EXTEND'
        return tex.outputs['Color']

    a = sample(first)
    b = sample(op('MINIMUM', op('ADD', first, 1), COUNT-1))
    field = color_mix(graph, a, b, op('FRACT', time), 'Continuous water transport')
    return node(graph, 'SeparateXYZ', 'White water / submerged air / height', Vector=field).outputs


def add_wake(sea, carrier, length):
    scene = bpy.context.scene
    saved_frame = scene.frame_current
    scene.frame_set(scene.frame_start)
    origin = tuple(carrier.location)
    scene.frame_set(scene.frame_end)
    travel = carrier.location.y-origin[1]
    scene.frame_set(saved_frame)
    fps = scene.render.fps
    image = packed_flow(length, travel, (scene.frame_end-scene.frame_start)/fps)
    material = sea.data.materials[0]
    graph = material.node_tree
    surface = graph.nodes.get('Principled BSDF')
    output = graph.nodes.get('Material Output')
    position = node(graph, 'NewGeometry', 'Water parcel position').outputs['Position']

    def op(kind, a, b=0):
        return arithmetic(graph, kind, a, b)

    def turbulence(label, scale, speed, detail):
        tex = node(graph, 'TexNoise', label, Vector=position, Scale=scale,
                   Detail=detail, Roughness=0.62, Distortion=0.19)
        tex.noise_dimensions = '4D'
        tex.inputs['W'].driver_add('default_value').driver.expression = f'frame * {speed/fps}'
        return tex

    eddies = turbulence('Shear at the edge of each raft', 4.1, 0.17, 3.1)
    beads = turbulence('Fine bubbles', 35, 0.28, 2.4).outputs['Fac']
    pores = turbulence('Open water between bubbles', 12, 0.23, 3.5).outputs['Fac']
    warp = node(graph, 'VectorMath', 'Break up drifting edges')
    warp.operation = 'SUBTRACT'
    set_input(graph, warp.inputs[0], eddies.outputs['Color'])
    warp.inputs[1].default_value = (0.5, 0.5, 0.5)
    shifted = node(graph, 'VectorMath', 'Local water motion')
    shifted.operation = 'MULTIPLY_ADD'
    set_input(graph, shifted.inputs[0], warp.outputs[0])
    shifted.inputs[1].default_value = (0.36, 0.42, 0)
    set_input(graph, shifted.inputs[2], position)
    white, air, height = sample_flow(graph, image, shifted.outputs[0], origin, scene)

    small = op('ADD', op('MULTIPLY', 0.58, pores), op('MULTIPLY', 0.42, beads))
    # Small openings expose the moving wave beneath even a dense foam raft.
    lace = remap(graph, small, (0.403, 0.557), (0.025, 1.55), 'Torn foam')
    coverage = op('MULTIPLY', white, lace)
    froth = remap(graph, coverage, (0.12, 0.83), (0, 0.975), 'White crest coverage')
    cloud = op('MULTIPLY', air, remap(graph, eddies.outputs['Fac'], (0.24, 0.76),
                                     (0.44, 1.16), 'Blue churn below the surface'))
    cloud = remap(graph, cloud, (0, 1), (0, 0.86), 'Suspended air')
    base = tuple(surface.inputs['Base Color'].default_value)
    tint = color_mix(graph, base, (0.14, 0.275, 0.36, 1), cloud, 'Aerated water')
    paint = color_mix(graph, tint, (0.80, 0.88, 0.93, 1), froth, 'Breaking white')
    set_input(graph, surface.inputs['Base Color'], paint)
    rough = surface.inputs['Roughness'].links[0].from_socket
    rough = op('ADD', rough, op('ADD', op('MULTIPLY', 0.17, cloud), op('MULTIPLY', 0.38, froth)))
    set_input(graph, surface.inputs['Roughness'], rough)
    normal = surface.inputs['Normal'].links[0].from_socket
    relief = node(graph, 'Bump', 'Bubbles on the same moving wave face',
                  Height=beads, Distance=0.014, Strength=froth, Normal=normal)
    set_input(graph, surface.inputs['Normal'], relief.outputs[0])

    # Lift the sea itself. The crest shares its shadows, highlights and troughs
    # with the surrounding water and cannot expose the edge of a foam sheet.
    material.displacement_method = 'BOTH'
    raised = node(graph, 'Displacement', 'Breaking crest height', Height=height, Midlevel=0, Scale=0.084)
    raised.space = 'WORLD'
    set_input(graph, output.inputs['Displacement'], raised.outputs[0])
    sub = sea.modifiers.new('Resolve waterline crests', 'SUBSURF')
    sub.subdivision_type = 'SIMPLE'
    sub.levels = 0
    sub.render_levels = 1
