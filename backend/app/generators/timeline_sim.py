"""Forward-simulates a `StoryboardSpec` into sampled entity poses over
time, for the viewer to animate. Pure kinematics, not physically exact --
good enough for visual review, not for validating actual scenario physics
(that's what the compiled .xosc/.xodr + a real simulator are for).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from app.generators import road_geometry
from app.scenario_spec.models import ManeuverSpec, RoadNetworkSpec, ScenarioSpec, TriggerSpec

DT = 0.1
DEFAULT_DURATION_S = 20.0
MAX_DURATION_S = 60.0
LATE_TIME_TRIGGER_THRESHOLD_S = 15.0
LATE_TIME_TRIGGER_PADDING_S = 5.0
DEFAULT_MANEUVER_DURATION_S = 3.0
DEFAULT_REACHES_POSITION_TOLERANCE_M = 2.0
KPH_TO_MPS = 1.0 / 3.6


@dataclass
class _EntityState:
    road_id: int
    s: float
    speed_mps: float
    current_lane_id: int
    lateral_offset: float  # current effective lateral offset from the reference line

    # Active lane-change transition (lateral_offset interpolation), if any.
    lane_change_start_t: Optional[float] = None
    lane_change_duration: float = 0.0
    lane_change_from_offset: float = 0.0
    lane_change_to_offset: float = 0.0
    lane_change_to_lane_id: int = 0

    # Active speed transition (speed_change or stop), if any.
    speed_change_start_t: Optional[float] = None
    speed_change_duration: float = 0.0
    speed_change_from_speed: float = 0.0
    speed_change_to_speed: float = 0.0


def _compute_duration_s(spec: ScenarioSpec) -> float:
    duration = DEFAULT_DURATION_S
    for maneuver in spec.storyboard.maneuvers:
        trigger = maneuver.trigger
        if (
            trigger.type == "time"
            and trigger.value_s is not None
            and trigger.value_s > LATE_TIME_TRIGGER_THRESHOLD_S
        ):
            duration = max(duration, trigger.value_s + LATE_TIME_TRIGGER_PADDING_S)
    return min(duration, MAX_DURATION_S)


def _update_transitions(state: _EntityState, t: float) -> None:
    if state.speed_change_start_t is not None:
        duration = state.speed_change_duration
        progress = 1.0 if duration <= 0 else _clamp01((t - state.speed_change_start_t) / duration)
        state.speed_mps = _lerp(
            state.speed_change_from_speed, state.speed_change_to_speed, progress
        )

    if state.lane_change_start_t is not None:
        duration = state.lane_change_duration
        progress = 1.0 if duration <= 0 else _clamp01((t - state.lane_change_start_t) / duration)
        eased = 0.5 - 0.5 * math.cos(math.pi * progress)
        state.lateral_offset = _lerp(
            state.lane_change_from_offset, state.lane_change_to_offset, eased
        )
        if progress >= 1.0:
            state.current_lane_id = state.lane_change_to_lane_id


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _lerp(a: float, b: float, progress: float) -> float:
    return a + (b - a) * progress


def _trigger_fires(
    trigger: TriggerSpec,
    maneuver: ManeuverSpec,
    t: float,
    states: dict[str, _EntityState],
    road_network: RoadNetworkSpec,
) -> bool:
    actor = states[maneuver.actor_id]

    if trigger.type == "time":
        return trigger.value_s is not None and t >= trigger.value_s

    if trigger.type == "reaches_position":
        if trigger.road_id is None or trigger.s_offset_m is None:
            return False
        if trigger.road_id != actor.road_id:
            return False
        tolerance = (
            trigger.tolerance_m
            if trigger.tolerance_m is not None
            else DEFAULT_REACHES_POSITION_TOLERANCE_M
        )
        return abs(actor.s - trigger.s_offset_m) <= tolerance

    if trigger.type == "relative_distance":
        if trigger.reference_actor_id is None or trigger.distance_m is None:
            return False
        reference = states.get(trigger.reference_actor_id)
        if reference is None:
            return False
        if actor.road_id == reference.road_id:
            diff = abs(actor.s - reference.s)
        else:
            diff = abs(
                (road_network.length_m - actor.s) - (road_network.length_m - reference.s)
            )
        return diff <= trigger.distance_m

    return False


def _start_maneuver(
    maneuver: ManeuverSpec, states: dict[str, _EntityState], road_network: RoadNetworkSpec, t: float
) -> None:
    actor = states[maneuver.actor_id]
    params = maneuver.action_params

    if maneuver.action == "lane_change":
        target_lane_id = params["target_lane_id"]
        actor.lane_change_start_t = t
        actor.lane_change_duration = params.get("duration_s", DEFAULT_MANEUVER_DURATION_S)
        actor.lane_change_from_offset = actor.lateral_offset
        actor.lane_change_to_offset = road_geometry.lane_lateral_offset(
            road_network, actor.road_id, target_lane_id
        )
        actor.lane_change_to_lane_id = target_lane_id

    elif maneuver.action == "speed_change":
        target_speed_kph = params["target_speed_kph"]
        actor.speed_change_start_t = t
        actor.speed_change_duration = params.get("duration_s", DEFAULT_MANEUVER_DURATION_S)
        actor.speed_change_from_speed = actor.speed_mps
        actor.speed_change_to_speed = target_speed_kph * KPH_TO_MPS

    elif maneuver.action == "stop":
        actor.speed_change_start_t = t
        actor.speed_change_duration = params.get("duration_s", DEFAULT_MANEUVER_DURATION_S)
        actor.speed_change_from_speed = actor.speed_mps
        actor.speed_change_to_speed = 0.0


def simulate_timeline(spec: ScenarioSpec) -> list[dict]:
    road_network = spec.road_network
    duration_s = _compute_duration_s(spec)

    states: dict[str, _EntityState] = {}
    for entity in spec.entities:
        lateral_offset = road_geometry.lane_lateral_offset(
            road_network, entity.init_position.road_id, entity.init_position.lane_id
        )
        states[entity.id] = _EntityState(
            road_id=entity.init_position.road_id,
            s=entity.init_position.s_offset_m,
            speed_mps=entity.init_speed_kph * KPH_TO_MPS,
            current_lane_id=entity.init_position.lane_id,
            lateral_offset=lateral_offset,
        )

    fired = [False] * len(spec.storyboard.maneuvers)
    n_steps = int(round(duration_s / DT)) + 1
    frames: list[dict] = []

    for step in range(n_steps):
        t = round(step * DT, 6)

        for state in states.values():
            _update_transitions(state, t)

        for idx, maneuver in enumerate(spec.storyboard.maneuvers):
            if fired[idx]:
                continue
            if _trigger_fires(maneuver.trigger, maneuver, t, states, road_network):
                fired[idx] = True
                _start_maneuver(maneuver, states, road_network, t)

        poses = []
        for entity in spec.entities:
            state = states[entity.id]
            ref_x, ref_y, heading = road_geometry.reference_point(road_network, state.road_id, state.s)
            px, py = road_geometry.perpendicular_vector(heading)
            x = ref_x + px * state.lateral_offset
            y = ref_y + py * state.lateral_offset
            poses.append(
                {"entity_id": entity.id, "x": x, "y": y, "z": 0.0, "heading_rad": heading}
            )
        frames.append({"t": t, "poses": poses})

        for state in states.values():
            state.s += state.speed_mps * DT

    return frames
