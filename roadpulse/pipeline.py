"""End-to-end video analysis pipeline: YOLO tracking -> counting -> overlays -> reports."""

from __future__ import annotations

import hashlib
import math
import os
import platform
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from . import __version__
from .config import AnalysisConfig
from .counter import CrossingEvent, TrackObservation, TrafficCounter
from .drawing import DetectionAnnotation, OverlayRenderer
from .reporting import (
    build_summary,
    write_events_csv,
    write_json,
    write_summary_csv,
)

ProgressCallback = Callable[[float, str], None]
UPSTREAM_COMMIT = "fb789f2e537f592f3b768619e4a21cb1aebdffbf"


@dataclass(frozen=True)
class AnalysisResult:
    """Paths and structured results from one completed analysis."""

    output_dir: Path
    annotated_video: Path
    events_csv: Path
    summary_csv: Path
    summary_json: Path
    report: dict[str, Any]


class _FFmpegWriter:
    """Stream BGR frames to a browser-friendly H.264 MP4 using the system FFmpeg."""

    def __init__(self, target: Path, width: int, height: int, fps: float) -> None:
        executable = shutil.which("ffmpeg")
        if not executable:
            raise RuntimeError("未找到 FFmpeg。请先安装 FFmpeg 并把它加入 PATH，然后重新运行。")
        self.target = target
        command = [
            executable,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{width}x{height}",
            "-r",
            f"{fps:.6f}",
            "-i",
            "-",
            "-an",
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(target),
        ]
        self._process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    def write(self, frame: np.ndarray) -> None:
        if self._process.stdin is None:
            raise RuntimeError("FFmpeg 输入管道不可用")
        try:
            self._process.stdin.write(np.ascontiguousarray(frame).tobytes())
        except BrokenPipeError as exc:
            self._raise_encoder_error(exc)

    def _raise_encoder_error(self, cause: Exception | None = None) -> None:
        if self._process.poll() is None:
            self._process.kill()
        stderr = self._process.stderr.read().decode("utf-8", errors="replace") if self._process.stderr else ""
        detail = stderr.strip().splitlines()[-1] if stderr.strip() else "FFmpeg 未返回错误详情"
        raise RuntimeError(f"标注视频编码失败：{detail}") from cause

    def close(self) -> None:
        if self._process.stdin is not None:
            self._process.stdin.close()
        stderr = self._process.stderr.read().decode("utf-8", errors="replace") if self._process.stderr else ""
        return_code = self._process.wait()
        if return_code != 0:
            detail = stderr.strip().splitlines()[-1] if stderr.strip() else f"退出码 {return_code}"
            raise RuntimeError(f"标注视频编码失败：{detail}")

    def abort(self) -> None:
        if self._process.poll() is None:
            self._process.kill()
        try:
            if self._process.stdin is not None:
                self._process.stdin.close()
            self._process.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _runtime_versions(device: str) -> dict[str, Any]:
    import PIL
    import torch

    import ultralytics

    gpu_name: str | None = None
    if str(device).startswith("cuda") and torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "roadpulse": __version__,
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
        "cuda_runtime": torch.version.cuda,
        "gpu": gpu_name,
        "opencv": cv2.__version__,
        "numpy": np.__version__,
        "pillow": PIL.__version__,
    }


def _observations_from_result(
    result: Any,
    class_names: dict[int, str],
    width: int,
    height: int,
    anchor: str,
) -> tuple[list[TrackObservation], list[DetectionAnnotation]]:
    boxes = result.boxes
    if boxes is None or len(boxes) == 0 or boxes.id is None:
        return [], []
    xyxy = boxes.xyxy.detach().cpu().numpy()
    ids = boxes.id.detach().cpu().numpy()
    classes = boxes.cls.detach().cpu().numpy()
    confidences = boxes.conf.detach().cpu().numpy()
    observations: list[TrackObservation] = []
    annotations: list[DetectionAnnotation] = []
    for box, track_id, class_id, confidence in zip(xyxy, ids, classes, confidences):
        x1, y1, x2, y2 = (float(v) for v in box)
        class_name = class_names[int(class_id)]
        anchor_y = y2 if anchor == "bottom_center" else (y1 + y2) / 2.0
        anchor_norm = (((x1 + x2) / 2.0) / width, anchor_y / height)
        observations.append(TrackObservation(int(track_id), class_name, anchor_norm))
        annotations.append(
            DetectionAnnotation(
                bbox=(x1, y1, x2, y2),
                track_id=int(track_id),
                class_name=class_name,
                confidence=float(confidence),
            )
        )
    return observations, annotations


def _console_progress(fraction: float, message: str) -> None:
    if message.startswith("分析中"):
        return
    print(f"[RoadPulse] {message}", flush=True)


def analyze_video(
    source: str | Path,
    config: AnalysisConfig,
    output_dir: str | Path,
    *,
    model_path: str | Path = "models/yolo26s.pt",
    confidence: float = 0.25,
    iou: float = 0.45,
    imgsz: int = 640,
    tracker: str = "bytetrack.yaml",
    device: str = "auto",
    agnostic_nms: bool = True,
    max_gap_frames: int = 3,
    bucket_seconds: float = 5.0,
    progress: ProgressCallback | None = None,
) -> AnalysisResult:
    """Analyze a video and write the annotated MP4, event log, and summary reports."""

    config.validate()
    if not 0.0 < confidence <= 1.0:
        raise ValueError("置信度阈值 confidence 必须在 (0, 1] 范围内")
    if not 0.0 < iou <= 1.0:
        raise ValueError("IoU 阈值必须在 (0, 1] 范围内")
    if imgsz <= 0:
        raise ValueError("imgsz 必须为正整数")
    video_path = Path(source)
    if not video_path.is_file():
        raise FileNotFoundError(f"找不到输入视频：{video_path}")
    report_progress = progress or _console_progress
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    annotated_path = out / "annotated.mp4"
    events_path = out / "events.csv"
    summary_csv_path = out / "summary.csv"
    summary_json_path = out / "summary.json"

    # Keep Ultralytics' generated settings file out of the tracked source tree.
    os.environ.setdefault(
        "YOLO_CONFIG_DIR", str(Path(__file__).resolve().parents[1] / "runs" / "ultralytics_config")
    )
    import torch

    from ultralytics import YOLO

    report_progress(0.01, "正在加载检测模型…")
    if device == "auto":
        resolved_device = "cuda:0" if torch.cuda.is_available() else "cpu"
    else:
        resolved_device = device
    model = YOLO(str(model_path))
    raw_names = model.names
    class_names = (
        {int(index): str(name) for index, name in raw_names.items()}
        if isinstance(raw_names, dict)
        else {index: str(name) for index, name in enumerate(raw_names)}
    )
    name_to_id = {name: index for index, name in class_names.items()}
    missing = [name for name in config.count_classes if name not in name_to_id]
    if missing:
        raise ValueError(f"模型 {model_path} 不包含配置中的类别：{missing}；可用类别：{sorted(name_to_id)}")
    class_ids = [name_to_id[name] for name in config.count_classes]
    weight_path = Path(model_path)
    if not weight_path.exists():
        # Some Ultralytics versions download to the working directory instead of the requested relative path.
        fallback = Path(weight_path.name)
        if fallback.exists():
            weight_path = fallback
    weight_sha256 = _sha256_file(weight_path) if weight_path.exists() else None
    weight_bytes = weight_path.stat().st_size if weight_path.exists() else None
    version_info = _runtime_versions(resolved_device)

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(f"无法打开视频：{video_path}")
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    if not math.isfinite(fps) or fps <= 0:
        capture.release()
        raise RuntimeError("无法读取视频帧率，不能计算事件时间戳。")
    reported_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    counter = TrafficCounter(config, max_gap_frames=max_gap_frames)
    counts = {(line.id, direction): 0 for line in config.lines for direction in ("positive", "negative")}
    writer: _FFmpegWriter | None = None
    renderer: OverlayRenderer | None = None
    frames = 0
    started = time.perf_counter()
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frames == 0:
                height, width = frame.shape[:2]
                renderer = OverlayRenderer(config, width, height)
                writer = _FFmpegWriter(annotated_path, width + renderer.panel_width, height, fps)
            assert renderer is not None and writer is not None
            results = model.track(
                frame,
                persist=True,
                classes=class_ids,
                conf=confidence,
                iou=iou,
                imgsz=imgsz,
                tracker=tracker,
                device=resolved_device,
                agnostic_nms=agnostic_nms,
                verbose=False,
            )
            result = results[0]
            observations, annotations = _observations_from_result(result, class_names, width, height, config.anchor)
            new_events = counter.update(frames, frames / fps, observations)
            for event in new_events:
                counts[(event.line_id, event.direction)] += 1
            annotated = renderer.render(
                frame,
                detections=annotations,
                counts=counts,
                frame_index=frames,
                fps=fps,
                dashboard=True,
                total_frames=reported_frames if reported_frames > 0 else None,
            )
            writer.write(annotated)
            frames += 1
            if reported_frames > 0:
                fraction = 0.04 + 0.90 * min(1.0, frames / reported_frames)
            else:
                fraction = 0.04 + 0.45 * (1.0 - math.exp(-frames / 120.0))
            report_progress(min(0.95, fraction), f"分析中：已处理 {frames} 帧")
        if frames == 0:
            raise RuntimeError("视频中没有可读取的帧，请检查文件是否完整。")
        assert writer is not None and renderer is not None
        writer.close()
        writer = None
        processing_s = time.perf_counter() - started
        report_progress(0.96, "正在汇总统计并导出报表…")
        events: tuple[CrossingEvent, ...] = counter.events
        duration_s = frames / fps
        summary = build_summary(
            events,
            config,
            counter.seen_track_ids,
            duration_s=duration_s,
            bucket_seconds=bucket_seconds,
        )
        write_events_csv(events, events_path)
        write_summary_csv(summary, summary_csv_path)
        report: dict[str, Any] = {
            "schema_version": 1,
            "project": {
                "name": "RoadPulse",
                "version": __version__,
                "upstream": "ultralytics/ultralytics",
                "upstream_commit": UPSTREAM_COMMIT,
            },
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "video": {
                "filename": video_path.name,
                "width": int(width),
                "height": int(height),
                "fps": round(fps, 6),
                "frames_processed": frames,
                "duration_s": round(duration_s, 6),
                "sha256": _sha256_file(video_path),
            },
            "model": {
                "weights": Path(model_path).name,
                "sha256": weight_sha256,
                "size_bytes": weight_bytes,
            },
            "parameters": {
                "confidence": confidence,
                "iou": iou,
                "imgsz": imgsz,
                "tracker": tracker,
                "device_requested": device,
                "device_used": resolved_device,
                "agnostic_nms": agnostic_nms,
                "anchor": config.anchor,
                "max_gap_frames": max_gap_frames,
                "bucket_seconds": bucket_seconds,
            },
            "config": config.to_dict(),
            "runtime": {
                "processing_seconds": round(processing_s, 3),
                "throughput_fps": round(frames / processing_s, 3) if processing_s > 0 else None,
            },
            "environment": version_info,
            **summary,
        }
        write_json(report, summary_json_path)
        report_progress(1.0, "分析完成")
        return AnalysisResult(
            output_dir=out,
            annotated_video=annotated_path,
            events_csv=events_path,
            summary_csv=summary_csv_path,
            summary_json=summary_json_path,
            report=report,
        )
    except BaseException:
        if writer is not None:
            writer.abort()
        raise
    finally:
        capture.release()
