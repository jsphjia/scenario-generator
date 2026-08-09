"""Loads the hand-authored fixture spec, compiles it end-to-end (xodr +
xosc + catalogs) into a temp dir, and validates every emitted .xosc file
against the OpenSCENARIO schema via scenariogeneration's own
`validate_schema` helper."""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET

import pytest

from app.generators.xodr_builder import build_road_network
from app.generators.xosc_builder import build_xosc
from app.scenario_spec.models import ScenarioSpec

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "fixed_spec.json")


@pytest.fixture(scope="module")
def fixture_spec() -> ScenarioSpec:
    with open(FIXTURE_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return ScenarioSpec.model_validate(data)


@pytest.fixture(scope="module")
def built_files(tmp_path_factory, fixture_spec):
    output_dir = tmp_path_factory.mktemp("xosc_build")

    odr = build_road_network(fixture_spec.road_network)
    xodr_path = output_dir / "road.xodr"
    odr.write_xml(str(xodr_path))

    paths = build_xosc(fixture_spec, xodr_path="road.xodr", output_dir=str(output_dir))
    return paths


def _validate_openscenario_file(path: str) -> None:
    # Imported lazily so the import path/failure is attributed to this
    # helper rather than collection time.
    from scenariogeneration.xosc.xosc_reader import validate_schema

    with open(path, "r", encoding="utf-8") as f:
        tree = ET.parse(f)

    is_valid = validate_schema(tree)
    assert is_valid, f"{path} failed OpenSCENARIO schema validation"


def test_build_xosc_end_to_end_produces_files(built_files):
    assert os.path.isfile(built_files["scenario"])
    assert os.path.isfile(built_files["vehicle_catalog"])
    assert os.path.isfile(built_files["pedestrian_catalog"])


def test_scenario_xosc_is_schema_valid(built_files):
    _validate_openscenario_file(built_files["scenario"])


def test_vehicle_catalog_is_schema_valid(built_files):
    _validate_openscenario_file(built_files["vehicle_catalog"])


def test_pedestrian_catalog_is_schema_valid(built_files):
    _validate_openscenario_file(built_files["pedestrian_catalog"])
