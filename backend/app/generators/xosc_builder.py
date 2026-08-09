"""Builds a full ASAM OpenSCENARIO (.xosc) scenario, plus standalone
vehicle/pedestrian catalog files, from a `ScenarioSpec`.

Design choices (v1 / Phase 1, de-risking pass before the LLM exists):

- Catalog files: we always write both `vehicle_catalog.xosc` and
  `pedestrian_catalog.xosc` into the output directory, populated with ALL
  of the built-in default catalog entries (car/truck/motorcycle/cyclist
  and pedestrian), regardless of whether every type is actually used by
  this particular scenario. A catalog is a reusable library, not a
  per-scenario artifact, so this keeps the generation logic simple and the
  catalogs immediately useful for hand-editing/other scenarios that reuse
  the same storage directory.
- Entities reference a catalog entry via `CatalogReference` when they use
  an unmodified default (no `catalog_overrides` and no custom `color`).
  If either is set, we build an inline `Vehicle`/`Pedestrian` element
  instead (overrides need per-entity dimensions/performance; a custom
  color needs a per-entity `Properties` entry, which a shared catalog
  entry can't carry in this v1 model).
- Storyboard is intentionally flat: one `Act`, one `ManeuverGroup` per
  actor that has maneuvers, and each maneuver becomes a single ordered
  `Event` inside that actor's `Maneuver` (no parallel/state-machine
  complexity).

Gotcha worth flagging: `scenariogeneration`'s own `CatalogReader` /
`CatalogLoader` convenience classes resolve a catalog file by
`<catalogName>.xosc` (e.g. `VehicleCatalog.xosc`). Our files are named
`vehicle_catalog.xosc` / `pedestrian_catalog.xosc` per this project's
spec, so they will NOT be auto-discoverable by that convenience loader --
only by tools (e.g. esmini) that scan a directory's `.xosc` files by their
`<Catalog name="...">` attribute rather than by filename convention.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

from scenariogeneration import xosc

from app.scenario_spec import vehicle_catalog as vc
from app.scenario_spec.models import EntitySpec, ManeuverSpec, ScenarioSpec, TriggerSpec

KPH_TO_MPS = 1.0 / 3.6

AUTHOR = "scenario-generator"

VEHICLE_CATALOG_FILENAME = "vehicle_catalog.xosc"
PEDESTRIAN_CATALOG_FILENAME = "pedestrian_catalog.xosc"
SCENARIO_FILENAME = "scenario.xosc"


# ---------------------------------------------------------------------------
# Catalog entity construction (vehicle_catalog defaults -> xosc objects)
# ---------------------------------------------------------------------------


def _build_bounding_box(bb: vc.BoundingBoxDef) -> xosc.BoundingBox:
    return xosc.BoundingBox(
        bb.width, bb.length, bb.height, bb.x_center, bb.y_center, bb.z_center
    )


def _build_axle(axle: vc.AxleDef) -> xosc.Axle:
    return xosc.Axle(
        axle.max_steering, axle.wheel_diameter, axle.track_width, axle.position_x, axle.position_z
    )


def _build_vehicle(catalog_type: str, overrides: Optional[dict] = None) -> xosc.Vehicle:
    d = vc.get_vehicle_def(catalog_type, overrides)
    return xosc.Vehicle(
        name=d.name,
        vehicle_type=getattr(xosc.VehicleCategory, d.vehicle_category),
        boundingbox=_build_bounding_box(d.bounding_box),
        frontaxle=_build_axle(d.front_axle),
        rearaxle=_build_axle(d.rear_axle),
        max_speed=d.performance.max_speed_mps,
        max_acceleration=d.performance.max_acceleration,
        max_deceleration=d.performance.max_deceleration,
        mass=d.mass,
    )


def _build_pedestrian(overrides: Optional[dict] = None) -> xosc.Pedestrian:
    d = vc.get_pedestrian_def(overrides)
    return xosc.Pedestrian(
        name=d.name,
        mass=d.mass,
        category=getattr(xosc.PedestrianCategory, d.category),
        boundingbox=_build_bounding_box(d.bounding_box),
    )


def _write_catalogs(output_dir: str) -> dict[str, str]:
    """Write the two catalog files with every built-in default entry."""
    vehicle_catalog_path = os.path.join(output_dir, VEHICLE_CATALOG_FILENAME)
    pedestrian_catalog_path = os.path.join(output_dir, PEDESTRIAN_CATALOG_FILENAME)

    vehicle_types = ["car", "truck", "motorcycle", "cyclist"]
    first_vehicle, *rest_vehicles = [_build_vehicle(t) for t in vehicle_types]
    first_vehicle.dump_to_catalog(
        vehicle_catalog_path,
        "VehicleCatalog",
        "Default vehicle catalog for scenario-generator",
        AUTHOR,
    )
    for vehicle in rest_vehicles:
        vehicle.append_to_catalog(vehicle_catalog_path)

    pedestrian = _build_pedestrian()
    pedestrian.dump_to_catalog(
        pedestrian_catalog_path,
        "PedestrianCatalog",
        "Default pedestrian catalog for scenario-generator",
        AUTHOR,
    )

    return {
        "vehicle_catalog": vehicle_catalog_path,
        "pedestrian_catalog": pedestrian_catalog_path,
    }


# ---------------------------------------------------------------------------
# Entities
# ---------------------------------------------------------------------------


def _default_catalog_entry_name(catalog_type: str) -> str:
    if vc.is_pedestrian_catalog_type(catalog_type):
        return vc.get_pedestrian_def().name
    return vc.get_vehicle_def(catalog_type).name


def _build_entity_object(entity: EntitySpec):
    """Return either a CatalogReference (unmodified default) or an inline
    Vehicle/Pedestrian (overrides and/or a custom color present)."""
    is_pedestrian = vc.is_pedestrian_catalog_type(entity.catalog_type)
    needs_inline = bool(entity.catalog_overrides) or bool(entity.color)

    if not needs_inline:
        catalog_name = "PedestrianCatalog" if is_pedestrian else "VehicleCatalog"
        return xosc.CatalogReference(
            catalogname=catalog_name,
            entryname=_default_catalog_entry_name(entity.catalog_type),
        )

    if is_pedestrian:
        obj = _build_pedestrian(entity.catalog_overrides)
    else:
        obj = _build_vehicle(entity.catalog_type, entity.catalog_overrides)
        obj.name = f"{obj.name}_{entity.id}"
    if entity.color:
        obj.properties.add_property("color", entity.color)
    return obj


def _build_entities(spec: ScenarioSpec) -> xosc.Entities:
    entities = xosc.Entities()
    for entity in spec.entities:
        entities.add_scenario_object(entity.id, _build_entity_object(entity))
    return entities


# ---------------------------------------------------------------------------
# Init (starting position + speed, and environment)
# ---------------------------------------------------------------------------


def _build_init(spec: ScenarioSpec) -> xosc.Init:
    init = xosc.Init()
    for entity in spec.entities:
        position = xosc.LanePosition(
            s=entity.init_position.s_offset_m,
            offset=0,
            lane_id=entity.init_position.lane_id,
            road_id=entity.init_position.road_id,
        )
        init.add_init_action(entity.id, xosc.TeleportAction(position))
        speed_dynamics = xosc.TransitionDynamics(
            xosc.DynamicsShapes.step, xosc.DynamicsDimension.time, 0
        )
        init.add_init_action(
            entity.id,
            xosc.AbsoluteSpeedAction(entity.init_speed_kph * KPH_TO_MPS, speed_dynamics),
        )

    init.add_global_action(xosc.EnvironmentAction(_build_environment(spec)))
    return init


def _build_environment(spec: ScenarioSpec) -> xosc.Environment:
    env_spec = spec.environment

    weather_kwargs: dict = {}
    if env_spec.weather == "clear":
        weather_kwargs["cloudstate"] = xosc.FractionalCloudCover.zeroOktas
        weather_kwargs["precipitation"] = xosc.Precipitation(xosc.PrecipitationType.dry, 0.0)
    elif env_spec.weather == "rain":
        weather_kwargs["cloudstate"] = xosc.FractionalCloudCover.eightOktas
        weather_kwargs["precipitation"] = xosc.Precipitation(xosc.PrecipitationType.rain, 0.6)
    elif env_spec.weather == "fog":
        weather_kwargs["cloudstate"] = xosc.FractionalCloudCover.sixOktas
        weather_kwargs["precipitation"] = xosc.Precipitation(xosc.PrecipitationType.dry, 0.0)
        weather_kwargs["fog"] = xosc.Fog(100.0)
    elif env_spec.weather == "snow":
        weather_kwargs["cloudstate"] = xosc.FractionalCloudCover.eightOktas
        weather_kwargs["precipitation"] = xosc.Precipitation(xosc.PrecipitationType.snow, 0.6)
    weather = xosc.Weather(**weather_kwargs)

    dt = datetime.fromisoformat(env_spec.time_of_day)
    time_of_day = xosc.TimeOfDay(False, dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)

    return xosc.Environment("environment", timeofday=time_of_day, weather=weather)


# ---------------------------------------------------------------------------
# Storyboard: triggers and actions
# ---------------------------------------------------------------------------


def _build_trigger(actor_id: str, trigger: TriggerSpec, name: str) -> xosc._TriggerType:
    if trigger.type == "time":
        if trigger.value_s is None:
            raise ValueError("time trigger requires 'value_s'")
        return xosc.ValueTrigger(
            name=name,
            delay=0,
            conditionedge=xosc.ConditionEdge.rising,
            valuecondition=xosc.SimulationTimeCondition(trigger.value_s, xosc.Rule.greaterThan),
        )

    if trigger.type == "reaches_position":
        if trigger.road_id is None or trigger.lane_id is None or trigger.s_offset_m is None:
            raise ValueError(
                "reaches_position trigger requires road_id, lane_id, s_offset_m"
            )
        tolerance = trigger.tolerance_m if trigger.tolerance_m is not None else 2.0
        position = xosc.LanePosition(
            s=trigger.s_offset_m, offset=0, lane_id=trigger.lane_id, road_id=trigger.road_id
        )
        # ReachPositionCondition is deprecated as of OSC 1.2; DistanceCondition
        # is the supported replacement for "entity gets within X of a position".
        condition = xosc.DistanceCondition(
            value=tolerance, rule=xosc.Rule.lessThan, position=position, freespace=False
        )
        return xosc.EntityTrigger(
            name=name,
            delay=0,
            conditionedge=xosc.ConditionEdge.rising,
            entitycondition=condition,
            triggerentity=actor_id,
        )

    if trigger.type == "relative_distance":
        if trigger.reference_actor_id is None or trigger.distance_m is None:
            raise ValueError(
                "relative_distance trigger requires reference_actor_id, distance_m"
            )
        freespace = trigger.freespace if trigger.freespace is not None else True
        condition = xosc.RelativeDistanceCondition(
            value=trigger.distance_m,
            rule=xosc.Rule.lessOrEqual,
            dist_type=xosc.RelativeDistanceType.longitudinal,
            entity=trigger.reference_actor_id,
            freespace=freespace,
        )
        return xosc.EntityTrigger(
            name=name,
            delay=0,
            conditionedge=xosc.ConditionEdge.rising,
            entitycondition=condition,
            triggerentity=actor_id,
        )

    raise ValueError(f"unknown trigger type '{trigger.type}'")


def _build_action(maneuver: ManeuverSpec) -> xosc._Action:
    params = maneuver.action_params
    duration_s = params.get("duration_s", 3.0)

    if maneuver.action == "lane_change":
        if "target_lane_id" not in params:
            raise ValueError("lane_change action_params requires 'target_lane_id'")
        dynamics = xosc.TransitionDynamics(
            xosc.DynamicsShapes.sinusoidal, xosc.DynamicsDimension.time, duration_s
        )
        return xosc.AbsoluteLaneChangeAction(int(params["target_lane_id"]), dynamics)

    if maneuver.action == "speed_change":
        if "target_speed_kph" not in params:
            raise ValueError("speed_change action_params requires 'target_speed_kph'")
        dynamics = xosc.TransitionDynamics(
            xosc.DynamicsShapes.linear, xosc.DynamicsDimension.time, duration_s
        )
        return xosc.AbsoluteSpeedAction(float(params["target_speed_kph"]) * KPH_TO_MPS, dynamics)

    if maneuver.action == "stop":
        dynamics = xosc.TransitionDynamics(
            xosc.DynamicsShapes.linear, xosc.DynamicsDimension.time, duration_s
        )
        return xosc.AbsoluteSpeedAction(0.0, dynamics)

    raise ValueError(f"unknown maneuver action '{maneuver.action}'")


def _build_storyboard(spec: ScenarioSpec, init: xosc.Init) -> xosc.StoryBoard:
    storyboard = xosc.StoryBoard(init=init)

    maneuvers_by_actor: dict[str, list[ManeuverSpec]] = {}
    for maneuver in spec.storyboard.maneuvers:
        maneuvers_by_actor.setdefault(maneuver.actor_id, []).append(maneuver)

    if not maneuvers_by_actor:
        return storyboard

    act = xosc.Act("act_main")
    for actor_id, actor_maneuvers in maneuvers_by_actor.items():
        group = xosc.ManeuverGroup(name=f"mg_{actor_id}")
        group.add_actor(actor_id)
        man = xosc.Maneuver(name=f"maneuver_{actor_id}")
        for idx, maneuver in enumerate(actor_maneuvers):
            event = xosc.Event(
                name=f"event_{actor_id}_{idx}", priority=xosc.Priority.override
            )
            event.add_trigger(
                _build_trigger(actor_id, maneuver.trigger, name=f"trig_{actor_id}_{idx}")
            )
            event.add_action(f"{maneuver.action}_{idx}", _build_action(maneuver))
            man.add_event(event)
        group.add_maneuver(man)
        act.add_maneuver_group(group)

    story = xosc.Story("story_main")
    story.add_act(act)
    storyboard.add_story(story)
    return storyboard


# ---------------------------------------------------------------------------
# Top-level entry point
# ---------------------------------------------------------------------------


def build_xosc(spec: ScenarioSpec, xodr_path: str, output_dir: str) -> dict[str, str]:
    """Build `scenario.xosc` plus the vehicle/pedestrian catalogs for
    `spec`, writing all files into `output_dir`.

    `xodr_path` is embedded as-is as the RoadNetwork's LogicFile filepath
    (pass a path relative to `output_dir` so the resulting .xosc stays
    portable, e.g. "road.xodr").

    Returns a dict of the file paths written: "scenario",
    "vehicle_catalog", "pedestrian_catalog".
    """
    os.makedirs(output_dir, exist_ok=True)

    catalog_paths = _write_catalogs(output_dir)

    entities = _build_entities(spec)
    init = _build_init(spec)
    storyboard = _build_storyboard(spec, init)

    catalog_locations = xosc.Catalog()
    catalog_locations.add_catalog("VehicleCatalog", ".")
    catalog_locations.add_catalog("PedestrianCatalog", ".")

    road_network = xosc.RoadNetwork(roadfile=xodr_path)

    scenario = xosc.Scenario(
        name=spec.metadata.name,
        author=AUTHOR,
        parameters=xosc.ParameterDeclarations(),
        entities=entities,
        storyboard=storyboard,
        roadnetwork=road_network,
        catalog=catalog_locations,
    )

    scenario_path = os.path.join(output_dir, SCENARIO_FILENAME)
    scenario.write_xml(scenario_path)

    return {
        "scenario": scenario_path,
        **catalog_paths,
    }
