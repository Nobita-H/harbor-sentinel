"""可解释的技术4基线：质量门控、必拍清单和标准化回执。

该模块不替代专业水尺读数。它先判断材料是否具备岸端复核条件，
并将补传、补拍、身份待核等动作交给调度/通信模块。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np


PART_LABELS = {
    "draft_bow_port": "左舷船首水尺",
    "draft_stern_port": "左舷船尾水尺",
    "draft_bow_starboard": "右舷船首水尺",
    "draft_stern_starboard": "右舷船尾水尺",
    "load_line_port": "左舷载重线",
    "load_line_starboard": "右舷载重线",
    "hull_port": "左舷船体",
    "hull_starboard": "右舷船体",
    "superstructure": "上层建筑",
    "nearby_water": "船旁水面",
}
REQUIRED_PARTS = list(PART_LABELS)
DRAFT_PARTS = {x for x in REQUIRED_PARTS if x.startswith("draft_")}


@dataclass
class Thresholds:
    min_width: int = 160
    min_height: int = 160
    blur_laplacian_min: float = 85.0
    contrast_std_min: float = 25.0
    glare_ratio_max: float = 0.12
    dark_ratio_max: float = 0.45
    bright_ratio_max: float = 0.45
    draft_edge_density_min: float = 0.025


@dataclass
class Assessment:
    schema_version: str
    task_id: str
    task_version: int
    vessel_id: str
    voyage_id: str | None
    part: str
    label: str
    frame_id: str
    camera_id: str | None
    track_id: int | None
    captured_at: str | None
    received_at: str | None
    upload_status: str
    status: str
    action: str
    reason_code: str | None
    quality_score: float
    reasons: list[str]
    metrics: dict[str, float | int]
    bbox_xyxy: list[int]
    source_image: str
    crop_image: str
    annotated_image: str


def _read(path: Path) -> np.ndarray:
    data = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"无法读取图片：{path}")
    return image


def _write(path: Path, image: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, encoded = cv2.imencode(path.suffix or ".jpg", image)
    if not ok:
        raise ValueError(f"无法保存图片：{path}")
    encoded.tofile(str(path))


def _bbox(raw: list[int] | None, width: int, height: int) -> list[int]:
    x1, y1, x2, y2 = map(int, raw or [0, 0, width, height])
    x1, x2 = sorted((max(0, x1), min(width, x2)))
    y1, y2 = sorted((max(0, y1), min(height, y2)))
    if x2 - x1 < 2 or y2 - y1 < 2:
        raise ValueError(f"无效目标框：{raw}")
    return [x1, y1, x2, y2]


def metrics(crop: np.ndarray) -> dict[str, float | int]:
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    glare = (hsv[:, :, 2] >= 253) & (hsv[:, :, 1] <= 35)
    edges = cv2.Canny(gray, 70, 160)
    return {
        "width": int(crop.shape[1]), "height": int(crop.shape[0]),
        "blur_laplacian": round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 3),
        "contrast_std": round(float(gray.std()), 3),
        "glare_ratio": round(float(glare.mean()), 5),
        "dark_ratio": round(float((gray <= 35).mean()), 5),
        "bright_ratio": round(float((gray >= 245).mean()), 5),
        "edge_density": round(float((edges > 0).mean()), 5),
    }


def _judge(part: str, m: dict[str, float | int], t: Thresholds) -> tuple[str, str, str | None, list[str], list[str]]:
    reasons: list[str] = []
    actions: list[str] = []
    if int(m["width"]) < t.min_width or int(m["height"]) < t.min_height:
        reasons.append("目标区域像素不足"); actions.append("靠近目标或提高变焦后复拍")
    if float(m["blur_laplacian"]) < t.blur_laplacian_min:
        reasons.append("画面失焦或存在运动模糊"); actions.append("稳定云台并重新对焦后复拍")
    if float(m["contrast_std"]) < t.contrast_std_min:
        reasons.append("局部对比度过低"); actions.append("调整曝光或观察角度后复拍")
    if float(m["glare_ratio"]) > t.glare_ratio_max:
        reasons.append("高光反光覆盖比例过高"); actions.append("改变水平角度或俯仰角避开反光")
    if float(m["dark_ratio"]) > t.dark_ratio_max:
        reasons.append("暗部占比过高"); actions.append("提高曝光或顺光复拍")
    if float(m["bright_ratio"]) > t.bright_ratio_max:
        reasons.append("过曝区域占比过高"); actions.append("降低曝光并换角度复拍")
    if part in DRAFT_PARTS and float(m["edge_density"]) < t.draft_edge_density_min:
        reasons.append("缺少足够刻度边缘，暂不能读数"); actions.append("拍摄包含连续相邻刻度和实际水线的近景")
    if not reasons:
        return "岸端可读", "人工复核", None, [], ["提交岸端人工复核；水尺读数须结合相邻刻度和实际水线"]
    codes = [("GLARE_BLOCKS_SCALE", "高光反光"), ("BLUR", "失焦"), ("LOW_CONTRAST", "对比度"), ("DRAFT_EDGES_MISSING", "刻度")]
    code = next((c for c, word in codes if any(word in r for r in reasons)), "IMAGE_NOT_READABLE")
    return "需要补拍", "换角度拍摄", code, reasons, list(dict.fromkeys(actions))


def _score(part: str, m: dict[str, float | int], t: Thresholds) -> float:
    vals = [
        min(1.0, min(float(m["width"]) / t.min_width, float(m["height"]) / t.min_height)),
        min(1.0, float(m["blur_laplacian"]) / max(t.blur_laplacian_min * 2, 1)),
        min(1.0, float(m["contrast_std"]) / max(t.contrast_std_min * 2, 1)),
        max(0.0, 1.0 - float(m["glare_ratio"]) / max(t.glare_ratio_max, 1e-6)),
        max(0.0, 1.0 - max(float(m["dark_ratio"]), float(m["bright_ratio"])) / max(t.dark_ratio_max, 1e-6)),
    ]
    if part in DRAFT_PARTS:
        vals.append(min(1.0, float(m["edge_density"]) / max(t.draft_edge_density_min * 2, 1e-6)))
    return round(100 * sum(vals) / len(vals), 1)


def assess(item: dict[str, Any], output: Path, t: Thresholds, task: dict[str, Any]) -> Assessment:
    source = Path(item["image"]).expanduser().resolve()
    image = _read(source)
    h, w = image.shape[:2]
    box = _bbox(item.get("bbox"), w, h)
    x1, y1, x2, y2 = box
    crop = image[y1:y2, x1:x2]
    m = metrics(crop)
    upload = item.get("upload_status", "received")
    if upload != "received":
        status, action, code, reasons, actions = "已拍未传", "优先补传", "NOT_RECEIVED", ["机端已有材料但岸端尚未收到"], ["暂停低优先级大文件，优先补传该裁图"]
    else:
        status, action, code, reasons, actions = _judge(item["part"], m, t)
    stem = f"{item.get('id', item.get('frame_id', source.stem))}_{item['part']}"
    crop_path = output / "crops" / f"{stem}.jpg"
    anno_path = output / "annotated" / f"{stem}.jpg"
    _write(crop_path, crop)
    marked = image.copy(); color = (30, 180, 30) if status == "岸端可读" else (20, 20, 230)
    cv2.rectangle(marked, (x1, y1), (x2, y2), color, 3)
    cv2.putText(marked, "PASS" if status == "岸端可读" else status, (x1, max(24, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, .7, color, 2)
    _write(anno_path, marked)
    return Assessment("harbor-sentinel.inspection.v1", task["task_id"], int(task.get("task_version", 1)), str(task["vessel_id"]), task.get("voyage_id"), item["part"], PART_LABELS[item["part"]], str(item.get("frame_id", item.get("id", source.stem))), item.get("camera_id"), item.get("track_id"), item.get("captured_at"), item.get("received_at"), upload, status, action, code, _score(item["part"], m, t), reasons, m, box, str(source), str(crop_path.resolve()), str(anno_path.resolve()))


def run_inspection(manifest_path: Path, output: Path) -> dict[str, Any]:
    task = json.loads(manifest_path.read_text(encoding="utf-8"))
    t = Thresholds(**task.get("thresholds", {}))
    results = [assess(x, output, t, task) for x in task.get("items", [])]
    by_part = {part: [r for r in results if r.part == part] for part in REQUIRED_PARTS}
    checklist = []
    for part, rows in by_part.items():
        readable = next((r for r in rows if r.status == "岸端可读"), None)
        best = max(rows, key=lambda r: r.quality_score) if rows else None
        checklist.append({"part": part, "label": PART_LABELS[part], "status": "岸端可读" if readable else (best.status if best else "尚未拍摄"), "best_quality_score": best.quality_score if best else None, "evidence": best.crop_image if best else None, "reasons": [] if readable else (best.reasons if best else ["没有该部位的候选图像"])})
    report = {
        "schema_version": "harbor-sentinel.inspection.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "task_id": task["task_id"], "task_version": int(task.get("task_version", 1)),
        "vessel_id": task["vessel_id"], "voyage_id": task.get("voyage_id"),
        "assigned_uav": task.get("assigned_uav"), "deadline": task.get("deadline"),
        "decision_notice": "自动结果只判断图像是否具备复核条件，不替代专业检验、法定吃水或污染结论。",
        "results": [asdict(r) for r in results], "checklist": checklist,
        "summary": {"submitted": len(results), "readable": sum(r.status == "岸端可读" for r in results), "retake": sum(r.status == "需要补拍" for r in results), "not_received": sum(r.status == "已拍未传" for r in results), "required_complete": sum(x["status"] == "岸端可读" for x in checklist), "required_total": len(REQUIRED_PARTS)},
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
