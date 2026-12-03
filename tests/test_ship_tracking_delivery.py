"""Check the committed evidence with Python's standard library, without re-rendering."""

from collections import Counter, defaultdict
import csv
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1] / 'docs/deliverables/ship-tracking'
SPECS = {
    'blender-reference': (24, {'approach_raw': 192}),
    'blender-aerial': (12, {'01_demo_raw': 144, '02_crossing_raw': 144}),
    'gazebo': (12, {'01_demo_raw': 192, '02_crossing_raw': 192}),
}


def rows(scene, table):
    with (ROOT / scene / (table + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def key(row):
    return row['clip'], row['camera_id'], int(row['frame_index'])


class DeliveryTest(unittest.TestCase):
    def test_frame_records_agree(self):
        for scene, (fps, lengths) in SPECS.items():
            with self.subTest(scene=scene):
                timeline = rows(scene, 'frame-timeline')
                expected = {(clip, 'CAM01', i) for clip, n in lengths.items() for i in range(n)}
                self.assertEqual(len(timeline), len(expected))
                self.assertEqual(set(map(key, timeline)), expected)
                tracks = defaultdict(list)
                for row in rows(scene, 'tracks'):
                    tracks[key(row)].append(int(row['track_id']))
                counts = Counter(map(key, rows(scene, 'detections')))
                self.assertTrue(set(tracks) | set(counts) <= expected)
                for row in timeline:
                    k = key(row)
                    self.assertAlmostEqual(float(row['timestamp_s']), k[2] / fps, places=5)
                    self.assertEqual(int(row['detections']), counts[k], k)
                    self.assertEqual(int(row['active_tracks']), len(tracks[k]), k)
                    self.assertEqual(row['track_ids'], '|'.join(map(str, sorted(tracks[k]))), k)
                if (ROOT / scene / 'failure-events.csv').exists():
                    for event in rows(scene, 'failure-events'):
                        k = key(event)
                        self.assertIn(k, expected)
                        self.assertEqual(int(event['detections_in_frame']), counts[k], k)
                        if event['track_id']:
                            self.assertIn(int(event['track_id']), tracks[k], k)

    def test_single_ship(self):
        frames = rows('blender-reference', 'frame-timeline')
        self.assertTrue(all(r['track_ids'] == '1' for r in frames))
        self.assertEqual([int(r['frame_index']) for r in frames if int(r['detections']) > 1],
                         [181, 186, 187, 188])

    def test_crossing(self):
        frames = {int(r['frame_index']): r for r in rows('blender-aerial', 'frame-timeline')
                  if r['clip'] == '02_crossing_raw'}
        self.assertTrue(all('1' in r['track_ids'].split('|') for r in frames.values()))
        self.assertEqual(frames[59]['track_ids'], '1|2')
        self.assertTrue(all(frames[i]['track_ids'] == '1' for i in range(60, 88)))
        self.assertEqual(frames[72]['detections'], '1')
        self.assertEqual(frames[88]['track_ids'], '1|8')
        events = {(int(r['frame_index']), r['event']) for r in rows('blender-aerial', 'failure-events')
                  if r['clip'] == '02_crossing_raw' and r['physical_ship'] == 'B'}
        self.assertIn((72, 'missed_visible'), events)
        self.assertIn((88, 'id_switch'), events)


if __name__ == '__main__':
    unittest.main()
