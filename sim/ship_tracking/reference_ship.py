"""Surface wear and stowed cargo gear for the two tevy vessels."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def mix(tree, name, factor, first, second, mode='MIX'):
    node = tree.nodes.new('ShaderNodeMixRGB')
    node.label = name
    node.blend_type = mode
    for socket, value in zip(node.inputs, (factor, first, second)):
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, socket)
        else:
            socket.default_value = value
    return node.outputs[0]


def ramp(tree, source, stops, label):
    node = tree.nodes.new('ShaderNodeValToRGB')
    node.label = label
    elements = node.color_ramp.elements
    elements.remove(elements[1])
    for index, (position, color) in enumerate(stops):
        element = elements[0] if index == 0 else elements.new(position)
        element.position = position
        element.color = (*color, 1)
    tree.links.new(source, node.inputs[0])
    return node.outputs[0]


def wear(tree, coordinates, scale):
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.label = 'Salt, runoff and faded paint'
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 3.5
    tree.links.new(coordinates, noise.inputs['Vector'])
    return noise.outputs['Fac']


def container_finish(tree, shader):
    base = shader.inputs['Base Color']
    source = base.links[0].from_socket
    local = tree.nodes.new('ShaderNodeTexCoord').outputs['Generated']
    random = tree.nodes.new('ShaderNodeObjectInfo').outputs['Random']
    faded = tree.nodes.new('ShaderNodeHueSaturation')
    faded.inputs['Saturation'].default_value = 0.94
    tree.links.new(source, faded.inputs['Color'])
    # Each box keeps its baked scratches, with a different degree of sun bleaching.
    palette = ramp(tree, random, [
        (0, (0.015, 0.34, 0.21)), (0.28, (0.032, 0.29, 0.16)),
        (0.57, (0.39, 0.071, 0.037)), (0.82, (0.30, 0.06, 0.04)),
        (1, (0.08, 0.19, 0.38)),
    ], 'Mixed ages of faded steel')
    paint = mix(tree, 'Chalked paint', 0.52, faded.outputs[0], palette)
    # Forty-foot boxes run along local Y. The pressed ribs cross each roof.
    stripes = tree.nodes.new('ShaderNodeTexWave')
    stripes.label = 'Transverse corrugations'
    stripes.bands_direction = 'Y'
    stripes.inputs['Scale'].default_value = 34 * math.tau / 20
    stripes.inputs['Distortion'].default_value = 0
    tree.links.new(local, stripes.inputs['Vector'])
    relief = stripes.outputs['Fac']
    ribs = ramp(tree, relief, [(0, (0.78,) * 3), (1, (1.0,) * 3)], 'Recess shadows')
    paint = mix(tree, 'Corrugated roof panels', 1, paint, ribs, 'MULTIPLY')
    scuff = ramp(tree, wear(tree, local, 7.5), [
        (0.17, (0.43, 0.35, 0.27)), (0.48, (0.88, 0.85, 0.83)),
        (0.79, (1.12, 1.12, 1.12)),
    ], 'Uneven roof weathering')
    tree.links.new(mix(tree, 'Worn steel', 1, paint, scuff, 'MULTIPLY'), base)
    bump = tree.nodes.new('ShaderNodeBump')
    bump.label = 'Pressed steel over original normal map'
    bump.inputs['Strength'].default_value = 0.54
    bump.inputs['Distance'].default_value = 0.00095
    tree.links.new(relief, bump.inputs['Height'])
    tree.links.new(shader.inputs['Normal'].links[0].from_socket, bump.inputs['Normal'])
    tree.links.new(bump.outputs[0], shader.inputs['Normal'])
    shader.inputs['Roughness'].default_value = 0.68


def hull_finish(tree, shader, carrier):
    base = shader.inputs['Base Color']
    source = base.links[0].from_socket
    coordinates = tree.nodes.new('ShaderNodeTexCoord')
    coordinates.object = carrier
    mapping = tree.nodes.new('ShaderNodeMapping')
    mapping.label = 'Vertical paint streaks'
    mapping.inputs['Scale'].default_value = (1, 1, 0.14)
    tree.links.new(coordinates.outputs['Object'], mapping.inputs['Vector'])
    streak = wear(tree, mapping.outputs[0], 4.7)
    stains = ramp(tree, streak, [
        (0.19, (0.37, 0.26, 0.19)), (0.36, (0.66, 0.53, 0.41)),
        (0.46, (0.88, 0.84, 0.78)), (0.68, (1, 1, 1)),
    ], 'Oxidation and uneven runoff')
    paint = mix(tree, 'Runoff over original hull paint', 0.74, source, stains, 'MULTIPLY')
    height = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(coordinates.outputs['Object'], height.inputs[0])
    salt = ramp(tree, height.outputs['Z'], [
        (0, (0.02,) * 3), (0.055, (0.17,) * 3), (0.14, (0,) * 3),
    ], 'Salt band just above the waterline')
    weathered = mix(tree, 'Waterline deposits', salt, paint, (0.13, 0.14, 0.13, 1))
    tree.links.new(weathered, base)


def stowed_cranes(root):
    # The source model is in metres. Both pedestals sit in the 1.41 m gaps
    # between container bays and the stowed jibs clear the tallest box roofs.
    mesh = bpy.data.meshes.new('Centreline cargo gear')
    frame = bmesh.new()

    def tube(start, end, radius, material=0):
        direction = Vector(end) - Vector(start)
        rotation = direction.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        world = Matrix.Translation((Vector(end) + Vector(start)) / 2) @ rotation
        result = bmesh.ops.create_cone(
            frame, segments=8, radius1=radius, radius2=radius,
            depth=direction.length, cap_ends=True, matrix=world,
        )
        for vertex in result['verts']:
            for face in vertex.link_faces:
                face.material_index = material

    for pedestal in (-24.4, 16.4):
        tube((0, pedestal, 5.45), (0, pedestal, 20.6), 0.60)
        tube((0, pedestal, 19.7), (0, pedestal, 21.3), 1.08)
        tube((0, pedestal, 21.3), (0, pedestal, 25.4), 0.20)
        for side in (-1, 1):
            x = side * 0.58
            tube((x, pedestal, 20.6), (x, pedestal - 22, 19.8), 0.19)
            tube((x, pedestal, 20.6), (0, pedestal, 25.4), 0.065)
            tube((0, pedestal, 25.4), (x, pedestal - 22, 19.8), 0.035, 1)
        for index in range(12):
            t = index / 12
            u = (index + 1) / 12
            x = 0.48 if index % 2 else -0.58
            tube((x, pedestal - 22 * t, 20.6 - 0.8 * t),
                 (-x, pedestal - 22 * u, 20.6 - 0.8 * u), 0.087)
        tube((0, pedestal - 22, 19.3), (0, pedestal - 22, 20.0), 0.51, 1)
    frame.to_mesh(mesh)
    frame.free()
    gear = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(gear)
    gear.parent = root
    for name, tone in [('Aged ivory crane enamel', (0.65, 0.58, 0.46)), ('Hoist cables', (0.049, 0.047, 0.04))]:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        shader = material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = (*tone, 1)
        shader.inputs['Roughness'].default_value = 0.62
        gear.data.materials.append(material)


def load_deck(objects):
    # Fill existing stacks up to four tiers, below the stowed booms.
    tops = {}
    for obj in sorted(objects, key=lambda item: item.name):
        if obj.type == 'MESH' and obj.name.startswith('container_'):
            key = tuple(round(v, 2) for v in obj.location.xy)
            if key not in tops or tops[key].location.z < obj.location.z:
                tops[key] = obj
    for top in tops.values():
        while top.location.z < 14.6:
            box = top.copy()
            bpy.context.collection.objects.link(box)
            box.location.z += 2.60
            top = box
        # Mix twenty- and forty-foot loads on the top tier. Leave daylight
        # between adjacent doors, with the shorter boxes sharing the footprint.
        bay = round((top.location.y + 44.8) / 13.6)
        row = round((top.location.x + 8.75) / 2.5)
        if (bay * 3 + row * 7) % 11 < 6:
            top.scale.y *= 0.493
            top.location.y -= 3.06
            other = top.copy()
            bpy.context.collection.objects.link(other)
            other.location.y += 6.12


def weather_ship(objects, carrier):
    materials = {m for obj in objects if obj.type == 'MESH' for m in obj.data.materials if m}
    for material in materials:
        if not material.use_nodes:
            continue
        tree = material.node_tree
        shader = tree.nodes.get('Principled BSDF')
        if material.name.startswith('container_'):
            container_finish(tree, shader)
        elif material.name.split('.')[0] in ('container-ship_body0', 'tugboat_body0'):
            hull_finish(tree, shader, carrier)
    root = next((obj for obj in objects if obj.name.split('.')[0] == 'container-ship'), None)
    if root is not None:
        load_deck(objects)
        stowed_cranes(root)
