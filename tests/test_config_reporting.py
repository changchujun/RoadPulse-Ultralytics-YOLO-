import csv
import json
from dataclasses import replace

import pytest

from roadpulse.config import AnalysisConfig, ConfigError, config_from_json
from roadpulse.counter import TrackObservation, TrafficCounter
from roadpulse.reporting import (
    build_summary,
    build_time_series,
    write_events_csv,
    write_summary_csv,
)


def config_dict():
    return {
        "schema_version": 1,
        "name": "测试场景",
        "description": "用于自动化测试",
        "anchor": "bottom_center",
        "count_classes": ["car", "truck"],
        "zones": [
            {
                "id": "road",
                "name": "道路",
                "points": [[0.05, 0.05], [0.95, 0.05], [0.95, 0.95], [0.05, 0.95]],
            }
        ],
        "lines": [
            {
                "id": "L1",
                "name": "中心断面",
                "start": [0.1, 0.5],
                "end": [0.9, 0.5],
                "positive_label": "向下",
                "negative_label": "向上",
                "zone_ids": ["road"],
            }
        ],
    }


def test_round_trip_config_and_json_bom():
    config = config_from_json("\ufeff" + json.dumps(config_dict(), ensure_ascii=False))
    assert config.to_dict() == config_dict()
    assert AnalysisConfig.from_dict(config.to_dict()) == config


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda d: d["lines"][0].update(start=[-0.1, 0.5]), "0 到 1"),
        (lambda d: d["lines"][0].update(zone_ids=["missing"]), "不存在的区域"),
        (lambda d: d["lines"].append(dict(d["lines"][0])), "重复的 id"),
        (lambda d: d["zones"][0].update(points=[[0.1, 0.1], [0.2, 0.2], [0.3, 0.3]]), "面积"),
        (lambda d: d["lines"][0].update(end=[0.1, 0.5]), "不能重合"),
        (lambda d: d.update(count_classes=[]), "至少需要一个类别"),
        (lambda d: d["lines"][0].update(positive_label=""), "非空字符串"),
    ],
)
def test_invalid_config_is_rejected_with_actionable_message(mutation, message):
    data = config_dict()
    mutation(data)
    with pytest.raises(ConfigError, match=message):
        AnalysisConfig.from_dict(data)


def test_invalid_json_reports_line_and_column():
    with pytest.raises(ConfigError, match="JSON 语法错误"):
        config_from_json('{"name": "x",}')


def test_summary_zero_fills_and_all_exports(tmp_path):
    config = AnalysisConfig.from_dict(config_dict())
    counter = TrafficCounter(config)
    counter.update(0, 0.0, [TrackObservation(1, "car", (0.3, 0.4)), TrackObservation(2, "truck", (0.7, 0.4))])
    counter.update(1, 0.1, [TrackObservation(1, "car", (0.3, 0.6)), TrackObservation(2, "truck", (0.7, 0.6))])
    events = list(counter.events)
    summary = build_summary(events, config, counter.seen_track_ids, duration_s=12.0, bucket_seconds=5.0)
    line = summary["lines"][0]
    assert summary["total_events"] == 2
    assert summary["tracked_objects"] == 2
    assert line["positive_total"] == 2
    assert line["negative_total"] == 0
    assert line["positive_classes"] == {"car": 1, "truck": 1}
    assert line["negative_classes"] == {"car": 0, "truck": 0}
    # Empty trailing buckets from a partial final interval are omitted.
    assert [b["total"] for b in summary["time_series"]["buckets"]] == [2]
    # A non-empty final partial interval is retained.
    late_event = replace(events[0], timestamp_s=11.0)
    assert [b["total"] for b in build_time_series([events[0], late_event], 12.0)["buckets"]] == [1, 0, 1]
    negative_only = build_time_series([replace(events[0], direction="negative")], 1.0)
    assert negative_only["buckets"][0]["negative"] == 1

    events_path = write_events_csv(events, tmp_path / "events.csv")
    summary_path = write_summary_csv(summary, tmp_path / "summary.csv")
    with events_path.open(encoding="utf-8-sig", newline="") as handle:
        event_rows = list(csv.DictReader(handle))
    with summary_path.open(encoding="utf-8-sig", newline="") as handle:
        summary_rows = list(csv.DictReader(handle))
    assert len(event_rows) == 2
    assert event_rows[0]["direction_label"] == "向下"
    assert event_rows[0]["line_name"] == "中心断面"
    assert len(summary_rows) == 4  # two directions × two configured classes
    assert sum(int(row["count"]) for row in summary_rows) == 2
    assert any(row["class_name"] == "truck" and row["count"] == "0" for row in summary_rows)
