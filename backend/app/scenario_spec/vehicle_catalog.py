"""Built-in default vehicle/pedestrian definitions for the five supported
``EntitySpec.catalog_type`` values.

These are plain-data defaults (dataclasses of floats), deliberately kept
independent of the `scenariogeneration` library so that they are trivial to
unit test and to override. `app.generators.xosc_builder` is responsible for
turning a `VehicleDef`/`PedestrianDef` (plus any `EntitySpec.catalog_overrides`)
into the actual `scenariogeneration.xosc.Vehicle` / `Pedestrian` objects.

Dimensions and performance figures are reasonable, realistic-ish defaults
(not sourced from a specific real vehicle) -- good enough for a de-risking
Phase 1 pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional


@dataclass(frozen=True)
class BoundingBoxDef:
    width: float
    length: float
    height: float
    x_center: float
    y_center: float
    z_center: float


@dataclass(frozen=True)
class AxleDef:
    max_steering: float
    wheel_diameter: float
    track_width: float
    position_x: float
    position_z: float


@dataclass(frozen=True)
class PerformanceDef:
    max_speed_mps: float
    max_acceleration: float
    max_deceleration: float


@dataclass(frozen=True)
class VehicleDef:
    name: str
    vehicle_category: str  # scenariogeneration.xosc.VehicleCategory name
    bounding_box: BoundingBoxDef
    front_axle: AxleDef
    rear_axle: AxleDef
    performance: PerformanceDef
    mass: float


@dataclass(frozen=True)
class PedestrianDef:
    name: str
    category: str  # scenariogeneration.xosc.PedestrianCategory name
    bounding_box: BoundingBoxDef
    mass: float


# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

CAR = VehicleDef(
    name="default_car",
    vehicle_category="car",
    bounding_box=BoundingBoxDef(
        width=1.8, length=4.5, height=1.5, x_center=1.3, y_center=0.0, z_center=0.75
    ),
    front_axle=AxleDef(
        max_steering=0.6, wheel_diameter=0.62, track_width=1.6, position_x=2.7, position_z=0.31
    ),
    rear_axle=AxleDef(
        max_steering=0.0, wheel_diameter=0.62, track_width=1.6, position_x=0.0, position_z=0.31
    ),
    performance=PerformanceDef(max_speed_mps=55.0, max_acceleration=3.5, max_deceleration=9.0),
    mass=1500.0,
)

TRUCK = VehicleDef(
    name="default_truck",
    vehicle_category="truck",
    bounding_box=BoundingBoxDef(
        width=2.5, length=12.0, height=3.5, x_center=4.5, y_center=0.0, z_center=1.75
    ),
    front_axle=AxleDef(
        max_steering=0.5, wheel_diameter=1.0, track_width=2.1, position_x=6.5, position_z=0.5
    ),
    rear_axle=AxleDef(
        max_steering=0.0, wheel_diameter=1.0, track_width=2.1, position_x=0.0, position_z=0.5
    ),
    performance=PerformanceDef(max_speed_mps=25.0, max_acceleration=1.5, max_deceleration=6.0),
    mass=12000.0,
)

MOTORCYCLE = VehicleDef(
    name="default_motorcycle",
    vehicle_category="motorbike",
    bounding_box=BoundingBoxDef(
        width=0.8, length=2.2, height=1.4, x_center=0.7, y_center=0.0, z_center=0.7
    ),
    front_axle=AxleDef(
        max_steering=0.8, wheel_diameter=0.6, track_width=0.1, position_x=1.35, position_z=0.3
    ),
    rear_axle=AxleDef(
        max_steering=0.0, wheel_diameter=0.6, track_width=0.1, position_x=0.0, position_z=0.3
    ),
    performance=PerformanceDef(max_speed_mps=60.0, max_acceleration=4.5, max_deceleration=9.0),
    mass=220.0,
)

CYCLIST = VehicleDef(
    name="default_cyclist",
    # scenariogeneration.xosc.enumerations.VehicleCategory has a "bicycle"
    # member -- a cyclist is modeled as a Vehicle, not a Pedestrian.
    vehicle_category="bicycle",
    bounding_box=BoundingBoxDef(
        width=0.6, length=1.8, height=1.7, x_center=0.5, y_center=0.0, z_center=0.85
    ),
    front_axle=AxleDef(
        max_steering=0.8, wheel_diameter=0.7, track_width=0.05, position_x=1.0, position_z=0.35
    ),
    rear_axle=AxleDef(
        max_steering=0.0, wheel_diameter=0.7, track_width=0.05, position_x=0.0, position_z=0.35
    ),
    performance=PerformanceDef(max_speed_mps=8.0, max_acceleration=1.0, max_deceleration=3.0),
    mass=90.0,
)

PEDESTRIAN = PedestrianDef(
    name="default_pedestrian",
    category="pedestrian",
    bounding_box=BoundingBoxDef(
        width=0.6, length=0.6, height=1.8, x_center=0.0, y_center=0.0, z_center=0.9
    ),
    mass=80.0,
)


_VEHICLE_DEFS: dict[str, VehicleDef] = {
    "car": CAR,
    "truck": TRUCK,
    "motorcycle": MOTORCYCLE,
    "cyclist": CYCLIST,
}

_PEDESTRIAN_DEFS: dict[str, PedestrianDef] = {
    "pedestrian": PEDESTRIAN,
}


def is_pedestrian_catalog_type(catalog_type: str) -> bool:
    return catalog_type in _PEDESTRIAN_DEFS


def get_vehicle_def(catalog_type: str, overrides: Optional[dict] = None) -> VehicleDef:
    """Return the (optionally overridden) `VehicleDef` for a catalog type.

    `overrides` may contain any of: "name", "mass", "bounding_box",
    "front_axle", "rear_axle", "performance", each a dict of field-name ->
    value overrides for the corresponding dataclass.
    """
    if catalog_type not in _VEHICLE_DEFS:
        raise ValueError(f"'{catalog_type}' is not a vehicle catalog type")
    base = _VEHICLE_DEFS[catalog_type]
    return _apply_overrides(base, overrides)


def get_pedestrian_def(overrides: Optional[dict] = None) -> PedestrianDef:
    base = _PEDESTRIAN_DEFS["pedestrian"]
    return _apply_overrides(base, overrides)


def _apply_overrides(base, overrides: Optional[dict]):
    if not overrides:
        return base
    changes: dict = {}
    for key, value in overrides.items():
        if not hasattr(base, key):
            raise ValueError(f"unknown override field '{key}' for {type(base).__name__}")
        current = getattr(base, key)
        if isinstance(value, dict) and hasattr(current, "__dataclass_fields__"):
            changes[key] = replace(current, **value)
        else:
            changes[key] = value
    return replace(base, **changes)
