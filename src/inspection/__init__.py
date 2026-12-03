"""技术4：锚泊船图像质量判读与补拍回执。"""

from .quality import PART_LABELS, REQUIRED_PARTS, Thresholds, run_inspection

__all__ = ["PART_LABELS", "REQUIRED_PARTS", "Thresholds", "run_inspection"]
