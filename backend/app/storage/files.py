"""Filesystem layout helpers for generated scenario artifacts.

Each scenario gets its own directory under `backend/storage_data/{scenario_id}/`
(already gitignored) containing `scenario.xosc`, `road.xodr`, and the two
catalog files. No database yet -- that's a later phase; this module is
just path helpers plus directory creation.
"""

from __future__ import annotations

import os

STORAGE_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "storage_data")

SCENARIO_FILENAME = "scenario.xosc"
ROAD_FILENAME = "road.xodr"
VEHICLE_CATALOG_FILENAME = "vehicle_catalog.xosc"
PEDESTRIAN_CATALOG_FILENAME = "pedestrian_catalog.xosc"
SPEC_FILENAME = "spec.json"


def scenario_dir(scenario_id: str, create: bool = True) -> str:
    """Return the storage directory for a scenario id, creating it if
    requested (default)."""
    path = os.path.join(STORAGE_ROOT, scenario_id)
    if create:
        os.makedirs(path, exist_ok=True)
    return path


def scenario_xosc_path(scenario_id: str) -> str:
    return os.path.join(scenario_dir(scenario_id, create=False), SCENARIO_FILENAME)


def road_xodr_path(scenario_id: str) -> str:
    return os.path.join(scenario_dir(scenario_id, create=False), ROAD_FILENAME)


def vehicle_catalog_path(scenario_id: str) -> str:
    return os.path.join(scenario_dir(scenario_id, create=False), VEHICLE_CATALOG_FILENAME)


def pedestrian_catalog_path(scenario_id: str) -> str:
    return os.path.join(scenario_dir(scenario_id, create=False), PEDESTRIAN_CATALOG_FILENAME)


def spec_json_path(scenario_id: str) -> str:
    return os.path.join(scenario_dir(scenario_id, create=False), SPEC_FILENAME)
