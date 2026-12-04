import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from src.inspection.quality import run_inspection


class InspectionDeliveryTest(unittest.TestCase):
    def _image(self, path, glare=False):
        image = np.full((360, 480, 3), 110, dtype=np.uint8)
        for y in range(30, 330, 24):
            cv2.line(image, (80, y), (400, y), (230, 230, 230), 4)
        cv2.putText(image, "2468", (140, 210), cv2.FONT_HERSHEY_SIMPLEX, 2, (10, 10, 10), 6)
        if glare:
            image[80:310, 100:380] = 255
        ok, encoded = cv2.imencode(".jpg", image)
        self.assertTrue(ok)
        encoded.tofile(str(path))

    def test_task4_contract_has_retake_and_received_states(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            clear = root / "clear.jpg"; glare = root / "glare.jpg"
            self._image(clear); self._image(glare, glare=True)
            manifest = {
                "task_id": "TASK-A07-V1", "task_version": 3, "vessel_id": "A-07", "voyage_id": "VOY-001",
                "assigned_uav": "UAV-02", "deadline": "2026-12-04T10:20:00+08:00",
                "items": [
                    {"id": "f1", "frame_id": "cam1_1", "camera_id": "CAM01", "track_id": 1, "image": str(clear), "part": "draft_bow_starboard", "captured_at": "2026-12-04T10:10:00+08:00", "received_at": "2026-12-04T10:10:02+08:00"},
                    {"id": "f2", "frame_id": "cam1_2", "camera_id": "CAM01", "track_id": 1, "image": str(glare), "part": "draft_bow_starboard", "upload_status": "received", "captured_at": "2026-12-04T10:10:03+08:00", "received_at": "2026-12-04T10:10:05+08:00"},
                    {"id": "f3", "frame_id": "cam1_3", "camera_id": "CAM01", "track_id": 1, "image": str(clear), "part": "load_line_starboard", "upload_status": "pending"},
                ],
            }
            task = root / "task.json"; task.write_text(json.dumps(manifest), encoding="utf-8")
            report = run_inspection(task, root / "out")
            self.assertEqual(report["summary"]["submitted"], 3)
            self.assertEqual(report["summary"]["not_received"], 1)
            self.assertEqual(report["summary"]["retake"], 1)
            self.assertEqual(report["results"][0]["track_id"], 1)
            self.assertEqual(report["results"][2]["action"], "优先补传")
            self.assertTrue((root / "out" / "report.json").exists())


if __name__ == "__main__":
    unittest.main()
