import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from zipfile import ZipFile

import trimesh


CACHE = Path.home() / '.cache/harbor-sentinel'
ASSETS = {
    'models/grab3d-cargo.zip': (
        'https://grab3d.com/dl/cargo-ship/cargo-ship-obj.zip',
        '9750e9dc78f6717c812bbb2e0bc47e8d2682e0b7f72a6023b2c614952741bdec',
    ),
    'models/mint-container.glb': (
        'https://cdn.mint.gg/owned-artifacts/3572a8f8d944bcf60e0d98565f82ffc74d74f00a09a6038cdefb0f9bd18b4b5f',
        '5543fa583fe7bfe991359d1359554e914e88c65612c6122e3b068f40a41c934b',
    ),
    'models/panamax-container.glb': (
        'https://www.innerscene.com/api/library/container-ship-loaded-5ee3b06d/download',
        '95b5020347eadb53d4e3cbdbe845b7fdde718435964384954c516db05a532680',
    ),
    'models/supramax-bulk.glb': (
        'https://www.innerscene.com/api/library/bulk-carrier-09d386fa/download',
        '985874d0f01a72b31a5e877651a14c821418c9b9265d81c5d899b0e70c7db3dc',
    ),
    'models/simons_town_harbour.exr': (
        'https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/4k/simons_town_harbour_4k.exr',
        'bdbc2ab2fd1ed569e323a67203e30129e1e9bbc08be694fdb81ae38c704893f8',
    ),
    'weights/yolo11s.pt': (
        'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt',
        '85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5',
    ),
}


def checked_download(filename, url, expected):
    path = CACHE / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and sha256(path.read_bytes()).hexdigest() == expected:
        return path
    partial = path.with_suffix('.partial')
    subprocess.run(['curl', '-fLsS', '--retry', '2', '-o', str(partial), url], check=True)
    if sha256(partial.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Unexpected download checksum: {filename}')
    partial.replace(path)
    return path


def brighten_mapped_materials(path):
    # With the Classic OBJ importer, diffuse-map pixels are multiplied by Ka and Kd.
    sections = path.read_text(encoding='utf-8').split('newmtl ')
    for index in range(1, len(sections)):
        lines = sections[index].splitlines()
        if any(line.startswith('map_Kd ') for line in lines):
            filtered = [line for line in lines[1:] if not line.startswith(('Ka ', 'Kd '))]
            sections[index] = '\n'.join((lines[0], 'Ka 0.86 0.86 0.86', 'Kd 1 1 1', *filtered)) + '\n'
    path.write_text('newmtl '.join(sections), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description="Prepare the local ship tracking assets")
    parser.add_argument('--weights-only', action='store_true', help='Skip all simulation assets')
    args = parser.parse_args()
    if args.weights_only:
        name = 'weights/yolo11s.pt'
        print(checked_download(name, *ASSETS[name]))
        return

    sources = {name: checked_download(name, *metadata) for name, metadata in ASSETS.items()}
    grab = CACHE / 'models/grab3d'
    grab.mkdir(exist_ok=True)
    with ZipFile(sources['models/grab3d-cargo.zip']) as archive:
        for name in archive.namelist():
            if name == Path(name).name and name not in ('.', '..'):
                (grab / name).write_bytes(archive.read(name))
    brighten_mapped_materials(grab / 'cargo-ship.mtl')

    mint = CACHE / 'models/mint'
    mint.mkdir(exist_ok=True)
    scene = trimesh.load_scene(sources['models/mint-container.glb'], process=False)
    for mesh in scene.geometry.values():
        mesh.visual.material = mesh.visual.material.to_simple()
    geometry, files = trimesh.exchange.obj.export_obj(
        scene, include_texture=True, return_texture=True, mtl_name='container-ship.mtl',
    )
    (mint / 'container-ship.obj').write_text(geometry, encoding='utf-8')
    for name, data in files.items():
        (mint / name).write_bytes(data)
    brighten_mapped_materials(mint / 'container-ship.mtl')
    print(f'Verified model and weight downloads in {CACHE}')


if __name__ == '__main__':
    main()
