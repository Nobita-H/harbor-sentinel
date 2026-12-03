"""Wind sea, daylight and camera for the oblique bow view."""

import math

import bpy
from mathutils import Vector

from sim.ship_tracking.blender.aerial_materials import arithmetic, color_mix, node, remap, set_input


def ripple_normal(graph, position, label, stretch, heading, speed, height, previous=None, sharpness=1.0):
    # Advection moves wave crests through world space, independently of camera motion.
    mapping = node(graph, 'Mapping', label, Vector=position, Scale=stretch,
                   Rotation=(0, 0, math.radians(heading)))
    driver = mapping.inputs['Location'].driver_add('default_value', 1).driver
    driver.expression = f'-frame * {speed / bpy.context.scene.render.fps}'
    waves = node(graph, 'TexNoise', label + ' slopes', Vector=mapping.outputs['Vector'],
                 Scale=1.0, Detail=1.4, Roughness=0.48, Distortion=0.18)
    waves.noise_dimensions = '4D'
    waves.inputs['W'].driver_add('default_value').driver.expression = f'frame * {0.09 / bpy.context.scene.render.fps}'
    slope = waves.outputs['Fac']
    if sharpness != 1.0:
        # Wind waves have a short steep face and a wider trough. The steep
        # facets catch strips of low sky even outside the solar reflection.
        slope = arithmetic(graph, 'POWER', slope, sharpness)
    bump = node(graph, 'Bump', label + ' normal', Height=slope, Distance=height)
    if previous is not None:
        set_input(graph, bump.inputs['Normal'], previous)
    return bump.outputs['Normal']


def shoulder_normals(graph, carrier, previous, breakup):
    # The first train spreads from the stem. Its slope changes the reflection
    # even where the crest is too low to break into foam.
    def op(kind, a, b=0):
        return arithmetic(graph, kind, a, b)

    coords = node(graph, 'TexCoord', 'Distance from the bow')
    coords.object = carrier
    local = node(graph, 'SeparateXYZ', 'Hull axes', Vector=coords.outputs['Object'])
    aft = op('SUBTRACT', 6.0, local.outputs['Y'])
    radius = op('SUBTRACT', op('ABSOLUTE', local.outputs['X']),
                op('MULTIPLY', aft, 0.59))
    offset = op('SUBTRACT', radius, 0.18)
    width = op('ADD', 0.58, op('MULTIPLY', op('ABSOLUTE', aft), 0.24))
    falloff = op('DIVIDE', offset, width)
    envelope = op('EXPONENT', op('MULTIPLY', -1, op('MULTIPLY', falloff, falloff)))
    start = remap(graph, aft, (0.7, 4.4), (0, 1), 'Bow wave builds')
    end = remap(graph, aft, (13, 28), (1, 0), 'Wave disperses')
    modulation = remap(graph, breakup, (0.34, 0.64), (0.20, 1.14), 'Irregular wave groups')
    # Wavelength grows with distance aft. Uneven incoming seas interrupt
    # the reflected crest before it can form a straight stripe.
    frequency = remap(graph, aft, (1, 19), (5.0, 2.6), 'Widening wave spacing')
    phase = op('ADD', op('MULTIPLY', offset, frequency), op('MULTIPLY', breakup, 19))
    phase = op('ADD', phase, op('MULTIPLY', 1.3, op('SINE', op('MULTIPLY', 1.6, aft))))
    clock = node(graph, 'Value', 'Wake time').outputs[0]
    clock.driver_add('default_value').driver.expression = f'frame / {bpy.context.scene.render.fps}'
    drift = op('SUBTRACT', op('MULTIPLY', aft, 1.4), op('MULTIPLY', clock, 0.75))
    phase = op('ADD', phase, op('MULTIPLY', 1.1, op('SINE', drift)))
    secondary = op('ADD', op('MULTIPLY', offset, 7.2), op('MULTIPLY', aft, 1.4))
    secondary = op('SUBTRACT', secondary, op('MULTIPLY', clock, 0.48))
    ridges = op('ADD', op('SINE', phase), op('MULTIPLY', 0.19, op('SINE', secondary)))
    crest = op('MULTIPLY', ridges, op('MULTIPLY', start, end))
    windward = remap(graph, local.outputs['X'], (-2, 2), (3.2, 0.17), 'Windward crests')
    height = op('MULTIPLY', op('MULTIPLY', crest, windward), op('MULTIPLY', envelope, modulation))
    return node(graph, 'Bump', 'Diverging bow waves', Height=height, Distance=0.011,
                Normal=previous).outputs['Normal']


def add_sea(carrier):
    bpy.ops.mesh.primitive_plane_add(size=2, location=(27, -8, 0))
    sea = bpy.context.object
    sea.name = 'Wind sea · animated JONSWAP spectrum'
    sea.scale = (0.0855,) * 3
    ocean = sea.modifiers.new('Coastal swells', 'OCEAN')
    ocean.spectrum = 'JONSWAP'
    ocean.spatial_size = 800
    ocean.resolution = 22
    ocean.viewport_resolution = 15
    ocean.wind_velocity = 7
    ocean.fetch_jonswap = 45
    ocean.wave_scale = 0.43
    ocean.wave_direction = math.radians(77)
    ocean.wave_alignment = 0.30
    ocean.choppiness = 0.8
    ocean.use_normals = True
    ocean.random_seed = 17
    ocean.driver_add('time').driver.expression = f'8 + frame / {bpy.context.scene.render.fps}'

    material = bpy.data.materials.new('Deep water · wind ripples and reflected daylight')
    material.use_nodes = True
    graph = material.node_tree
    surface = graph.nodes.get('Principled BSDF')
    surface.inputs['Base Color'].default_value = (0.003, 0.010, 0.018, 1)
    surface.inputs['IOR'].default_value = 1.333
    position = node(graph, 'NewGeometry', 'World position').outputs['Position']
    swell = ripple_normal(graph, position, 'Long wind facets', (0.82, 0.52, 1), -7, 0.21, 0.159)
    crossing = node(graph, 'TexNoise', 'Crossing swell', Vector=position, Scale=0.75,
                    Detail=1.8, Roughness=0.45)
    crossing.noise_dimensions = '4D'
    crossing.inputs['W'].driver_add('default_value').driver.expression = (
        f'0.045 * (frame - 97) / {bpy.context.scene.render.fps}'
    )
    bend = crossing.outputs['Color']
    distort = node(graph, 'VectorMath', 'Bend wind ridges')
    distort.operation = 'MULTIPLY_ADD'
    set_input(graph, distort.inputs[0], bend)
    distort.inputs[1].default_value = (0.85, 0.68, 0)
    set_input(graph, distort.inputs[2], position)
    ridges = ripple_normal(graph, distort.outputs['Vector'], 'Wind ridges', (1.72, 4.3, 1), 0, 0.36, 0.050, swell, sharpness=2.8)
    steep = ripple_normal(graph, distort.outputs['Vector'], 'Short breaking facets',
                          (4.4, 3.6, 1), 0, 0.32, 0.081, ridges, sharpness=5.5)
    long = ripple_normal(graph, position, 'Wind ripples', (3.7, 9.5, 1), 9, 0.42, 0.025, steep)
    short = ripple_normal(graph, position, 'Cross chop', (14.0, 34, 1), -31, 0.52, 0.0050, long)
    fine = ripple_normal(graph, position, 'Capillary ripples', (37, 70, 1), 18, 0.68, 0.00095, short)
    patches = node(graph, 'TexNoise', 'Wind gusts', Vector=position, Scale=0.49,
                   Detail=3.2, Roughness=0.56).outputs['Fac']
    rough = remap(graph, patches, (0.24, 0.72), (0.061, 0.162), 'Broken reflections')
    set_input(graph, surface.inputs['Roughness'], rough)
    set_input(graph, surface.inputs['Normal'], shoulder_normals(graph, carrier, fine, patches))
    sea.data.materials.append(material)
    return sea


def daylight(scene):
    graph = scene.world.node_tree
    background = graph.nodes.get('Background')
    source = background.inputs['Color'].links[0].from_socket
    limited = node(graph, 'VectorMath', 'Cloud-filtered daylight')
    limited.operation = 'MINIMUM'
    set_input(graph, limited.inputs[0], source)
    limited.inputs[1].default_value = (2, 2, 2)
    sky = color_mix(graph, (0.37, 0.49, 0.70, 1), limited.outputs['Vector'], 0.26, 'Blue sky fill')
    set_input(graph, background.inputs['Color'], sky)
    background.inputs['Strength'].default_value = 1.03
    sun_data = bpy.data.lights.new('Warm sun', 'SUN')
    sun_data.energy = 4.2
    sun_data.color = (1, 0.82, 0.50)
    sun_data.angle = math.radians(2.0)
    sun = bpy.data.objects.new(sun_data.name, sun_data)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = Vector((-0.46, 0.71, -0.575)).to_track_quat('-Z', 'Y').to_euler()
    fill = bpy.data.lights.new('Bright sky over the shoulder waves', 'SUN')
    fill.energy = 1.65
    fill.color = (0.54, 0.75, 1)
    fill.angle = math.radians(54)
    light = bpy.data.objects.new(fill.name, fill)
    bpy.context.collection.objects.link(light)
    light.visible_diffuse = False
    light.rotation_euler = Vector((-0.025, 0.975, -0.25)).to_track_quat('-Z', 'Y').to_euler()
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium Low Contrast'
    scene.view_settings.exposure = 0.05


def bow_camera(camera):
    target = Vector((26, -4.75, 0.6))
    camera.location = target + Vector((-11.2, 24.4, 32.4))
    camera.rotation_euler = (target - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = 49


def add_haze(scene):
    # Depth-dependent airlight softens the far sea and the top of the frame.
    scene.view_layers[0].use_pass_z = True
    scene.use_nodes = True
    graph = scene.node_tree
    layers = graph.nodes.get('Render Layers')
    distance = graph.nodes.new('CompositorNodeMapRange')
    distance.use_clamp = True
    for socket, value in zip(list(distance.inputs)[1:], (35, 55, 0.001, 0.185)):
        socket.default_value = value
    graph.links.new(layers.outputs['Depth'], distance.inputs[0])
    haze = graph.nodes.new('CompositorNodeMixRGB')
    haze.inputs[2].default_value = (0.40, 0.50, 0.62, 1)
    graph.links.new(distance.outputs[0], haze.inputs[0])
    graph.links.new(layers.outputs['Image'], haze.inputs[1])
    graph.links.new(haze.outputs[0], graph.nodes.get('Composite').inputs[0])
