"""Exercise delivery replacement and clip selection without touching real packages."""

from contextlib import redirect_stdout
import csv
from datetime import date
import io
from pathlib import Path
import runpy
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PACK = runpy.run_path(str(ROOT / 'outputs/ship-tracking/打包/pack.py'))
FIRST = date(2026, 12, 4)
NEXT = date(2026, 12, 5)


class DeliveryPackagesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def publish(self, day, payload, kind='文案素材'):
        with redirect_stdout(io.StringIO()):
            PACK['publish'](self.root, day, kind, {'sample.txt': payload})
        return self.root / day.isoformat() / f'武子恒-整船跟踪-{kind}.zip'

    def test_same_day_replaces_in_place(self):
        package = self.publish(FIRST, b'old')
        self.publish(FIRST, b'new')
        self.assertEqual(list(self.root.rglob('*.zip')), [package])
        with ZipFile(package) as archive:
            self.assertEqual(archive.read('sample.txt'), b'new')

    def test_only_matching_package_moves_and_empty_date_is_removed(self):
        writing = self.publish(FIRST, b'old')
        art = self.publish(FIRST, b'art', '美工素材')
        original = art.read_bytes()
        self.publish(NEXT, b'new')
        self.assertFalse(writing.exists())
        self.assertEqual(art.read_bytes(), original)
        self.publish(NEXT, b'new art', '美工素材')
        self.assertFalse(art.parent.exists())

    def test_failed_build_preserves_existing_package(self):
        package = self.publish(FIRST, b'original')
        original = package.read_bytes()
        with self.assertRaises(FileNotFoundError):
            self.publish(FIRST, self.root / 'missing.txt')
        with self.assertRaises(ValueError):
            self.publish(NEXT, b'')
        self.assertFalse((self.root / NEXT.isoformat()).exists())
        self.assertEqual(list(self.root.rglob('*.zip')), [package])
        self.assertEqual(package.read_bytes(), original)

    def test_earlier_date_cannot_replace_newer_package(self):
        package = self.publish(NEXT, b'latest')
        original = package.read_bytes()
        with self.assertRaises(ValueError):
            self.publish(FIRST, b'older')
        self.assertEqual(list(self.root.rglob('*.zip')), [package])
        self.assertEqual(package.read_bytes(), original)

    def test_crossing_rows_keep_only_the_requested_clip(self):
        path = self.root / 'frames.csv'
        header = 'clip,frame_index,note\n'
        demo = '01_demo_raw,72,独立片段\n'
        crossing = '02_crossing_raw,72,"部分可见,漏检"\n02_crossing_raw,88,换号\n'
        path.write_text(header + demo + crossing, encoding='utf-8-sig')
        rows = csv.reader(io.StringIO(PACK['crossing_rows'](path).decode('utf-8')))
        self.assertEqual(list(rows), list(csv.reader(io.StringIO(header + crossing))))
        path.write_text(header + demo, encoding='utf-8')
        with self.assertRaises(ValueError):
            PACK['crossing_rows'](path)


if __name__ == '__main__':
    unittest.main()
