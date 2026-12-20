"""Loading and validation for RoadPulse scene configurations."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

Point = tuple[float, float]


class ConfigError(ValueError):
    """Raised when a scene configuration is structurally or geometrically invalid."""


def _as_point(value: Any, location: str) -> Point:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ConfigError(f"{location} 必须是 [x, y] 两个数")
    try:
        x, y = float(value[0]), float(value[1])
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{location} 的坐标必须是数字") from exc
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ConfigError(f"{location} 的坐标必须是有限数字")
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ConfigError(f"{location} 的坐标必须在 0 到 1 之间（归一化坐标）")
    return x, y


def _as_text(value: Any, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{location} 必须是非空字符串")
    return value.strip()


def _as_id(value: Any, location: str) -> str:
    text = _as_text(value, location)
    if any(ch.isspace() for ch in text):
        raise ConfigError(f"{location} 不能包含空白字符：{text!r}")
    return text


@dataclass(frozen=True)
class Zone:
    """A normalized polygon that optionally restricts where a line may count."""

    id: str
    name: str
    points: tuple[Point, ...]

    @classmethod
    def from_dict(cls, data: Any, index: int) -> Zone:
        if not isinstance(data, Mapping):
            raise ConfigError(f"zones[{index}] 必须是对象")
        location = f"zones[{index}]"
        raw_points = data.get("points")
        if not isinstance(raw_points, list) or len(raw_points) < 3:
            raise ConfigError(f"{location}.points 至少需要 3 个顶点")
        points = tuple(_as_point(p, f"{location}.points[{j}]") for j, p in enumerate(raw_points))
        return cls(
            id=_as_id(data.get("id"), f"{location}.id"),
            name=_as_text(data.get("name"), f"{location}.name"),
            points=points,
        )

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "points": [list(p) for p in self.points]}


@dataclass(frozen=True)
class CountingLine:
    """A directed virtual tripwire; labels describe its two crossing directions."""

    id: str
    name: str
    start: Point
    end: Point
    positive_label: str
    negative_label: str
    zone_ids: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: Any, index: int) -> CountingLine:
        if not isinstance(data, Mapping):
            raise ConfigError(f"lines[{index}] 必须是对象")
        location = f"lines[{index}]"
        raw_zones = data.get("zone_ids", [])
        if not isinstance(raw_zones, list):
            raise ConfigError(f"{location}.zone_ids 必须是数组")
        zone_ids = tuple(_as_id(z, f"{location}.zone_ids[{j}]") for j, z in enumerate(raw_zones))
        if len(set(zone_ids)) != len(zone_ids):
            raise ConfigError(f"{location}.zone_ids 不能有重复项")
        return cls(
            id=_as_id(data.get("id"), f"{location}.id"),
            name=_as_text(data.get("name"), f"{location}.name"),
            start=_as_point(data.get("start"), f"{location}.start"),
            end=_as_point(data.get("end"), f"{location}.end"),
            positive_label=_as_text(data.get("positive_label"), f"{location}.positive_label"),
            negative_label=_as_text(data.get("negative_label"), f"{location}.negative_label"),
            zone_ids=zone_ids,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "start": list(self.start),
            "end": list(self.end),
            "positive_label": self.positive_label,
            "negative_label": self.negative_label,
            "zone_ids": list(self.zone_ids),
        }


@dataclass(frozen=True)
class AnalysisConfig:
    """The complete scene definition used by both the CLI and the Streamlit UI."""

    name: str
    description: str
    zones: tuple[Zone, ...]
    lines: tuple[CountingLine, ...]
    count_classes: tuple[str, ...]
    anchor: str = "bottom_center"
    schema_version: int = 1

    def validate(self) -> None:
        if self.schema_version != 1:
            raise ConfigError("仅支持 schema_version = 1")
        _as_text(self.name, "name")
        if not isinstance(self.description, str):
            raise ConfigError("description 必须是字符串")
        zone_ids = [zone.id for zone in self.zones]
        if len(set(zone_ids)) != len(zone_ids):
            raise ConfigError("zones 中存在重复的 id")
        zone_set = set(zone_ids)
        for zone in self.zones:
            # Accessing these fields also makes manually constructed dataclasses fail early with a clear message.
            for j, point in enumerate(zone.points):
                _as_point(point, f"zone {zone.id}.points[{j}]")
            if len(zone.points) < 3:
                raise ConfigError(f"区域 {zone.id!r} 至少需要 3 个顶点")
            area = abs(
                sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(zone.points, zone.points[1:] + zone.points[:1]))
            )
            if area <= 1e-12:
                raise ConfigError(f"区域 {zone.id!r} 的面积必须大于 0")
        if not self.lines:
            raise ConfigError("至少需要一条计数线")
        line_ids = [line.id for line in self.lines]
        if len(set(line_ids)) != len(line_ids):
            raise ConfigError("lines 中存在重复的 id")
        for line in self.lines:
            dx, dy = line.end[0] - line.start[0], line.end[1] - line.start[1]
            if math.hypot(dx, dy) <= 1e-9:
                raise ConfigError(f"计数线 {line.id!r} 的起点和终点不能重合")
            unknown = set(line.zone_ids) - zone_set
            if unknown:
                raise ConfigError(f"计数线 {line.id!r} 引用了不存在的区域：{sorted(unknown)}")
        if not self.count_classes:
            raise ConfigError("count_classes 至少需要一个类别")
        if len(set(self.count_classes)) != len(self.count_classes):
            raise ConfigError("count_classes 不能有重复项")
        if self.anchor not in {"bottom_center", "center"}:
            raise ConfigError("anchor 只能是 'bottom_center' 或 'center'")

    @classmethod
    def from_dict(cls, data: Any) -> AnalysisConfig:
        if not isinstance(data, Mapping):
            raise ConfigError("场景配置的顶层必须是 JSON 对象")
        zones = tuple(Zone.from_dict(item, i) for i, item in enumerate(data.get("zones", [])))
        lines_raw = data.get("lines")
        if not isinstance(lines_raw, list):
            raise ConfigError("lines 必须是数组")
        lines = tuple(CountingLine.from_dict(item, i) for i, item in enumerate(lines_raw))
        classes_raw = data.get("count_classes")
        if not isinstance(classes_raw, list):
            raise ConfigError("count_classes 必须是数组")
        count_classes = tuple(_as_text(item, f"count_classes[{i}]") for i, item in enumerate(classes_raw))
        description = data.get("description", "")
        if not isinstance(description, str):
            raise ConfigError("description 必须是字符串")
        anchor = data.get("anchor", "bottom_center")
        if not isinstance(anchor, str):
            raise ConfigError("anchor 必须是字符串")
        schema_version = data.get("schema_version", 1)
        if schema_version != 1:
            raise ConfigError("仅支持 schema_version = 1")
        config = cls(
            name=_as_text(data.get("name"), "name"),
            description=description,
            zones=zones,
            lines=lines,
            count_classes=count_classes,
            anchor=anchor,
            schema_version=1,
        )
        config.validate()
        return config

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "description": self.description,
            "anchor": self.anchor,
            "count_classes": list(self.count_classes),
            "zones": [zone.to_dict() for zone in self.zones],
            "lines": [line.to_dict() for line in self.lines],
        }


def config_from_json(text: str) -> AnalysisConfig:
    """Parse a configuration from JSON text, including editor-clipboard BOMs."""

    try:
        data = json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"JSON 语法错误（第 {exc.lineno} 行第 {exc.colno} 列）：{exc.msg}") from exc
    return AnalysisConfig.from_dict(data)


def load_config(path: str | Path) -> AnalysisConfig:
    """Load and validate a normalized scene configuration from disk."""

    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ConfigError(f"无法读取配置文件 {source}：{exc}") from exc
    return config_from_json(text)
