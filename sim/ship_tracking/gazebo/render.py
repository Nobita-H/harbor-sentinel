import argparse
import math
import os
from pathlib import Path
import shlex
import signal
import socket
import subprocess
import tempfile
import time
from xml.etree import ElementTree as ET

from sim.ship_tracking.routes import FPS, RESOLUTION, ship_routes

WIDTH, HEIGHT = RESOLUTION
STEPS_PER_SECOND = 600
DEFAULT_CACHE = Path.home() / '.cache/harbor-sentinel'


def node(parent, tag, value=None, **attributes):
    element = ET.SubElement(parent, tag, attributes)
    if value is not None:
        element.text = str(value)
    return element


def coordinates(values):
    return ' '.join(str(v) for v in values)


def static_model(world, name, pose):
    model = node(world, 'model', name=name)
    node(model, 'pose', coordinates(pose))
    node(model, 'static', 'true')
    return model


def visual(model, pose=(0, 0, 0, 0, 0, 0)):
    link = node(model, 'link', name='body')
    shape = node(link, 'visual', name='visible')
    node(shape, 'cast_shadows', 'false')
    node(shape, 'pose', coordinates(pose))
    return shape


def material(shape, color):
    paint = node(shape, 'material')
    node(paint, 'ambient', color)
    node(paint, 'diffuse', color)
    node(paint, 'specular', '0.06 0.06 0.06 1')


def box(world, name, center, size, color):
    model = static_model(world, name, (*center, 0, 0, 0))
    shape = visual(model)
    node(node(node(shape, 'geometry'), 'box'), 'size', coordinates(size))
    material(shape, color)


def build_world(profile, seconds, front, rear, capture):
    root = ET.Element('sdf', {'version': '1.6'})
    world = node(root, 'world', name=f'harbor_{profile}')
    scene = node(world, 'scene')
    node(scene, 'ambient', '0.58 0.61 0.65 1')
    node(scene, 'background', '0.62 0.78 0.87 1')
    node(scene, 'shadows', 'false')
    sun = node(world, 'light', name='daylight', type='directional')
    node(sun, 'diffuse', '0.93 0.90 0.84 1')
    node(sun, 'specular', '0.11 0.11 0.11 1')
    node(sun, 'direction', '0.35 -0.3 -0.9')
    physics = node(world, 'physics', name='fixed_step', type='ode')
    node(physics, 'max_step_size', 1 / STEPS_PER_SECOND)
    node(physics, 'real_time_update_rate', STEPS_PER_SECOND)

    water = visual(static_model(world, 'water', (0, 0, 0, 0, 0, 0)))
    plane = node(node(water, 'geometry'), 'plane')
    node(plane, 'normal', '0 0 1')
    node(plane, 'size', '230 230')
    material(water, '0.16 0.39 0.47 1')
    box(world, 'quay_edge', (48, 0, 0.25), (2, 105, 1.5), '0.36 0.40 0.40 1')
    box(world, 'quay_deck', (53, 0, 0.12), (9, 105, 1.42), '0.56 0.59 0.57 1')
    box(world, 'hinterland', (71, 0, 0.05), (27, 105, 1.42), '0.43 0.52 0.44 1')
    box(world, 'warehouse_1', (63, -11, 2.0), (8, 19, 2.7), '0.64 0.65 0.60 1')
    box(world, 'warehouse_2', (69, 18, 2.35), (9, 15, 3.2), '0.47 0.54 0.57 1')
    for i, y in enumerate(range(-24, 29, 4)):
        box(world, f'fender_{i}', (46.95, y, 0.22), (0.18, 0.55, 0.9), '0.20 0.24 0.25 1')

    ship_data = [('A', front, 0.29, -0.72), ('B', rear, 4.45, 0.8)]
    motion = node(world, 'plugin', name='ship_paths', filename='libharbor_ship_paths.so')
    node(motion, 'duration', seconds)
    for (name, uri, scale, draft), (x, y_start, y_end, yaw) in zip(ship_data, ship_routes(profile)):
        model = static_model(world, name, (x, y_start, draft, 0, 0, yaw))
        shape = visual(model, (0, 0, 0, math.pi / 2, 0, 0))
        mesh = node(node(shape, 'geometry'), 'mesh')
        node(mesh, 'uri', uri.as_uri())
        node(mesh, 'scale', coordinates((scale, scale, scale)))
        path = node(motion, 'ship')
        node(path, 'name', name)
        node(path, 'start', coordinates((x, y_start, draft)))
        node(path, 'end', coordinates((x, y_end, draft)))
        node(path, 'yaw', yaw)

    post = static_model(world, 'CAM01', (0, 0, 6.7, 0, 0.175, 0))
    sensor = node(node(post, 'link', name='mount'), 'sensor', name='rgb', type='camera')
    node(sensor, 'always_on', 'true')
    node(sensor, 'update_rate', FPS)
    camera = node(sensor, 'camera')
    node(camera, 'horizontal_fov', 1.05)
    raster = node(camera, 'image')
    node(raster, 'width', WIDTH)
    node(raster, 'height', HEIGHT)
    node(raster, 'format', 'R8G8B8')
    clip = node(camera, 'clip')
    node(clip, 'near', 0.1)
    node(clip, 'far', 180)
    recorder = node(sensor, 'plugin', name='capture_frames', filename='libharbor_capture_frames.so')
    node(recorder, 'directory', capture)
    ET.indent(root)
    return ET.ElementTree(root)


def render(args):
    env = os.environ.copy()
    gazebo = args.gazebo.resolve()
    env['PKG_CONFIG_PATH'] = str(gazebo / 'lib/pkgconfig')
    env['OGRE_RESOURCE_PATH'] = str(gazebo / 'lib/OGRE')
    env['GAZEBO_RESOURCE_PATH'] = str(gazebo / 'share/gazebo-11')
    env['GAZEBO_MODEL_DATABASE_URI'] = ''
    env['GAZEBO_IP'] = '127.0.0.1'
    with socket.socket() as master:
        master.bind(('127.0.0.1', 0))
        env['GAZEBO_MASTER_URI'] = f'http://127.0.0.1:{master.getsockname()[1]}'

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='harbor-gazebo-') as temporary:
        tmp = Path(temporary)
        plugins = args.plugin_dir.resolve() if args.plugin_dir else tmp
        env['GAZEBO_PLUGIN_PATH'] = os.pathsep.join((str(plugins), str(gazebo / 'lib/gazebo-11/plugins')))
        if not args.plugin_dir:
            gazebo_flags = subprocess.check_output(
                ['pkg-config', '--cflags', '--libs', 'gazebo'], env=env, text=True,
            )
            for name in ('ship_paths', 'capture_frames'):
                subprocess.run([
                    'g++', '-fPIC', '-O2', '-shared', str(Path(__file__).with_name(f'{name}.cc')),
                    '-o', str(plugins / f'libharbor_{name}.so'),
                    *(f'-I{gazebo / "include/OGRE" / part}' for part in ('', 'Paging', 'Terrain', 'Overlay')),
                    *shlex.split(gazebo_flags), '-std=c++17',
                    f'-Wl,-rpath,{gazebo / "lib"}',
                ], check=True)
        capture = tmp / 'frames'
        capture.mkdir()
        world = tmp / 'harbor.world'
        build_world(args.profile, args.seconds, args.front.resolve(), args.rear.resolve(),
                    capture).write(world, encoding='utf-8', xml_declaration=True)
        log_path = output.with_suffix('.gazebo.log')
        count = args.seconds * FPS
        command = [str(gazebo / 'bin/gzserver'), '--verbose', '--seed', '23',
                   '--iters', str((args.seconds + 1) * STEPS_PER_SECOND), str(world)]
        with log_path.open('wb') as log, subprocess.Popen(
            command, env=env, stdout=log, stderr=subprocess.STDOUT,
        ) as server:
            try:
                deadline = time.monotonic() + max(30, args.seconds * 3)
                last_frame = capture / f'{count - 1:06d}.ppm'
                while not last_frame.is_file() and server.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.15)
                missing = [index for index in range(count) if not (capture / f'{index:06d}.ppm').is_file()]
                if missing:
                    raise RuntimeError(f'{len(missing)} of {count} camera frames missing. See {log_path}')
            finally:
                if server.poll() is None:
                    server.send_signal(signal.SIGINT)
                    try:
                        server.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        server.kill()
        subprocess.run([
            'ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-framerate', str(FPS),
            '-i', str(capture / '%06d.ppm'), '-frames:v', str(count), '-c:v', 'libx264',
            '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output),
        ], check=True)
    print(f'{output.name}: {count} frames at {FPS} fps')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Render a fixed-camera Gazebo ship scenario')
    parser.add_argument('profile', choices=('demo', 'crossing'))
    parser.add_argument('output', type=Path)
    parser.add_argument('--seconds', type=int, default=16)
    parser.add_argument('--gazebo', type=Path, required=True, help='Gazebo Classic 11 installation prefix')
    parser.add_argument('--front', type=Path, default=DEFAULT_CACHE / 'models/grab3d/cargo-ship.obj')
    parser.add_argument('--rear', type=Path, default=DEFAULT_CACHE / 'models/mint/container-ship.obj')
    parser.add_argument('--plugin-dir', type=Path)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error('--seconds must be a positive integer')
    for asset in (args.front, args.rear):
        if not asset.is_file():
            parser.error(f'Asset missing: {asset}. Run prepare_assets.py first.')
    render(args)
