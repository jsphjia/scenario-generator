"""Builds each of the 4 road network templates and validates the resulting
OpenDRIVE XML against the bundled OpenDRIVE 1.7 XSD schema."""

from __future__ import annotations

import os

import pytest
import xmlschema

from app.generators.xodr_builder import build_road_network
from app.scenario_spec.models import RoadNetworkSpec

# The bundled OpenDRIVE schema lives in site-packages/schemas/, a sibling
# of the xmlschema and scenariogeneration packages themselves.
SCHEMA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(xmlschema.__file__)), "schemas", "opendrive_17_core.xsd"
)


@pytest.fixture(scope="module")
def opendrive_schema() -> xmlschema.XMLSchema:
    # <xs:include>s the sibling opendrive_17_*.xsd files by relative path,
    # which xmlschema resolves automatically since they live next to this
    # file.
    return xmlschema.XMLSchema(SCHEMA_PATH)


SPECS = {
    "straight_highway": RoadNetworkSpec(
        template="straight_highway",
        num_lanes_forward=3,
        num_lanes_backward=0,
        lane_width_m=3.5,
        length_m=500.0,
        speed_limit_kph=110.0,
    ),
    "straight_urban": RoadNetworkSpec(
        template="straight_urban",
        num_lanes_forward=2,
        num_lanes_backward=2,
        lane_width_m=3.0,
        length_m=200.0,
        speed_limit_kph=50.0,
    ),
    "curved_road": RoadNetworkSpec(
        template="curved_road",
        num_lanes_forward=1,
        num_lanes_backward=1,
        lane_width_m=3.5,
        length_m=200.0,
        speed_limit_kph=80.0,
        curvature=0.01,
        arc_length_m=150.0,
    ),
    "simple_intersection": RoadNetworkSpec(
        template="simple_intersection",
        num_lanes_forward=2,
        num_lanes_backward=2,
        lane_width_m=3.5,
        length_m=100.0,
        speed_limit_kph=50.0,
        intersecting_num_lanes=1,
    ),
}


@pytest.mark.parametrize("template_name", sorted(SPECS.keys()))
def test_template_produces_valid_opendrive(template_name, tmp_path, opendrive_schema):
    spec = SPECS[template_name]

    odr = build_road_network(spec)

    out_path = tmp_path / f"{template_name}.xodr"
    odr.write_xml(str(out_path))

    is_valid = opendrive_schema.is_valid(str(out_path))
    if not is_valid:
        errors = list(opendrive_schema.iter_errors(str(out_path)))
        message = "\n".join(f"{e.reason} at {e.path}" for e in errors)
        pytest.fail(f"{template_name}.xodr failed schema validation:\n{message}")

    assert is_valid
