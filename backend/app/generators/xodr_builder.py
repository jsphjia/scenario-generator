"""Builds `scenariogeneration.xodr.OpenDrive` road networks from a
`RoadNetworkSpec`, one function per supported template.

Uses the modern, non-deprecated xodr API:
- `xodr.create_road(geometry, id, left_lanes, right_lanes, ...)` with
  `xodr.Line` / `xodr.Arc` geometry.
- `xodr.CommonJunctionCreator` for the intersection template (the
  `create_junction_roads` function is deprecated).
- `odr.adjust_roads_and_lanes()` is always called before returning.

Lane-direction convention: OpenDRIVE's right lanes (negative lane ids) are
built from `right_lanes` and used here for the "forward" direction (s
increasing); left lanes (positive ids) are the "backward"/oncoming
direction, built from `left_lanes`.
"""

from __future__ import annotations

import numpy as np
from scenariogeneration import xodr

from app.scenario_spec.models import RoadNetworkSpec

KPH_TO_MPS = 1.0 / 3.6


def _speed_mps(speed_limit_kph: float) -> float:
    return speed_limit_kph * KPH_TO_MPS


def _straight_road_network(
    name: str, spec: RoadNetworkSpec, road_type: "xodr.RoadType"
) -> xodr.OpenDrive:
    odr = xodr.OpenDrive(name)
    road = xodr.create_road(
        xodr.Line(spec.length_m),
        id=1,
        left_lanes=spec.num_lanes_backward,
        right_lanes=spec.num_lanes_forward,
        lane_width=spec.lane_width_m,
    )
    road.add_type(road_type, s=0, speed=_speed_mps(spec.speed_limit_kph), speed_unit="m/s")
    odr.add_road(road)
    odr.adjust_roads_and_lanes()
    return odr


def build_straight_highway(spec: RoadNetworkSpec) -> xodr.OpenDrive:
    return _straight_road_network("straight_highway", spec, xodr.RoadType.motorway)


def build_straight_urban(spec: RoadNetworkSpec) -> xodr.OpenDrive:
    return _straight_road_network("straight_urban", spec, xodr.RoadType.town)


def build_curved_road(spec: RoadNetworkSpec) -> xodr.OpenDrive:
    curvature = spec.curvature if spec.curvature is not None else 0.01
    arc_length = spec.arc_length_m if spec.arc_length_m is not None else spec.length_m

    odr = xodr.OpenDrive("curved_road")
    road = xodr.create_road(
        xodr.Arc(curvature=curvature, length=arc_length),
        id=1,
        left_lanes=spec.num_lanes_backward,
        right_lanes=spec.num_lanes_forward,
        lane_width=spec.lane_width_m,
    )
    road.add_type(
        xodr.RoadType.rural, s=0, speed=_speed_mps(spec.speed_limit_kph), speed_unit="m/s"
    )
    odr.add_road(road)
    odr.adjust_roads_and_lanes()
    return odr


def build_simple_intersection(spec: RoadNetworkSpec) -> xodr.OpenDrive:
    main_left = spec.num_lanes_backward
    main_right = spec.num_lanes_forward
    cross_lanes = (
        spec.intersecting_num_lanes
        if spec.intersecting_num_lanes is not None
        else spec.num_lanes_forward
    )
    leg_length = spec.length_m
    lane_width = spec.lane_width_m

    odr = xodr.OpenDrive("simple_intersection")

    north = xodr.create_road(
        xodr.Line(leg_length), id=1, left_lanes=main_left, right_lanes=main_right, lane_width=lane_width
    )
    east = xodr.create_road(
        xodr.Line(leg_length), id=2, left_lanes=cross_lanes, right_lanes=cross_lanes, lane_width=lane_width
    )
    south = xodr.create_road(
        xodr.Line(leg_length), id=3, left_lanes=main_left, right_lanes=main_right, lane_width=lane_width
    )
    west = xodr.create_road(
        xodr.Line(leg_length), id=4, left_lanes=cross_lanes, right_lanes=cross_lanes, lane_width=lane_width
    )

    for road in (north, east, south, west):
        road.add_type(
            xodr.RoadType.town, s=0, speed=_speed_mps(spec.speed_limit_kph), speed_unit="m/s"
        )
        odr.add_road(road)

    total_lanes = main_left + main_right + 2 * cross_lanes
    radius = max(10.0, lane_width * total_lanes)

    junction_creator = xodr.CommonJunctionCreator(id=100, name="simple_intersection_junction")
    junction_creator.add_incoming_road_circular_geometry(
        north, radius=radius, angle=np.pi / 2, road_connection="predecessor"
    )
    junction_creator.add_incoming_road_circular_geometry(
        east, radius=radius, angle=0, road_connection="predecessor"
    )
    junction_creator.add_incoming_road_circular_geometry(
        south, radius=radius, angle=-np.pi / 2, road_connection="predecessor"
    )
    junction_creator.add_incoming_road_circular_geometry(
        west, radius=radius, angle=np.pi, road_connection="predecessor"
    )

    # Connect every pair of incoming roads (a full 4-way crossing).
    junction_creator.add_connection(1, 2)
    junction_creator.add_connection(1, 3)
    junction_creator.add_connection(1, 4)
    junction_creator.add_connection(2, 3)
    junction_creator.add_connection(2, 4)
    junction_creator.add_connection(3, 4)

    odr.add_junction_creator(junction_creator)
    odr.adjust_roads_and_lanes()
    return odr


_BUILDERS = {
    "straight_highway": build_straight_highway,
    "straight_urban": build_straight_urban,
    "simple_intersection": build_simple_intersection,
    "curved_road": build_curved_road,
}


def build_road_network(spec: RoadNetworkSpec) -> xodr.OpenDrive:
    try:
        builder = _BUILDERS[spec.template]
    except KeyError as exc:
        raise ValueError(f"unknown road network template '{spec.template}'") from exc
    return builder(spec)
