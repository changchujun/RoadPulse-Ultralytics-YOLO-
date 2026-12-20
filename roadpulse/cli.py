"""Command-line interface for RoadPulse."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from .config import ConfigError, load_config
from .pipeline import analyze_video


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="roadpulse",
        description="RoadPulse：基于 Ultralytics YOLO 的方向感知车辆越线计数与报表工具",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze = subparsers.add_parser("analyze", help="分析一段本地视频并导出标注视频与统计报表")
    analyze.add_argument("--source", required=True, help="输入视频路径，如 sample_data/car-detection.mp4")
    analyze.add_argument(
        "--config",
        default="roadpulse/configs/car_detection_demo.json",
        help="场景配置（区域、计数线、目标类别）的 JSON 路径",
    )
    analyze.add_argument("--output", default="runs/demo", help="输出目录，默认 runs/demo")
    analyze.add_argument("--model", default="models/yolo26s.pt", help="YOLO 权重路径，默认 models/yolo26s.pt")
    analyze.add_argument("--conf", type=float, default=0.25, help="检测置信度阈值，默认 0.25")
    analyze.add_argument("--iou", type=float, default=0.45, help="NMS IoU 阈值，默认 0.45")
    analyze.add_argument("--imgsz", type=int, default=640, help="推理输入边长，默认 640")
    analyze.add_argument("--tracker", default="bytetrack.yaml", help="Ultralytics 跟踪器配置，默认 bytetrack.yaml")
    analyze.add_argument("--device", default="auto", help="auto / cpu / cuda:0，默认 auto")
    analyze.add_argument(
        "--agnostic-nms",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="跨类别 NMS 去重，默认开启，避免同一车辆被同时识别为多个类别",
    )
    analyze.add_argument("--max-gap", type=int, default=3, help="允许的最大检测缺帧数，默认 3")
    analyze.add_argument("--bucket-seconds", type=float, default=5.0, help="时间分桶宽度（秒），默认 5")
    return parser


def _print_result(result) -> None:
    report = result.report
    video = report["video"]
    runtime = report["runtime"]
    print("\nRoadPulse 分析完成")
    print(
        f"  视频：{video['filename']}  {video['width']}×{video['height']}  "
        f"{video['fps']:.3f} FPS  {video['duration_s']:.2f} 秒"
    )
    print(
        f"  设备：{report['parameters']['device_used']}    "
        f"处理耗时：{runtime['processing_seconds']:.2f} 秒    "
        f"吞吐：{runtime['throughput_fps']:.2f} FPS"
    )
    print(f"  过线事件：{report['total_events']}    轨迹 ID 数：{report['tracked_objects']}")
    for line in report["lines"]:
        print(
            f"  [{line['line_id']}] {line['line_name']}："
            f"{line['positive_label']} {line['positive_total']}  |  "
            f"{line['negative_label']} {line['negative_total']}  |  合计 {line['total']}"
        )
    print(f"\n  标注视频：{result.annotated_video}")
    print(f"  事件日志：{result.events_csv}")
    print(f"  汇总 CSV：{result.summary_csv}")
    print(f"  汇总 JSON：{result.summary_json}")
    print("\n  提示：total_events 是各计数线事件之和；同一辆车经过多条线会在每条线上各计一次。")


def main(argv: Sequence[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except (OSError, AttributeError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "analyze":
        try:
            config = load_config(args.config)
            result = analyze_video(
                args.source,
                config,
                args.output,
                model_path=args.model,
                confidence=args.conf,
                iou=args.iou,
                imgsz=args.imgsz,
                tracker=args.tracker,
                device=args.device,
                agnostic_nms=args.agnostic_nms,
                max_gap_frames=args.max_gap,
                bucket_seconds=args.bucket_seconds,
            )
        except (ConfigError, FileNotFoundError, ValueError, RuntimeError) as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        _print_result(result)
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
