from roadpulse.config import AnalysisConfig
from roadpulse.counter import TrackObservation, TrafficCounter


def make_config(line=None, zones=None):
    data = {
        "schema_version": 1,
        "name": "unit-test",
        "description": "test scene",
        "anchor": "bottom_center",
        "count_classes": ["car", "truck"],
        "zones": zones or [],
        "lines": [
            line
            or {
                "id": "L1",
                "name": "中心断面",
                "start": [0.1, 0.5],
                "end": [0.9, 0.5],
                "positive_label": "向下",
                "negative_label": "向上",
            }
        ],
    }
    return AnalysisConfig.from_dict(data)


def obs(track_id, y, class_name="car", x=0.5):
    return TrackObservation(track_id=track_id, class_name=class_name, anchor=(x, y))


def test_counts_once_per_direction_and_supports_return_crossing():
    counter = TrafficCounter(make_config())
    assert counter.update(0, 0.0, [obs(7, 0.3)]) == []
    assert counter.update(1, 0.1, [obs(7, 0.4)]) == []
    first = counter.update(2, 0.2, [obs(7, 0.6)])
    assert len(first) == 1
    assert (first[0].track_id, first[0].direction, first[0].direction_label) == (7, "positive", "向下")
    assert counter.update(3, 0.3, [obs(7, 0.7)]) == []
    # Wobble that stays on the same side must not create another positive event.
    assert counter.update(4, 0.4, [obs(7, 0.55)]) == []
    assert counter.update(5, 0.5, [obs(7, 0.65)]) == []
    back = counter.update(6, 0.6, [obs(7, 0.4)])
    assert len(back) == 1
    assert back[0].direction == "negative"
    assert back[0].direction_label == "向上"
    # The track already crossed downward once, so another downward pass is deduplicated.
    assert counter.update(7, 0.7, [obs(7, 0.6)]) == []
    assert len(counter.events) == 2
    assert counter.seen_track_ids == frozenset({7})


def test_different_tracks_and_classes_are_counted_independently():
    counter = TrafficCounter(make_config())
    counter.update(0, 0.0, [obs(1, 0.4, "car", 0.3)])
    counter.update(1, 0.1, [obs(1, 0.6, "car", 0.3), obs(2, 0.4, "truck", 0.6)])
    events = counter.update(2, 0.2, [obs(2, 0.6, "truck", 0.6)])
    assert [(e.track_id, e.class_name, e.direction) for e in events] == [(2, "truck", "positive")]
    assert len(counter.events) == 2
    assert counter.seen_track_ids == frozenset({1, 2})


def test_zone_filter_uses_crossing_point():
    zone = {
        "id": "left-lane",
        "name": "左侧车道",
        "points": [[0.0, 0.0], [0.5, 0.0], [0.5, 1.0], [0.0, 1.0]],
    }
    line = {
        "id": "L1",
        "name": "中心断面",
        "start": [0.1, 0.5],
        "end": [0.9, 0.5],
        "positive_label": "向下",
        "negative_label": "向上",
        "zone_ids": ["left-lane"],
    }
    counter = TrafficCounter(make_config(line=line, zones=[zone]))
    counter.update(0, 0.0, [obs(1, 0.4, x=0.25), obs(2, 0.4, x=0.8)])
    events = counter.update(1, 0.1, [obs(1, 0.6, x=0.25), obs(2, 0.6, x=0.8)])
    assert [e.track_id for e in events] == [1]
    assert events[0].zone_ids == ("left-lane",)
    assert counter.seen_track_ids == frozenset({1, 2})


def test_tripwire_endpoint_filter_rejects_paths_outside_segment():
    counter = TrafficCounter(make_config())
    counter.update(0, 0.0, [obs(1, 0.4, x=0.02)])
    assert counter.update(1, 0.1, [obs(1, 0.6, x=0.02)]) == []
    counter.update(2, 0.2, [obs(2, 0.4, x=0.1)])
    assert len(counter.update(3, 0.3, [obs(2, 0.6, x=0.1)])) == 1


def test_long_missing_gap_is_not_joined_as_false_crossing():
    counter = TrafficCounter(make_config(), max_gap_frames=3)
    counter.update(0, 0.0, [obs(1, 0.4)])
    assert counter.update(4, 0.4, [obs(1, 0.6)]) == []  # 4 missing frames: reset, no line check
    # History was reset, and the next consecutive movement is evaluated normally.
    assert counter.update(5, 0.5, [obs(1, 0.7)]) == []
    # A new, consecutive crossing after the reset is still possible in the other direction.
    assert len(counter.update(6, 0.6, [obs(1, 0.4)])) == 1
    assert counter.events[0].direction == "negative"


def test_track_counts_independently_on_multiple_lines():
    data = make_config().to_dict()
    data["lines"].append(
        {
            "id": "L2",
            "name": "下游断面",
            "start": [0.1, 0.65],
            "end": [0.9, 0.65],
            "positive_label": "向下",
            "negative_label": "向上",
        }
    )
    counter = TrafficCounter(AnalysisConfig.from_dict(data))
    counter.update(0, 0.0, [obs(9, 0.4)])
    first = counter.update(1, 0.1, [obs(9, 0.55)])
    assert [(e.line_id, e.direction) for e in first] == [("L1", "positive")]
    second = counter.update(2, 0.2, [obs(9, 0.7)])
    assert [(e.line_id, e.direction) for e in second] == [("L2", "positive")]
    assert len(counter.events) == 2
    assert counter.seen_track_ids == frozenset({9})
