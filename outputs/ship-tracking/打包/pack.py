"""从固定工作目录生成指定交付包。校验通过后，只替换同名包。"""
import argparse
import csv
from datetime import date, datetime
import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
ROOT = WORK.parents[1]
DELIVERY = ROOT / 'outputs/交付'
SINGLE, CROSS, GAZ = (WORK / d for d in ('blender-reference', 'blender-aerial', 'gazebo'))
DOC = ROOT / 'docs/deliverables'
REPORT = DOC / 'ship-tracking-1205.md'
WEIGHTS = Path.home() / '.cache/harbor-sentinel/weights/yolo11s.pt'
KINDS = ('美工素材', '文案素材', '源码和模型权重', '验收材料')
TABLES = ('tracks.csv', 'detections.csv', 'frame-timeline.csv')
ART = ('reference-view.png', 'ppt-detection.png', 'approach_raw.mp4',
       'bow-detail.mp4', 'approach_tracked.mp4')


def crossing_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = csv.DictReader(f)
        subset = [r for r in rows if r['clip'] == '02_crossing_raw']
        if not subset:
            raise ValueError(f'没有交会记录 {path}')
        data = io.StringIO(newline='')
        writer = csv.DictWriter(data, fieldnames=rows.fieldnames)
        writer.writeheader()
        writer.writerows(subset)
        return data.getvalue().encode()


def writing():
    files = {p.name: p for p in (HERE/'01-项目进展与验证文字.txt', HERE/'02-数据口径与来源.txt',
                                 SINGLE/'仿真结果汇总.csv')}
    for name in (*TABLES, 'approach_raw.mp4', 'approach_tracked.mp4', 'ppt-detection.png', 'raw-0096.png'):
        files['单船仿真/'+name] = SINGLE/name
    for name in ('02_crossing_raw.mp4', '02_crossing_tracked.mp4', '03_crossing_failure.mp4'):
        files['双船交会/'+name] = CROSS/name
    for name, original in [('010-交会前.png','crossing-10.png'), ('072-遮挡漏检.png','ppt-crossing-failure.png'),
                           ('100-恢复换号.png','crossing-100.png')]:
        files['双船交会/'+name] = CROSS/original
    for name in (*TABLES, 'failure-events.csv'):
        files['双船交会/'+name] = crossing_rows(CROSS/name)
    return files


def shared(source):
    files = {}
    for glob in ('src/ship_tracking/*.py', 'src/ship_tracking/requirements.txt',
                 'sim/ship_tracking/**/*.py', 'sim/ship_tracking/**/*.cc',
                 'sim/ship_tracking/**/*.mjs', 'sim/ship_tracking/README.md',
                 'tests/test_ship_tracking_*.py', 'docs/deliverables/ship-tracking/*/*.csv',
                 'docs/deliverables/ship-tracking/*/*.jpg'):
        for p in ROOT.glob(glob):
            files[p.relative_to(ROOT).as_posix()] = p
    for required in ('src/ship_tracking/track.py', 'sim/ship_tracking/blender/reference_scene.py',
                     'sim/ship_tracking/blender/blender_scene.py', 'sim/ship_tracking/gazebo/render.py',
                     'sim/ship_tracking/gazebo/ship_paths.cc', 'sim/ship_tracking/gazebo/capture_frames.cc'):
        if required not in files:
            raise FileNotFoundError(required)
    text = REPORT.read_text(encoding='utf-8')
    intro = ('运行样例见[先读我](../../先读我.txt)。两个 Blender 工程和完整回放另见《武子恒-整船跟踪-验收材料.zip》。'
             if source else '工程、原片与回放在 [outputs/ship-tracking/](../../outputs/ship-tracking/)。')
    text = text[:text.index('## 按分工取用')] + intro + '\n\n' + text[text.index('只需查数据时'):]
    text = text.replace('按[快速验收](../../README.md#快速验收)运行离线检查',
                        '在包的根目录运行 `python -m unittest discover -s tests -v`')
    files[REPORT.relative_to(ROOT).as_posix()] = text.encode()
    return files


def source_package():
    files = shared(True)
    for name in ('先读我.txt', 'run_demo.py', 'requirements.txt', 'licenses/Ultralytics-LICENSE.txt'):
        files[name] = HERE/'源码包'/name
    if hashlib.sha256(WEIGHTS.read_bytes()).hexdigest() != '85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5':
        raise ValueError('请核对 YOLO11s 权重和运行说明')
    files['weights/yolo11s.pt'] = WEIGHTS
    files['sample/02_crossing_raw.mp4'] = CROSS/'02_crossing_raw.mp4'
    # 样例包只附交会视频，不引用验收包中单船照片的相对路径。
    lines = (CROSS/'素材来源.md').read_text(encoding='utf-8').splitlines(keepends=True)
    files['sample/素材来源.md'] = ''.join(line for line in lines if '../blender-reference/photograph.jpg' not in line).encode()
    return {'ship-tracking/'+k: v for k,v in files.items()}


def review():
    files = shared(False)
    files['README.md'] = ('# 武子恒 · 整船检测与航迹跟踪\n\n'
        '从[验收记录](docs/deliverables/ship-tracking-1205.md)查看关键帧和换号记录。'
        '[三个仿真场景](outputs/ship-tracking/)包含工程、原片、带框回放和逐帧数据。'
        '运行命令见[复现说明](sim/ship_tracking/README.md)。\n').encode()
    for folder, required in [
        (SINGLE, (*ART, 'approach.blend', 'compare.html', 'photograph.jpg', '素材说明.txt', '仿真结果汇总.csv',
                  'raw-0096.png', 'photo-comparison.png', 'bow-comparison.png', 'side-comparison.png')),
        (CROSS, ('harbor-crossing.blend', '素材来源.md', '03_crossing_failure.mp4', 'crossing-10.png',
                 'crossing-100.png', 'ppt-crossing-failure.png', 'failure-events.csv')),
        (GAZ, ('03_failure_raw.mp4','03_failure_tracked.mp4','gazebo-detection.png',
               'gazebo-crossing-reacquired.png','failure-events.csv'))]:
        names = list(TABLES) + list(required)
        if folder != SINGLE:
            names.extend(f'{clip}_{kind}.mp4' for clip in ('01_demo','02_crossing') for kind in ('raw','tracked'))
        for name in names:
            p = folder/name
            files[p.relative_to(ROOT).as_posix()] = p
    for name in ('01-项目进展与验证文字.txt','02-数据口径与来源.txt','按分工发送.txt'):
        files['说明/'+name] = HERE/name
    return files


def prior(root, name, day):
    for folder in root.iterdir():
        if folder.is_symlink() or not folder.is_dir():
            continue
        try:
            stamp = date.fromisoformat(folder.name)
        except ValueError:
            continue
        old = folder/name
        if stamp.isoformat() != folder.name or not old.exists():
            continue
        if stamp > day or old.is_symlink() or not old.is_file():
            raise ValueError(f'请先核对日期或路径 {old}')
        if stamp < day:
            yield old


def publish(root, day, kind, files):
    name = '武子恒-整船跟踪-' + kind + '.zip'
    dest = root/day.isoformat()/name
    if root.is_symlink() or dest.parent.is_symlink() or dest.is_symlink():
        raise ValueError(f'交付位置不能是软链接 {dest}')
    root.mkdir(parents=True, exist_ok=True)
    previous = list(prior(root, name, day))
    with TemporaryDirectory(dir=root, prefix='.打包-') as tmp:
        new = Path(tmp)/name
        with ZipFile(new, 'w', ZIP_DEFLATED, compresslevel=5) as z:
            for key, value in files.items():
                if isinstance(value, bytes):
                    z.writestr(key, value)
                else:
                    z.write(value, key)
        with ZipFile(new) as z:
            if not files or set(z.namelist()) != set(files) or any(not f.file_size for f in z.infolist()) or z.testzip():
                raise ValueError(f'压缩包校验失败 {name}')
        dest.parent.mkdir(exist_ok=True)
        new.replace(dest)
    for old in previous:
        old.unlink()
        if not any(old.parent.iterdir()):
            old.parent.rmdir()
    print(dest)


def read_table(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('kind', choices=(*KINDS, '全部'))
    args = ap.parse_args()
    builders = dict(zip(KINDS, (lambda: {n: SINGLE/n for n in ART}, writing, source_package, review)))
    day = datetime.now(ZoneInfo('Asia/Shanghai')).date()
    for kind in KINDS if args.kind == '全部' else (args.kind,):
        if kind != '美工素材':
            for table in (DOC/'ship-tracking').glob('*/*.csv'):
                if read_table(WORK/table.relative_to(DOC/'ship-tracking')) != read_table(table):
                    raise ValueError(f'工作数据与验收记录不同，请先核对 {table}')
        publish(DELIVERY, day, kind, builders[kind]())


if __name__ == '__main__':
    main()
