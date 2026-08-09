"""Pydantic v2 models for the ScenarioSpec.

This is the structured representation that (in later phases) an LLM will
produce from a natural-language scenario description. In Phase 1 we work
from a single hand-authored fixture (see tests/fixtures/fixed_spec.json)
to de-risk the deterministic XOSC/XODR compilation pipeline before the LLM
is introduced.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

RoadTemplate = Literal[
    "straight_highway", "straight_urban", "simple_intersection", "curved_road"
]
EntityRole = Literal["ego", "other"]
CatalogType = Literal["car", "truck", "motorcycle", "pedestrian", "cyclist"]
ManeuverAction = Literal["lane_change", "speed_change", "stop"]
TriggerType = Literal["time", "reaches_position", "relative_distance"]
WeatherType = Literal["clear", "rain", "fog", "snow"]


class PositionSpec(BaseModel):
    """A position on the road network, expressed in OpenDRIVE road/lane
    coordinates."""

    road_id: int
    lane_id: int
    s_offset_m: float


class RoadNetworkSpec(BaseModel):
    """Parameters for one of the built-in road templates.

    Not all fields apply to every template:
    - ``curvature`` / ``arc_length_m`` are only used by ``curved_road``.
    - ``intersecting_num_lanes`` is only used by ``simple_intersection``
      (lane count of the cross street; defaults to ``num_lanes_forward``
      if omitted).
    """

    template: RoadTemplate
    num_lanes_forward: int
    num_lanes_backward: int
    lane_width_m: float
    length_m: float
    speed_limit_kph: float

    # curved_road only
    curvature: Optional[float] = None
    arc_length_m: Optional[float] = None

    # simple_intersection only
    intersecting_num_lanes: Optional[int] = None


class EntitySpec(BaseModel):
    """A single actor (ego or other) placed in the scenario."""

    id: str
    role: EntityRole
    catalog_type: CatalogType
    catalog_overrides: Optional[dict] = None
    init_position: PositionSpec
    init_speed_kph: float
    color: Optional[str] = None


class TriggerSpec(BaseModel):
    """A start trigger for a maneuver event.

    The relevant fields depend on ``type``:
    - ``time``: ``value_s``
    - ``reaches_position``: ``road_id``, ``lane_id``, ``s_offset_m``,
      ``tolerance_m``
    - ``relative_distance``: ``reference_actor_id``, ``distance_m``,
      ``freespace``
    """

    type: TriggerType

    # time
    value_s: Optional[float] = None

    # reaches_position
    road_id: Optional[int] = None
    lane_id: Optional[int] = None
    s_offset_m: Optional[float] = None
    tolerance_m: Optional[float] = None

    # relative_distance
    reference_actor_id: Optional[str] = None
    distance_m: Optional[float] = None
    freespace: Optional[bool] = None


class ManeuverSpec(BaseModel):
    """One maneuver performed by an actor, gated by a trigger.

    ``action_params`` is a plain dict validated ad-hoc by the xosc builder
    per ``action`` value, e.g.:
    - ``lane_change``: ``{"target_lane_id": int, "duration_s": float}``
    - ``speed_change``: ``{"target_speed_kph": float, "duration_s": float}``
    - ``stop``: ``{"duration_s": float}``
    """

    actor_id: str
    action: ManeuverAction
    action_params: dict = Field(default_factory=dict)
    trigger: TriggerSpec


class StoryboardSpec(BaseModel):
    maneuvers: list[ManeuverSpec] = Field(default_factory=list)


class EnvironmentSpec(BaseModel):
    weather: WeatherType
    time_of_day: str


class ScenarioMetadata(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    source_prompt: Optional[str] = None


class ScenarioSpec(BaseModel):
    spec_version: str
    metadata: ScenarioMetadata
    road_network: RoadNetworkSpec
    environment: EnvironmentSpec
    entities: list[EntitySpec]
    storyboard: StoryboardSpec
