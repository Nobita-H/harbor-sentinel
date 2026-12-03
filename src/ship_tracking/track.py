import argparse
from collections import deque
import csv
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace

import cv2
import numpy as np
import torch
from ultralytics import YOLO
from ultralytics.trackers.byte_tracker import BYTETracker


COLORS = [(65, 196, 255), (137, 227, 80), (238, 152, 105), (88, 165, 249)]
IDENTITY = ('clip', 'camera_id', 'frame_index', 'timestamp_s')
BOX = ('x_min', 'y_min', 'x_max', 'y_max')
TRACKS = (*IDENTITY, 'track_id', 'confidence', *BOX, 'center_x', 'center_y')
DETECTIONS = (*IDENTITY, 'detection_index', 'confidence', *BOX)
TIMELINE = (*IDENTITY, 'detections', 'active_tracks', 'track_ids')


def write_label(frame, label, x, baseline, color):
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = max(1.0, frame.shape[1] / 960)
    font_scale = 0.51 * scale
    thickness = round(scale)
    pad = round(5 * scale)
    (width, height), _ = cv2.getTextSize(label, font, font_scale, thickness)
    baseline = max(height + 2 * pad, baseline)
    x = min(max(x, 0), max(0, frame.shape[1] - width - 2 * pad))
    cv2.rectangle(frame, (x, baseline - height - round(7 * scale)),
                  (x + width + 2 * pad, baseline + pad), color, -1)
    cv2.putText(frame, label, (x + pad, baseline), font, font_scale,
                (17, 27, 34), thickness, cv2.LINE_AA)


def track_clip(video, output, model, boat_class, tracks, detections, timeline, args):
    capture = cv2.VideoCapture(str(video))
    fps = capture.get(cv2.CAP_PROP_FPS)
    frame_total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    overlay_scale = max(1.0, width / 960)
    line_width = round(2 * overlay_scale)
    if not (fps > 0 and frame_total > 0 and width > 0 and height > 0):
        raise ValueError(f'Invalid source video: {video.name}')

    tracker = BYTETracker(SimpleNamespace(
        track_high_thresh=args.track_threshold, track_low_thresh=args.confidence,
        new_track_thresh=args.track_threshold, track_buffer=30, match_thresh=0.8, fuse_score=True,
    ), frame_rate=round(fps))
    history = {}
    last_seen = {}
    filename = output / f'{video.stem.removesuffix("_raw")}_tracked.mp4'
    temporary = filename.with_name(f'{filename.stem}.partial.mp4')
    command = [
        'ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-f', 'rawvideo',
        '-pix_fmt', 'bgr24', '-video_size', f'{width}x{height}', '-framerate', str(fps),
        '-i', 'pipe:0', '-c:v', 'libx264', '-threads', '3', '-crf', '17',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(temporary),
    ]
    frame_count = 0
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for index, result in enumerate(model.predict(
            source=str(video), stream=True, verbose=False, device=args.device,
            imgsz=args.image_size, conf=args.confidence, classes=[boat_class],
        )):
            frame_count += 1
            identity = (video.stem, args.camera, index, f'{index / fps:.6f}')
            boxes = result.boxes.cpu().numpy()
            for det_index, (x1, y1, x2, y2, confidence, _) in enumerate(boxes.data):
                detections.writerow((*identity, det_index, f'{confidence:.4f}',
                                     *(round(float(v), 2) for v in (x1, y1, x2, y2))))
            active = tracker.update(boxes, result.orig_img)
            frame = result.orig_img.copy()
            ids = []
            for x1, y1, x2, y2, raw_id, confidence, _, _ in active:
                track_id = int(raw_id)
                ids.append(track_id)
                x1, y1 = max(0.0, float(x1)), max(0.0, float(y1))
                x2, y2 = min(width - 1.0, float(x2)), min(height - 1.0, float(y2))
                center = ((x1 + x2) / 2, (y1 + y2) / 2)
                tracks.writerow((*identity, track_id, f'{confidence:.4f}',
                                 *(round(v, 2) for v in (x1, y1, x2, y2, *center))))
                if last_seen.get(track_id) != index - 1:
                    history[track_id] = deque(maxlen=24)
                history[track_id].append(tuple(map(round, center)))
                last_seen[track_id] = index
                color = COLORS[(track_id - 1) % len(COLORS)]
                if len(history[track_id]) > 1:
                    cv2.polylines(frame, [np.asarray(history[track_id], dtype=np.int32)],
                                  False, color, line_width, cv2.LINE_AA)
                cv2.rectangle(frame, (round(x1), round(y1)), (round(x2), round(y2)), color, line_width)
                label_y = round(y1) - round(4 * overlay_scale)
                write_label(frame, f'BOAT ID {track_id:02d}  {confidence:.2f}', round(x1), label_y, color)
            timeline.writerow((*identity, len(boxes), len(ids), '|'.join(map(str, sorted(ids)))))
            write_label(frame, f'{args.source_label}  {args.camera}  FRAME {index:04d}  {index/fps:05.2f}s',
                        round(12 * overlay_scale), round(29 * overlay_scale), (230, 239, 244))
            encoder.stdin.write(frame.tobytes())
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise RuntimeError(f'Unable to encode {filename.name}')
    if frame_count != frame_total:
        raise RuntimeError(f'{video.name}: decoded {frame_count} of {frame_total} frames')
    temporary.replace(filename)
    print(f'{filename.name}: {frame_count} frames at {fps:g} fps', flush=True)


def main():
    parser = argparse.ArgumentParser(description='YOLO and ByteTrack for full-frame vessel tracking')
    parser.add_argument('videos', nargs='+', type=Path)
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--camera', default='CAM01')
    parser.add_argument('--source-label', default='GAZEBO SIM')
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--image-size', type=int, default=960)
    parser.add_argument('--confidence', type=float, default=0.10)
    parser.add_argument('--track-threshold', type=float, default=0.25)
    args = parser.parse_args()
    if not 0 < args.confidence < args.track_threshold <= 1:
        parser.error('Require 0 < --confidence < --track-threshold <= 1')
    if len({clip.stem.removesuffix('_raw') for clip in args.videos}) != len(args.videos):
        parser.error('Each source clip must have a distinct name')
    args.output.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(5)
    cv2.setNumThreads(2)
    model = YOLO(str(args.weights))
    boat_class = next(k for k, name in model.names.items() if name == 'boat')

    with tempfile.TemporaryDirectory(prefix='.tracking-', dir=args.output) as temporary:
        stage = Path(temporary)
        with (stage / 'tracks.csv').open('w', encoding='utf-8', newline='') as t, \
             (stage / 'detections.csv').open('w', encoding='utf-8', newline='') as d, \
             (stage / 'frame-timeline.csv').open('w', encoding='utf-8', newline='') as f:
            tracks, detections, timeline = csv.writer(t), csv.writer(d), csv.writer(f)
            tracks.writerow(TRACKS)
            detections.writerow(DETECTIONS)
            timeline.writerow(TIMELINE)
            for video in args.videos:
                track_clip(video, stage, model, boat_class, tracks, detections, timeline, args)
        for item in stage.iterdir():
            item.replace(args.output / item.name)


if __name__ == '__main__':
    main()
