"""Independent, simplified road geometry for the 3D viewer.

This module is deliberately decoupled from `app.generators.xodr_builder`
(which drives the real `scenariogeneration` OpenDRIVE compilation). The
viewer only needs approximate lane centerlines and a road/lane/s ->
world (x, y, heading) mapping for visualization -- it does not need to be
byte-for-byte consistent with the compiled .xodr geometry.

Coordinate conventions (must stay self-consistent across this module):
- z is always 0 (flat ground).
- Right lanes (negative lane_id) and left lanes (positive lane_id) are
  offset from the reference line along the perpendicular vector
  `(-sin(heading), cos(heading))`. Lane `-N` sits at signed lateral offset
  `-((N-1) + 0.5) * lane_width_m` along that perpendicular; lane `+N` sits
  at `+((N-1) + 0.5) * lane_width_m`.
"""

from __future__ import annotations

import math

from app.scenario_spec.models import RoadNetworkSpec

# (x, y) step used to sample curved reference lines for rendering.
_CURVE_SAMPLE_STEP_M = 5.0
# Step used to sample straight reference lines for rendering.
_STRAIGHT_SAMPLE_STEP_M = 25.0


def _lane_lateral_offset(lane_id: int, lane_width_m: float) -> float:
    """Signed lateral offset of a lane's centerline from the reference
    line, along the perpendicular vector (see module docstring)."""
    if lane_id == 0:
        return 0.0
    magnitude = (abs(lane_id) - 1 + 0.5) * lane_width_m
    return -magnitude if lane_id < 0 else magnitude


def perpendicular_vector(heading: float) -> tuple[float, float]:
    """Unit vector perpendicular to a heading, used for lane lateral
    offsets. Exposed for `app.generators.timeline_sim`, which needs to
    interpolate lateral offset directly during lane-change maneuvers."""
    return (-math.sin(heading), math.cos(heading))


_perpendicular = perpendicular_vector


def _apply_lateral_offset(
    x: float, y: float, heading: float, lateral_offset: float
) -> tuple[float, float]:
    px, py = _perpendicular(heading)
    return (x + px * lateral_offset, y + py * lateral_offset)


# ---------------------------------------------------------------------------
# Per-template reference-line functions.
#
# Each returns a function `ref(s) -> (x, y, heading)` for a given road_id,
# plus enough metadata (lane range, length) to drive sampling.
# ---------------------------------------------------------------------------


def _straight_ref(s: float) -> tuple[float, float, float]:
    return (s, 0.0, 0.0)


def _curved_ref(s: float, curvature: float) -> tuple[float, float, float]:
    if curvature == 0.0:
        return _straight_ref(s)
    radius = 1.0 / curvature
    heading = curvature * s
    x = radius * math.sin(heading)
    y = radius * (1.0 - math.cos(heading))
    return (x, y, heading)


def _intersection_ref(road_id: int, s: float, length_m: float) -> tuple[float, float, float]:
    if road_id == 1:  # north arm, extends along +y
        return (0.0, length_m - s, -math.pi / 2)
    if road_id == 2:  # east arm, extends along +x
        return (length_m - s, 0.0, math.pi)
    if road_id == 3:  # south arm, extends along -y
        return (0.0, s - length_m, math.pi / 2)
    if road_id == 4:  # west arm, extends along -x
        return (s - length_m, 0.0, 0.0)
    raise ValueError(f"simple_intersection has no road_id {road_id}")


def _road_ref_fn(road_network: RoadNetworkSpec, road_id: int):
    """Return a `(s) -> (x, y, heading)` function for `road_id`."""
    template = road_network.template
    if template in ("straight_highway", "straight_urban"):
        return _straight_ref
    if template == "curved_road":
        curvature = road_network.curvature if road_network.curvature is not None else 0.01
        return lambda s: _curved_ref(s, curvature)
    if template == "simple_intersection":
        return lambda s: _intersection_ref(road_id, s, road_network.length_m)
    raise ValueError(f"unknown road network template '{template}'")


def _road_length_m(road_network: RoadNetworkSpec) -> float:
    if road_network.template == "curved_road":
        return (
            road_network.arc_length_m
            if road_network.arc_length_m is not None
            else road_network.length_m
        )
    return road_network.length_m


def _roads_for_template(road_network: RoadNetworkSpec) -> list[int]:
    if road_network.template == "simple_intersection":
        return [1, 2, 3, 4]
    return [1]


def _lanes_for_road(road_network: RoadNetworkSpec, road_id: int) -> tuple[list[int], float]:
    """Return (lane_ids, lane_width_m) for a given road_id."""
    lane_width = road_network.lane_width_m
    if road_network.template == "simple_intersection" and road_id in (2, 4):
        cross_lanes = (
            road_network.intersecting_num_lanes
            if road_network.intersecting_num_lanes is not None
            else road_network.num_lanes_forward
        )
        forward = cross_lanes
        backward = cross_lanes
    else:
        forward = road_network.num_lanes_forward
        backward = road_network.num_lanes_backward

    lane_ids = [-(i + 1) for i in range(forward)] + [(i + 1) for i in range(backward)]
    return lane_ids, lane_width


def sample_lane_centerlines(road_network: RoadNetworkSpec) -> list[dict]:
    """Return one entry per lane across all roads in the template:
    `{"road_id": int, "lane_id": int, "centerline": [[x,y,z], ...], "width": float}`.
    """
    template = road_network.template
    length_m = _road_length_m(road_network)

    if template == "curved_road":
        step = _CURVE_SAMPLE_STEP_M
    else:
        step = _STRAIGHT_SAMPLE_STEP_M

    s_values = list(_frange(0.0, length_m, step))
    if not s_values or s_values[-1] != length_m:
        s_values.append(length_m)

    results: list[dict] = []
    for road_id in _roads_for_template(road_network):
        ref_fn = _road_ref_fn(road_network, road_id)
        lane_ids, lane_width = _lanes_for_road(road_network, road_id)
        for lane_id in lane_ids:
            lateral_offset = _lane_lateral_offset(lane_id, lane_width)
            centerline = []
            for s in s_values:
                x, y, heading = ref_fn(s)
                lx, ly = _apply_lateral_offset(x, y, heading, lateral_offset)
                centerline.append([lx, ly, 0.0])
            results.append(
                {
                    "road_id": road_id,
                    "lane_id": lane_id,
                    "centerline": centerline,
                    "width": lane_width,
                }
            )
    return results


def _frange(start: float, stop: float, step: float):
    n = 0
    while True:
        value = start + n * step
        if value >= stop:
            break
        yield value
        n += 1


def resolve_world_position(
    road_network: RoadNetworkSpec, road_id: int, lane_id: int, s_offset_m: float
) -> tuple[float, float, float]:
    """Return `(x, y, heading_rad)` for a road/lane/s position, including
    the lane's lateral offset. `s_offset_m` is not clamped -- out-of-range
    values extrapolate along the same tangent/curve."""
    x, y, heading = reference_point(road_network, road_id, s_offset_m)
    lateral_offset = lane_lateral_offset(road_network, road_id, lane_id)
    lx, ly = _apply_lateral_offset(x, y, heading, lateral_offset)
    return (lx, ly, heading)


def reference_point(
    road_network: RoadNetworkSpec, road_id: int, s_offset_m: float
) -> tuple[float, float, float]:
    """Return `(x, y, heading_rad)` of the road's reference line (lane 0,
    no lateral offset) at `s_offset_m`. Exposed for `timeline_sim`, which
    needs to interpolate lateral offset independently of an integer lane id
    during lane-change maneuvers."""
    ref_fn = _road_ref_fn(road_network, road_id)
    return ref_fn(s_offset_m)


def lane_lateral_offset(road_network: RoadNetworkSpec, road_id: int, lane_id: int) -> float:
    """Signed lateral offset (meters) of `lane_id` on `road_id` from the
    reference line. Exposed for `timeline_sim`."""
    _, lane_width = _lanes_for_road(road_network, road_id)
    return _lane_lateral_offset(lane_id, lane_width)
