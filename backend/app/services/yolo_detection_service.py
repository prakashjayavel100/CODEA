from __future__ import annotations

import ast
import logging
import threading
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import cv2
import httpx
import numpy as np
import onnxruntime as ort

from app.config import get_settings

logger = logging.getLogger(__name__)

_COCO_FALLBACK_NAMES: dict[int, str] = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    4: "airplane",
    5: "bus",
    6: "train",
    7: "truck",
    8: "boat",
    9: "traffic light",
    14: "bird",
    24: "backpack",
    25: "umbrella",
    26: "handbag",
    28: "suitcase",
    39: "bottle",
    40: "wine glass",
    41: "cup",
    42: "fork",
    43: "knife",
    44: "spoon",
    45: "bowl",
    46: "banana",
    47: "apple",
    49: "orange",
    50: "broccoli",
    51: "carrot",
    56: "chair",
    57: "couch",
    58: "potted plant",
    60: "dining table",
    62: "tv",
    63: "laptop",
    64: "mouse",
    65: "remote",
    66: "keyboard",
    67: "cell phone",
    73: "book",
    75: "vase",
}

WASTE_CLASSES = {
    "bottle",
    "cup",
    "wine glass",
    "fork",
    "knife",
    "spoon",
    "bowl",
    "banana",
    "apple",
    "orange",
    "broccoli",
    "carrot",
    "plastic bottle",
    "plastic wrapper",
    "plastic",
    "trash",
    "litter",
    "garbage",
    "waste bag",
    "dustbin",
    "bin",
    "cardboard",
    "paper",
    "metal",
}

CONTAINER_OR_BAG_CLASSES = {"backpack", "handbag", "suitcase", "waste bag", "dustbin", "bin"}
PLANT_CLASSES = {"potted plant", "vase", "tree", "sapling", "plant", "greenery", "leaf"}
TECH_DISTRACTOR_CLASSES = {"laptop", "tv", "keyboard", "mouse", "remote", "cell phone"}

# Clarify small-ground-litter proxy detections transparently while preserving raw YOLO class
ECO_DISPLAY_LABELS = {
    "bottle": "plastic bottle",
    "cup": "disposable cup",
    "handbag": "waste/carry bag (handbag)",
    "backpack": "collection bag (backpack)",
    "book": "wrapper/paper item (book)",
    "bowl": "container/litter (bowl)",
    "potted plant": "plant/greenery",
}

# For waste/eco small objects we allow lower confidence on zoomed tiles; keep person stricter to avoid false people
PERSON_MIN_CONF = 0.42

# BGR bounding box colors tailored cleanly to environmental categories
CATEGORY_COLORS_BGR = {
    "waste": (30, 118, 225),       # Warm Amber/Orange
    "container": (140, 115, 25),   # Teal
    "plant": (52, 132, 34),        # Forest Green
    "person": (175, 110, 30),      # Calm Blue
    "other": (90, 102, 92),        # Slate
}

_MODEL_LOCK = threading.Lock()
_CACHED_SESSION: Optional[ort.InferenceSession] = None
_CACHED_NAMES: dict[int, str] = {}
_CACHED_MODEL_PATH: Optional[str] = None


@dataclass
class YoloSingleResult:
    detections: list[dict[str, Any]]
    counts: dict[str, int]
    waste_count: int
    plant_count: int
    person_count: int
    container_count: int
    avg_confidence: float
    annotated_jpeg_bytes: bytes


@dataclass
class YoloPairAnalysis:
    success: bool
    model_name: str
    before_detections: list[dict[str, Any]]
    after_detections: list[dict[str, Any]]
    before_counts: dict[str, int]
    after_counts: dict[str, int]
    comparison: dict[str, Any]
    before_annotated_bytes: Optional[bytes]
    after_annotated_bytes: Optional[bytes]
    error_message: Optional[str] = None

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "model_name": self.model_name,
            "before_detections": self.before_detections,
            "after_detections": self.after_detections,
            "before_counts": self.before_counts,
            "after_counts": self.after_counts,
            "comparison": self.comparison,
            "error_message": self.error_message,
        }


def _classify_eco_category(label: str) -> str:
    low = label.lower().strip()
    if low in WASTE_CLASSES:
        return "waste"
    if low in CONTAINER_OR_BAG_CLASSES:
        return "container"
    if low in PLANT_CLASSES:
        return "plant"
    if low == "person":
        return "person"
    return "other"


def _ensure_model_session() -> tuple[ort.InferenceSession, dict[int, str]]:
    """Lazily load and cache the configured YOLO ONNX Runtime session."""
    global _CACHED_SESSION, _CACHED_NAMES, _CACHED_MODEL_PATH
    settings = get_settings()
    model_path = Path(settings.YOLO_MODEL_PATH)
    model_path_str = str(model_path.resolve())

    with _MODEL_LOCK:
        if _CACHED_SESSION is not None and _CACHED_MODEL_PATH == model_path_str:
            return _CACHED_SESSION, _CACHED_NAMES

        if not model_path.exists():
            url = (settings.YOLO_MODEL_URL or "").strip()
            if not url:
                raise FileNotFoundError(f"YOLO model file missing at {model_path} and YOLO_MODEL_URL is unset.")
            model_path.parent.mkdir(parents=True, exist_ok=True)
            logger.info("Downloading configured YOLO ONNX weights from %s...", url)
            with httpx.Client(timeout=120.0, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
                model_path.write_bytes(resp.content)

        session = ort.InferenceSession(model_path_str, providers=["CPUExecutionProvider"])
        meta = session.get_modelmeta().custom_metadata_map or {}
        raw_names = meta.get("names")
        names: dict[int, str] = _COCO_FALLBACK_NAMES.copy()
        if raw_names:
            parsed = ast.literal_eval(raw_names)
            if isinstance(parsed, dict):
                names = {int(k): str(v) for k, v in parsed.items()}

        _CACHED_SESSION = session
        _CACHED_NAMES = names
        _CACHED_MODEL_PATH = model_path_str
        return session, names


def _letterbox(image: np.ndarray, size: int = 640) -> tuple[np.ndarray, float, int, int]:
    h, w = image.shape[:2]
    scale = min(size / w, size / h)
    nw, nh = int(round(w * scale)), int(round(h * scale))
    pad_w, pad_h = (size - nw) / 2.0, (size - nh) / 2.0
    top, bottom = int(round(pad_h - 0.1)), int(round(pad_h + 0.1))
    left, right = int(round(pad_w - 0.1)), int(round(pad_w + 0.1))

    resized = cv2.resize(image, (nw, nh), interpolation=cv2.INTER_LINEAR)
    padded = cv2.copyMakeBorder(
        resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(114, 114, 114)
    )
    return padded, scale, left, top


def _infer_region(
    session: ort.InferenceSession,
    bgr_region: np.ndarray,
    *,
    offset_x: int,
    offset_y: int,
    conf_thresh: float,
) -> tuple[list[list[float]], list[float], list[int]]:
    padded, scale, pad_left, pad_top = _letterbox(bgr_region, size=640)
    rgb = padded[:, :, ::-1].transpose(2, 0, 1).astype(np.float32) / 255.0
    inp = np.expand_dims(rgb, axis=0)

    input_name = session.get_inputs()[0].name
    raw_out = session.run(None, {input_name: inp})[0]
    preds = raw_out[0].T if raw_out.ndim == 3 else raw_out.T

    class_scores = preds[:, 4:]
    max_scores = class_scores.max(axis=1)
    class_ids = class_scores.argmax(axis=1)
    mask = max_scores >= conf_thresh
    if not np.any(mask):
        return [], [], []

    filtered_boxes = preds[mask, :4]
    filtered_scores = max_scores[mask]
    filtered_cls = class_ids[mask]

    x1 = (filtered_boxes[:, 0] - filtered_boxes[:, 2] / 2.0 - pad_left) / scale + offset_x
    y1 = (filtered_boxes[:, 1] - filtered_boxes[:, 3] / 2.0 - pad_top) / scale + offset_y
    bw = filtered_boxes[:, 2] / scale
    bh = filtered_boxes[:, 3] / scale

    return np.stack([x1, y1, bw, bh], axis=1).tolist(), filtered_scores.tolist(), filtered_cls.tolist()


def _run_single_detection(
    session: ort.InferenceSession,
    names: dict[int, str],
    image_bytes: bytes,
    conf_thresh: float,
    iou_thresh: float,
) -> YoloSingleResult:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("Unable to decode image bytes for YOLO detection.")

    h, w = bgr.shape[:2]
    # Multi-scale tiled detection: full frame + 2x2 overlapping tiles so small bottles/wrappers/litter are caught
    regions = [(0, 0, w, h)]
    if max(h, w) >= 500:
        regions.extend(
            [
                (0, 0, int(w * 0.58), int(h * 0.58)),
                (int(w * 0.42), 0, w, int(h * 0.58)),
                (0, int(h * 0.42), int(w * 0.58), h),
                (int(w * 0.42), int(h * 0.42), w, h),
            ]
        )

    all_xywh: list[list[float]] = []
    all_scores: list[float] = []
    all_cls: list[int] = []
    for rx1, ry1, rx2, ry2 in regions:
        tile = bgr[ry1:ry2, rx1:rx2]
        if tile.size == 0:
            continue
        b_list, s_list, c_list = _infer_region(
            session, tile, offset_x=rx1, offset_y=ry1, conf_thresh=conf_thresh
        )
        all_xywh.extend(b_list)
        all_scores.extend(s_list)
        all_cls.extend(c_list)

    detections: list[dict[str, Any]] = []
    if all_xywh:
        indices = cv2.dnn.NMSBoxes(all_xywh, all_scores, conf_thresh, iou_thresh)
        flat_indices = indices.flatten().tolist() if len(indices) > 0 else []

        for idx in flat_indices:
            raw_x, raw_y, raw_w, raw_h = all_xywh[idx]
            bx = max(0, int(round(raw_x)))
            by = max(0, int(round(raw_y)))
            bx2 = min(w - 1, int(round(raw_x + raw_w)))
            by2 = min(h - 1, int(round(raw_y + raw_h)))
            if bx2 <= bx or by2 <= by:
                continue

            cid = int(all_cls[idx])
            raw_label = names.get(cid, f"class_{cid}")
            conf = float(all_scores[idx])
            if raw_label == "person" and conf < PERSON_MIN_CONF:
                continue

            display_label = ECO_DISPLAY_LABELS.get(raw_label.lower(), raw_label)
            cat = _classify_eco_category(raw_label)
            if raw_label.lower() == "book":
                cat = "waste"
            detections.append(
                {
                    "label": display_label,
                    "raw_label": raw_label,
                    "category": cat,
                    "confidence": round(conf * 100.0, 1),
                    "bbox": [bx, by, bx2, by2],
                }
            )

    detections.sort(key=lambda d: d["confidence"], reverse=True)

    # Draw crisp rectangular bounding boxes with class name + confidence % kept inside frame bounds
    annotated = bgr.copy()
    thickness = max(2, int(round(min(h, w) / 280)))
    font_scale = max(0.45, min(0.78, min(h, w) / 1050.0))

    for det in detections:
        bx, by, bx2, by2 = det["bbox"]
        color = CATEGORY_COLORS_BGR.get(det["category"], CATEGORY_COLORS_BGR["other"])
        caption = f"{det['label']} {det['confidence']:.1f}%"

        cv2.rectangle(annotated, (bx, by), (bx2, by2), color, thickness)
        (tw, th), baseline = cv2.getTextSize(caption, cv2.FONT_HERSHEY_SIMPLEX, font_scale, max(1, thickness - 1))
        box_h = th + baseline + 6
        label_top = max(0, by - box_h) if by >= box_h else min(h - box_h, by + 2)
        label_left = min(max(0, bx), max(0, w - tw - 10))
        cv2.rectangle(
            annotated,
            (label_left, label_top),
            (min(w - 1, label_left + tw + 8), min(h - 1, label_top + box_h)),
            color,
            -1,
        )
        cv2.putText(
            annotated,
            caption,
            (label_left + 4, min(h - 4, label_top + th + 2)),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (255, 255, 255),
            max(1, thickness - 1),
            cv2.LINE_AA,
        )

    ok, encoded = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise ValueError("Failed to encode YOLO-annotated JPEG image.")

    counts = dict(Counter(d["label"] for d in detections))
    waste_count = sum(1 for d in detections if d["category"] == "waste")
    plant_count = sum(1 for d in detections if d["category"] == "plant")
    person_count = sum(1 for d in detections if d["category"] == "person")
    container_count = sum(1 for d in detections if d["category"] == "container")
    avg_conf = round(sum(d["confidence"] for d in detections) / len(detections), 1) if detections else 0.0

    return YoloSingleResult(
        detections=detections,
        counts=counts,
        waste_count=waste_count,
        plant_count=plant_count,
        person_count=person_count,
        container_count=container_count,
        avg_confidence=avg_conf,
        annotated_jpeg_bytes=encoded.tobytes(),
    )


def _build_pair_comparison(
    before: YoloSingleResult,
    after: YoloSingleResult,
    activity: dict[str, Any],
) -> dict[str, Any]:
    is_cleaning = activity.get("activity_type", "cleaning") == "cleaning"
    waste_delta = before.waste_count - after.waste_count
    waste_reduction_pct = (
        round((waste_delta / before.waste_count) * 100.0, 1)
        if before.waste_count > 0
        else 0.0
    )
    plant_delta = after.plant_count - before.plant_count

    if is_cleaning:
        if before.waste_count > 0 and after.waste_count < before.waste_count:
            summary = (
                f"YOLO detected {before.waste_count} countable waste/container object(s) in BEFORE "
                f"and {after.waste_count} in AFTER ({waste_reduction_pct:.0f}% object reduction). "
                "Groq Vision still verifies scene consistency and non-countable clutter/debris removal."
            )
        elif before.waste_count == 0 and after.waste_count == 0:
            summary = (
                f"YOLO detected {len(before.detections)} reference object(s) in BEFORE and "
                f"{len(after.detections)} in AFTER (small litter/wrappers may be sub-object scale; "
                "Groq Vision performs full visual scene comparison)."
            )
        elif after.waste_count > before.waste_count:
            summary = (
                f"YOLO detected MORE waste-related objects in AFTER ({after.waste_count}) than BEFORE ({before.waste_count}). "
                "Requires Groq Vision check for bag/collection vs added litter."
            )
        else:
            summary = (
                f"YOLO detected {before.waste_count} waste/item object(s) in BEFORE and {after.waste_count} in AFTER "
                "(no drop in countable waste objects)."
            )
    else:
        summary = (
            f"YOLO detected {len(before.detections)} object(s) in BEFORE (plants: {before.plant_count}, people: {before.person_count}) "
            f"and {len(after.detections)} object(s) in AFTER (plants: {after.plant_count}, people: {after.person_count}). "
            "Non-cleaning activity verified by Groq Vision against activity-specific criteria."
        )

    return {
        "activity_type": activity.get("activity_type", "cleaning"),
        "before_total_objects": len(before.detections),
        "after_total_objects": len(after.detections),
        "before_waste_count": before.waste_count,
        "after_waste_count": after.waste_count,
        "waste_count_delta": waste_delta,
        "waste_reduction_percent": waste_reduction_pct,
        "before_plant_count": before.plant_count,
        "after_plant_count": after.plant_count,
        "plant_count_delta": plant_delta,
        "before_avg_confidence": before.avg_confidence,
        "after_avg_confidence": after.avg_confidence,
        "summary": summary,
    }


def detect_and_annotate_pair(
    *,
    before_bytes: bytes,
    after_bytes: bytes,
    activity: dict[str, Any],
) -> YoloPairAnalysis:
    """Run YOLO object detection on both Before & After photos, draw boxes, and compute comparison."""
    settings = get_settings()
    model_name = settings.YOLO_MODEL_NAME
    try:
        session, names = _ensure_model_session()
        before_res = _run_single_detection(
            session,
            names,
            before_bytes,
            conf_thresh=float(settings.YOLO_CONFIDENCE_THRESHOLD),
            iou_thresh=float(settings.YOLO_IOU_THRESHOLD),
        )
        after_res = _run_single_detection(
            session,
            names,
            after_bytes,
            conf_thresh=float(settings.YOLO_CONFIDENCE_THRESHOLD),
            iou_thresh=float(settings.YOLO_IOU_THRESHOLD),
        )
        comparison = _build_pair_comparison(before_res, after_res, activity)
        return YoloPairAnalysis(
            success=True,
            model_name=model_name,
            before_detections=before_res.detections,
            after_detections=after_res.detections,
            before_counts=before_res.counts,
            after_counts=after_res.counts,
            comparison=comparison,
            before_annotated_bytes=before_res.annotated_jpeg_bytes,
            after_annotated_bytes=after_res.annotated_jpeg_bytes,
        )
    except Exception as exc:
        logger.warning("YOLO detection unavailable (%s): %s", type(exc).__name__, exc)
        return YoloPairAnalysis(
            success=False,
            model_name=model_name,
            before_detections=[],
            after_detections=[],
            before_counts={},
            after_counts={},
            comparison={
                "activity_type": activity.get("activity_type", "cleaning"),
                "summary": f"YOLO object detection could not run ({type(exc).__name__}); proceeding with Groq Vision AI check.",
            },
            before_annotated_bytes=None,
            after_annotated_bytes=None,
            error_message=f"YOLO detection failed safely: {exc}",
        )
