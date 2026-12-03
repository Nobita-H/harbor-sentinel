import argparse
from pathlib import Path
import subprocess

from PIL import Image, ImageFilter

from sim.ship_tracking.prepare_assets import ASSETS, checked_download


SOURCE = 'models/aerial-textures/'
MODELS = {
    'feeder-container': ('container-ship', '300fea5533700464ff9cc9d0ef8fb0a8e177033ea9be78ccd1d80a6ac8214d0d'),
    'tugboat': ('tugboat', '84167a8e349a5d48c8ec52256989e9a59a6e62206a24f2f98a12cdfe8a72b8b9'),
}


def main():
    parser = argparse.ArgumentParser(description='Prepare camera-mapped water and two textured boats for Blender')
    parser.add_argument('--node-packages', required=True, type=Path)
    parser.add_argument('--ktx', default='ktx')
    args = parser.parse_args()
    sky = 'models/simons_town_harbour.exr'
    checked_download(sky, *ASSETS[sky])
    photo = checked_download(
        SOURCE + 'water-30537410.jpg',
        'https://images.pexels.com/photos/30537410/pexels-photo-30537410.jpeg',
        'c2d1cb10fa859bebc45152eae9f9d4aeb5adc55c11415e3d0b5515127076258f',
    )
    with Image.open(photo) as image:
        clean = image.crop((100, 1850, 3940, 4010)).filter(ImageFilter.GaussianBlur(1.0))
        clean.save(photo.with_name('aerial-water.jpg'), quality=97, subsampling=0)
    converter = Path(__file__).with_name('convert_aerial_model.mjs')
    for filename, (slug, checksum) in MODELS.items():
        source = checked_download(SOURCE + f'tevy-{slug}.glb', f'https://tevy.dev/models/{slug}/v1/lod0.glb', checksum)
        destination = source.with_name(f'{filename}.glb')
        temporary = destination.with_suffix('.partial.glb')
        subprocess.run(
            ['node', str(converter), str(source), str(temporary), args.ktx, str(args.node_packages)],
            check=True,
        )
        temporary.replace(destination)
    print(f'Aerial scene assets are ready in {photo.parent}')


if __name__ == '__main__':
    main()
