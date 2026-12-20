"""Stateful, tracker-ID based directional line-crossing counter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .config import AnalysisConfig, CountingLine
from .geometry import Point, point_in_polygon, segment_line_crossing


@dataclass(frozen=True)
class TrackObservation:
    """One tracked vehicle anchor in one frame, using normalized image coordinates."""

    track_id: int
    class_name: str
    anchor: Point


@dataclass(frozen=True)
class CrossingEvent:
    """A confirmed first crossing of one tripwire by one tracked object in one direction."""

    frame_index: int
    timestamp_s: float
    track_id: int
    class_name: str
    line_id: str
    line_name: str
    direction: str
    direction_label: str
    zone_ids: tuple[str, ...] = ()


@dataclass
class _TrackState:
    anchor: Point
    frame_index: int


class TrafficCounter:
    """Count unique directional crossings while filtering by normalized ROI polygons.

    Each ``(line_id, track_id, direction)`` tuple is counted at most once. A second crossing
    in the opposite direction is a separate directional event. When a track is missing for
    more than ``max_gap_frames``, only its previous-point history is reset so that unrelated
    positions separated by a long gap are never joined into a false crossing.
    """

    def __init__(self, config: AnalysisConfig, max_gap_frames: int = 3) -> None:
        config.validate()
        if max_gap_frames < 0:
            raise ValueError("max_gap_frames 不能为负数")
        self.config = config
        self.max_gap_frames = max_gap_frames
        self._zones = {zone.id: zone for zone in config.zones}
        self._states: dict[int, _TrackState] = {}
        self._counted: set[tuple[str, int, str]] = set()
        self._events: list[CrossingEvent] = []
        self._seen_track_ids: set[int] = set()
        self._last_frame = -1

    @property
    def events(self) -> tuple[CrossingEvent, ...]:
        return tuple(self._events)

    @property
    def seen_track_ids(self) -> frozenset[int]:
        return frozenset(self._seen_track_ids)

    def _inside_any_zone(self, point: Point, line: CountingLine) -> bool:
        if not line.zone_ids:
            return True
        return any(point_in_polygon(point, self._zones[zone_id].points) for zone_id in line.zone_ids)

    def update(
        self,
        frame_index: int,
        timestamp_s: float,
        observations: Iterable[TrackObservation],
    ) -> list[CrossingEvent]:
        """Consume one frame of tracked anchors and return the events created by this frame."""

        if frame_index < self._last_frame:
            raise ValueError("frame_index 必须随时间单调不减")
        self._last_frame = frame_index
        created: list[CrossingEvent] = []
        handled: set[int] = set()
        for obs in observations:
            if obs.track_id in handled:
                continue
            handled.add(obs.track_id)
            self._seen_track_ids.add(obs.track_id)
            state = self._states.get(obs.track_id)
            if state is None or frame_index - state.frame_index > self.max_gap_frames:
                self._states[obs.track_id] = _TrackState(obs.anchor, frame_index)
                continue
            if frame_index == state.frame_index:
                # Multiple calls for one frame are unusual; keep the latest anchor but do not count within-frame motion.
                self._states[obs.track_id] = _TrackState(obs.anchor, frame_index)
                continue
            previous = state.anchor
            for line in self.config.lines:
                hit = segment_line_crossing(previous, obs.anchor, line.start, line.end)
                if hit is None:
                    continue
                direction, _, intersection = hit
                if not self._inside_any_zone(intersection, line):
                    continue
                key = (line.id, obs.track_id, direction)
                if key in self._counted:
                    continue
                self._counted.add(key)
                label = line.positive_label if direction == "positive" else line.negative_label
                event = CrossingEvent(
                    frame_index=frame_index,
                    timestamp_s=float(timestamp_s),
                    track_id=obs.track_id,
                    class_name=obs.class_name,
                    line_id=line.id,
                    line_name=line.name,
                    direction=direction,
                    direction_label=label,
                    zone_ids=line.zone_ids,
                )
                created.append(event)
                self._events.append(event)
            self._states[obs.track_id] = _TrackState(obs.anchor, frame_index)
        return created
