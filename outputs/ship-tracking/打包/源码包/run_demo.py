"""Run the original tracker on the supplied Blender crossing, using local weights."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
WEIGHTS = ROOT / 'weights/yolo11s.pt'
EXPECTED = '85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5'


def main():
    if not WEIGHTS.is_file() or hashlib.sha256(WEIGHTS.read_bytes()).hexdigest() != EXPECTED:
        raise SystemExit('模型文件缺失或校验失败，请重新解压 weights/yolo11s.pt。')
    env = os.environ.copy()
    env['YOLO_OFFLINE'] = 'true'
    (ROOT / '.yolo').mkdir(exist_ok=True)
    env['YOLO_CONFIG_DIR'] = str(ROOT / '.yolo')
    with tempfile.TemporaryDirectory() as tmp:
        if not shutil.which('ffmpeg'):
            try:
                import imageio_ffmpeg
            except ImportError:
                raise SystemExit('请安装 FFmpeg，或运行 python -m pip install imageio-ffmpeg 后重试。')
            exe = 'ffmpeg.exe' if os.name == 'nt' else 'ffmpeg'
            shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(), Path(tmp) / exe)
            env['PATH'] = tmp + os.pathsep + env.get('PATH', '')
        subprocess.run([
            sys.executable, 'src/ship_tracking/track.py', 'sample/02_crossing_raw.mp4',
            '--weights', str(WEIGHTS), '--output', 'results', '--device', 'cpu',
            '--image-size', '960', '--confidence', '0.10', '--track-threshold', '0.25',
            '--source-label', 'BLENDER SIM',
        ], cwd=ROOT, env=env, check=True)
    print('完成。打开 results/02_crossing_tracked.mp4 查看回放。')


if __name__ == '__main__':
    main()
