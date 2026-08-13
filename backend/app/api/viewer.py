"""GET /scenarios/{id}/viewer-scene: the 3D viewer JSON payload for a
previously generated scenario (road lanes, entities, simulated frames)."""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException

from app.generators.viewer_json import build_viewer_scene
from app.scenario_spec.models import ScenarioSpec
from app.storage.files import spec_json_path

router = APIRouter(prefix="/scenarios", tags=["viewer"])


@router.get("/{scenario_id}/viewer-scene")
def get_viewer_scene(scenario_id: str) -> dict:
    path = spec_json_path(scenario_id)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="scenario not found")
    with open(path, "r", encoding="utf-8") as f:
        spec = ScenarioSpec.model_validate_json(f.read())
    return build_viewer_scene(spec)
