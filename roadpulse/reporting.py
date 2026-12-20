"""Tabular and JSON exports for RoadPulse counting results."""

from __future__ import annotations

import csv
import json
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .config import AnalysisConfig
from .counter import CrossingEvent


def build_summary(
    events: Sequence[CrossingEvent],
    config: AnalysisConfig,
    seen_track_ids: frozenset[int] | set[int],
    duration_s: float,
    bucket_seconds: float = 5.0,
) -> dict[str, Any]:
    """Build line/direction/class counts and a fixed-width event timeline."""

    lines: list[dict[str, Any]] = []
    classes = list(config.count_classes)
    for line in config.lines:
        item: dict[str, Any] = {
            "line_id": line.id,
            "line_name": line.name,
            "zone_ids": list(line.zone_ids),
        }
        for direction, field in (("positive", "positive_label"), ("negative", "negative_label")):
            matched = [event for event in events if event.line_id == line.id and event.direction == direction]
            class_counts = {name: 0 for name in classes}
            for event in matched:
                class_counts[event.class_name] = class_counts.get(event.class_name, 0) + 1
            item[f"{direction}_label"] = getattr(line, field)
            item[f"{direction}_total"] = len(matched)
            item[f"{direction}_classes"] = class_counts
        item["total"] = item["positive_total"] + item["negative_total"]
        lines.append(item)

    return {
        "total_events": len(events),
        "tracked_objects": len(seen_track_ids),
        "lines": lines,
        "time_series": build_time_series(events, duration_s, bucket_seconds),
    }


def build_time_series(
    events: Sequence[CrossingEvent],
    duration_s: float,
    bucket_seconds: float = 5.0,
) -> dict[str, Any]:
    """Aggregate directional events into fixed-width time buckets (zero-filled)."""

    if bucket_seconds <= 0:
        raise ValueError("bucket_seconds 必须大于 0")
    bucket_count = max(1, int(math.ceil(max(duration_s, 0.0) / bucket_seconds)))
    buckets = [
        {
            "start_s": round(i * bucket_seconds, 3),
            "end_s": round((i + 1) * bucket_seconds, 3),
            "positive": 0,
            "negative": 0,
            "total": 0,
        }
        for i in range(bucket_count)
    ]
    for event in events:
        index = min(bucket_count - 1, max(0, int(event.timestamp_s // bucket_seconds)))
        buckets[index][event.direction] += 1
        buckets[index]["total"] += 1
    # Drop empty trailing buckets caused by a short final partial interval (e.g. 30.16 s clip, 5 s bins).
    while len(buckets) > 1 and buckets[-1]["total"] == 0:
        buckets.pop()
    return {"bucket_seconds": bucket_seconds, "buckets": buckets}


def write_events_csv(events: Sequence[CrossingEvent], path: str | Path) -> Path:
    """Write one row per confirmed crossing, with a UTF-8 BOM for spreadsheet users."""

    target = Path(path)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "event_index",
                "frame_index",
                "timestamp_s",
                "track_id",
                "class_name",
                "line_id",
                "line_name",
                "direction",
                "direction_label",
                "zone_ids",
            ]
        )
        for index, event in enumerate(events, start=1):
            writer.writerow(
                [
                    index,
                    event.frame_index,
                    f"{event.timestamp_s:.3f}",
                    event.track_id,
                    event.class_name,
                    event.line_id,
                    event.line_name,
                    event.direction,
                    event.direction_label,
                    ";".join(event.zone_ids),
                ]
            )
    return target


def write_summary_csv(summary: dict[str, Any], path: str | Path) -> Path:
    """Write the long-form line × direction × class count table."""

    target = Path(path)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["line_id", "line_name", "direction", "direction_label", "class_name", "count"])
        for line in summary["lines"]:
            for direction in ("positive", "negative"):
                for class_name, count in line[f"{direction}_classes"].items():
                    writer.writerow(
                        [
                            line["line_id"],
                            line["line_name"],
                            direction,
                            line[f"{direction}_label"],
                            class_name,
                            count,
                        ]
                    )
    return target


def write_json(data: Any, path: str | Path) -> Path:
    """Write readable UTF-8 JSON without escaping Chinese labels."""

    target = Path(path)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
