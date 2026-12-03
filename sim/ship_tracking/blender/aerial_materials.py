import math

import bpy
from mathutils import Vector


def set_input(graph, socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        graph.links.new(value, socket)
    else:
        socket.default_value = value


def node(graph, kind, label, **inputs):
    entry = graph.nodes.new('ShaderNode' + kind)
    entry.label = label
    for name, value in inputs.items():
        set_input(graph, entry.inputs[name], value)
    return entry


def arithmetic(graph, operation, a, b, label=''):
    entry = node(graph, 'Math', label)
    entry.operation = operation
    set_input(graph, entry.inputs[0], a)
    set_input(graph, entry.inputs[1], b)
    return entry.outputs[0]


def mapping(graph, coordinate, scale, label, location=(0, 0, 0)):
    return node(graph, 'Mapping', label, Vector=coordinate, Scale=scale, Location=location).outputs['Vector']


def color_mix(graph, a, b, factor, label):
    entry = node(graph, 'MixRGB', label, Fac=factor)
    set_input(graph, entry.inputs[1], a)
    set_input(graph, entry.inputs[2], b)
    return entry.outputs['Color']


def remap(graph, value, limits, target, label):
    return node(graph, 'MapRange', label, Value=value, **{
        'From Min': limits[0], 'From Max': limits[1],
        'To Min': target[0], 'To Max': target[1],
    }).outputs['Result']


def texture(graph, path, coordinate, label):
    entry = node(graph, 'TexImage', label, Vector=coordinate)
    entry.image = bpy.data.images.load(str(path), check_existing=True)
    entry.interpolation = 'Cubic'
    entry.extension = 'EXTEND'
    return entry.outputs['Color']


def noise(graph, coordinate, scale, detail, label, time_rate=0.0):
    entry = node(graph, 'TexNoise', label, Vector=coordinate, Scale=scale, Detail=detail)
    if time_rate:
        entry.noise_dimensions = '4D'
        entry.inputs['W'].driver_add('default_value').driver.expression = f'frame * {time_rate}'
    return entry.outputs['Fac']


def water_material(graph, assets):
    shader = graph.nodes.get('Principled BSDF')
    shader.inputs['IOR'].default_value = 1.333
    coordinates = node(graph, 'TexCoord', 'Water and camera coordinates')
    coordinate = coordinates.outputs['Object']
    camera_texture = node(
        graph, 'Mapping', 'Photographed water aligned with camera',
        Vector=coordinates.outputs['Window'], Scale=(0.91, 0.92, 1), Location=(0.045, 0.038, 0),
    )
    x_position = camera_texture.inputs['Location'].driver_add('default_value', 0)
    x_position.driver.expression = '0.045 + frame * 0.000105'
    photo = texture(graph, assets/'aerial-water.jpg', camera_texture.outputs['Vector'],
                    'Milandrial D · aerial water')
    toned_photo = node(graph, 'HueSaturation', 'Reduce the photograph to water reflectance',
                      Hue=0.5, Saturation=0.63, Value=0.35, Color=photo).outputs['Color']
    water_tone = color_mix(graph, (0.032, 0.058, 0.061, 1), toned_photo, 0.59, 'Camera-visible water tone')
    low = noise(graph, coordinate, 0.12, 2, 'Large wind patches', 0.007)
    wave_axes = node(graph, 'Mapping', 'Prevailing wind', Vector=coordinate,
                     Rotation=(0, 0, 0.53), Scale=(0.45, 1.29, 1)).outputs['Vector']
    swells = noise(graph, wave_axes, 0.85, 1.5, 'Irregular crosswind swells', 0.021)
    chop_axes = node(graph, 'Mapping', 'Local chop direction', Vector=coordinate,
                     Rotation=(0, 0, -0.75), Scale=(0.64, 1.29, 1)).outputs['Vector']
    chop = noise(graph, chop_axes, 2.9, 1.6, 'Capillary ripples', 0.039)
    ripples = node(graph, 'Bump', 'Short wave normals', Strength=0.21, Distance=0.018, Height=chop)
    normals = node(graph, 'Bump', 'Swell normals', Strength=0.39, Distance=0.087,
                   Height=swells, Normal=ripples.outputs['Normal'])
    set_input(graph, shader.inputs['Base Color'], water_tone)
    set_input(graph, shader.inputs['Normal'], normals.outputs['Normal'])
    set_input(graph, shader.inputs['Emission Color'], water_tone)
    shader.inputs['Emission Strength'].default_value = 0.11
    set_input(graph, shader.inputs['Roughness'], remap(graph, low, (0, 1), (0.165, 0.30), 'Patchy water roughness'))
    shader.inputs['Specular IOR Level'].default_value = 0.56


def soften_daylight(world):
    graph = world.node_tree
    background = graph.nodes.get('Background')
    source = background.inputs['Color'].links[0].from_socket
    # Keep the photographed sky pattern while limiting the pinpoint sun highlight.
    clamped = node(graph, 'VectorMath', 'Strongest daylight values')
    clamped.operation = 'MINIMUM'
    set_input(graph, clamped.inputs[0], source)
    set_input(graph, clamped.inputs[1], (7.0, 7.0, 7.0))
    quiet_reflections = color_mix(
        graph, clamped.outputs['Vector'], (0.30, 0.39, 0.49, 1), 0.70, 'Hazy sky in reflections',
    )
    glossy = node(graph, 'LightPath', 'Reflection rays').outputs['Is Glossy Ray']
    sky = color_mix(graph, clamped.outputs['Vector'], quiet_reflections, glossy, 'Limit distant reflection contrast')
    set_input(graph, background.inputs['Color'], sky)
    background.inputs['Strength'].default_value = 1.05
    sun_data = bpy.data.lights.new('Light through coastal haze', 'SUN')
    sun_data.energy = 1.7
    sun_data.angle = math.radians(18)
    sun = bpy.data.objects.new(sun_data.name, sun_data)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = Vector((0.46, -0.38, -0.81)).to_track_quat('-Z', 'Y').to_euler()


def adjust_camera(camera, profile):
    camera.location = (9.0, -9.5, 21.4)
    camera.rotation_euler = (Vector((29.0, -0.8, 0.45)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = 32
    if profile == 'crossing':
        # The lower inspection angle retains overlap during the independent crossing.
        camera.location = (1.9, -10.4, 9.0)
        camera.rotation_euler = (Vector((29.0, 0.0, -1.2)) - camera.location).to_track_quat('-Z', 'Y').to_euler()


def wake_material():
    material = bpy.data.materials.new('Aerated water at bow and stern')
    material.use_nodes = True
    graph = material.node_tree
    graph.nodes.clear()
    coordinate = node(graph, 'TexCoord', 'Longitudinal wake profile').outputs['UV']
    axes = node(graph, 'SeparateXYZ', 'Across and along the wake', Vector=coordinate)
    edge = arithmetic(graph, 'PINGPONG', axes.outputs['X'], 0.5, 'Soft ribbon edges')
    edge = remap(graph, edge, (0, 0.45), (0, 1), 'Fade across ribbon')
    fade = remap(graph, axes.outputs['Y'], (0.08, 0.98), (1, 0), 'Dispersal off the hull')
    streaks = mapping(graph, coordinate, (1.2, 4.2, 1), 'Stretched foam breakup')
    froth = noise(graph, streaks, 12.0, 2.0, 'Small foam clusters', 0.044)
    flecks = remap(graph, froth, (0.38, 0.70), (0.02, 0.90), 'Break into separate patches')
    opacity = arithmetic(graph, 'MULTIPLY', edge, fade)
    opacity = arithmetic(graph, 'MULTIPLY', opacity, flecks)
    attribute = node(graph, 'VertexColor', 'Bow vs. stern intensity')
    attribute.layer_name = 'Wake intensity'
    brightness = attribute.outputs['Color']
    opacity = arithmetic(graph, 'MULTIPLY', opacity, brightness)
    clear = node(graph, 'BsdfTransparent', 'Open water')
    white = node(graph, 'BsdfDiffuse', 'Bubbles', Color=(0.64, 0.72, 0.70, 1), Roughness=0.58)
    mix = node(graph, 'MixShader', 'Patchy foam over water', Fac=opacity)
    graph.links.new(clear.outputs[0], mix.inputs[1])
    graph.links.new(white.outputs[0], mix.inputs[2])
    node(graph, 'OutputMaterial', 'Foam', Surface=mix.outputs[0])
    return material


def add_wake(carrier, length, material):
    stern = -length / 2 + 0.18
    bow = length / 2 - 0.14
    vertices, faces, coordinates, opacity = [], [], [], []

    def ribbon(rows, brightness):
        first = len(vertices)
        for index, (center, y, width) in enumerate(rows):
            vertices.extend(((center - width, y, 0.013), (center + width, y, 0.013)))
            t = index / (len(rows) - 1)
            coordinates.extend(((0, t), (1, t)))
            opacity.extend((brightness, brightness))
            if index:
                base = first + index * 2
                faces.append((base - 2, base, base + 1, base - 1))

    ribbon([(0, stern - length * 0.85 * t, length * (0.041 + 0.047 * t))
            for t in (0, 0.12, 0.28, 0.5, 0.72, 1)], 0.72)
    for side in (-1, 1):
        ribbon([(side * length * (0.035 + 0.24 * t**1.16), stern - length * 0.9 * t, length * (0.016 + 0.016 * t))
                for t in (0, 0.25, 0.5, 0.75, 1)], 0.25)
        ribbon([(side * length * (0.018 + 0.17 * t**0.73), bow - length * 0.82 * t, length * (0.012 + 0.006 * t))
                for t in (0, 0.15, 0.34, 0.57, 0.8, 1)], 0.43)
    mesh = bpy.data.meshes.new('Bow waves and spreading wake')
    mesh.from_pydata(vertices, [], faces)
    uv = mesh.uv_layers.new()
    color = mesh.color_attributes.new(name='Wake intensity', type='FLOAT_COLOR', domain='POINT')
    for loop in mesh.loops:
        uv.data[loop.index].uv = coordinates[loop.vertex_index]
    for index, intensity in enumerate(opacity):
        color.data[index].color = (intensity, intensity, intensity, 1)
    wake = bpy.data.objects.new('Bow waves and spreading wake', mesh)
    bpy.context.collection.objects.link(wake)
    wake.parent = carrier
    wake.data.materials.append(material)
