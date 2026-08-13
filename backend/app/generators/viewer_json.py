"""Ties `road_geometry` and `timeline_sim` together into the JSON payload
the frontend 3D viewer consumes: `GET /scenarios/{id}/viewer-scene`."""

from __future__ import annotations

from app.generators import road_geometry, timeline_sim
from app.scenario_spec.models import EntitySpec, ScenarioSpec

# width x length x height (meters), one reasonable default box per catalog_type.
_DEFAULT_BBOX = {
    "car": {"width": 1.8, "length": 4.5, "height": 1.5},
    "truck": {"width": 2.5, "length": 8.0, "height": 3.0},
    "motorcycle": {"width": 0.8, "length": 2.2, "height": 1.3},
    "pedestrian": {"width": 0.5, "length": 0.5, "height": 1.8},
    "cyclist": {"width": 0.6, "length": 1.8, "height": 1.7},
}


def _entity_bbox(entity: EntitySpec) -> dict:
    bbox = dict(_DEFAULT_BBOX[entity.catalog_type])
    overrides = entity.catalog_overrides or {}
    override_bbox = overrides.get("bounding_box")
    if isinstance(override_bbox, dict):
        for key in ("width", "length", "height"):
            if key in override_bbox:
                bbox[key] = override_bbox[key]
    return bbox


def build_viewer_scene(spec: ScenarioSpec) -> dict:
    lanes = road_geometry.sample_lane_centerlines(spec.road_network)
    frames = timeline_sim.simulate_timeline(spec)

    entities = [
        {
            "id": entity.id,
            "catalog_type": entity.catalog_type,
            "bbox": _entity_bbox(entity),
            "color": entity.color,
        }
        for entity in spec.entities
    ]

    return {
        "road": {"lanes": lanes},
        "entities": entities,
        "frames": frames,
    }
