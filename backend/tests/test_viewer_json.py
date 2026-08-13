"""Tests for the Phase 3 viewer scene pipeline: road_geometry,
timeline_sim, and viewer_json combined."""

from __future__ import annotations

import json
import math
import os

from app.generators import road_geometry
from app.generators.viewer_json import build_viewer_scene
from app.scenario_spec.models import RoadNetworkSpec, ScenarioSpec

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "fixed_spec.json")


def _load_fixed_spec() -> ScenarioSpec:
    with open(FIXTURE_PATH, "r", encoding="utf-8") as f:
        return ScenarioSpec.model_validate(json.load(f))


def _is_finite(value: float) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value)


def test_viewer_scene_shape_for_fixed_spec():
    spec = _load_fixed_spec()
    scene = build_viewer_scene(spec)

    lanes = scene["road"]["lanes"]
    assert len(lanes) > 0
    for lane in lanes:
        assert len(lane["centerline"]) >= 2

    entities = scene["entities"]
    assert len(entities) == len(spec.entities)
    entity_ids = {e["id"] for e in entities}
    assert entity_ids == {entity.id for entity in spec.entities}

    frames = scene["frames"]
    assert len(frames) > 0
    assert frames[0]["t"] == 0.0

    for frame in frames:
        assert len(frame["poses"]) == len(spec.entities)
        for pose in frame["poses"]:
            assert _is_finite(pose["x"])
            assert _is_finite(pose["y"])
            assert _is_finite(pose["z"])
            assert _is_finite(pose["heading_rad"])


def test_ego_and_truck_move_forward_over_time():
    spec = _load_fixed_spec()
    scene = build_viewer_scene(spec)
    frames = scene["frames"]

    def x_of(entity_id: str, frame: dict) -> float:
        return next(p["x"] for p in frame["poses"] if p["entity_id"] == entity_id)

    # straight_highway: world x == s, so x should increase monotonically
    # (both entities travel forward for the whole fixture timeline).
    first, last = frames[0], frames[-1]
    assert x_of("ego", last) > x_of("ego", first)
    assert x_of("truck", last) > x_of("truck", first)


def test_simple_intersection_lanes_and_positions():
    road_network = RoadNetworkSpec(
        template="simple_intersection",
        num_lanes_forward=1,
        num_lanes_backward=1,
        lane_width_m=3.5,
        length_m=50.0,
        speed_limit_kph=50.0,
        intersecting_num_lanes=1,
    )

    lanes = road_geometry.sample_lane_centerlines(road_network)
    road_ids = {lane["road_id"] for lane in lanes}
    assert road_ids == {1, 2, 3, 4}

    for road_id in (1, 2, 3, 4):
        x, y, _heading = road_geometry.resolve_world_position(
            road_network, road_id, lane_id=-1, s_offset_m=road_network.length_m
        )
        # All arms meet at the junction (world origin); allow for the small
        # lane lateral offset (half a lane width for a single-lane arm).
        assert math.hypot(x, y) < road_network.lane_width_m
