"""POST /scenarios: text prompt -> LLM extraction -> generated .xosc/.xodr.
GET /scenarios/{id}: read back the persisted spec.

No database yet -- persistence is `spec.json` alongside the generated
artifacts in each scenario's storage directory (see app.storage.files).
"""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.generators.xodr_builder import build_road_network
from app.generators.xosc_builder import build_xosc
from app.llm.extract import ExtractionError, extract_scenario_spec
from app.scenario_spec.models import ScenarioSpec
from app.storage.files import road_xodr_path, scenario_dir, spec_json_path

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


class CreateScenarioRequest(BaseModel):
    prompt: str


class ScenarioSummary(BaseModel):
    id: str
    name: str
    description: str | None
    files: dict[str, str]


def _generate_and_save(spec: ScenarioSpec) -> ScenarioSummary:
    scenario_id = spec.metadata.id
    output_dir = scenario_dir(scenario_id)

    odr = build_road_network(spec.road_network)
    xodr_path = road_xodr_path(scenario_id)
    odr.write_xml(xodr_path)

    file_paths = build_xosc(spec, xodr_path="road.xodr", output_dir=output_dir)
    file_paths["road"] = xodr_path

    with open(spec_json_path(scenario_id), "w", encoding="utf-8") as f:
        f.write(spec.model_dump_json(indent=2))

    return ScenarioSummary(
        id=scenario_id,
        name=spec.metadata.name,
        description=spec.metadata.description,
        files=file_paths,
    )


@router.post("", response_model=ScenarioSummary)
def create_scenario(request: CreateScenarioRequest) -> ScenarioSummary:
    try:
        spec = extract_scenario_spec(request.prompt)
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return _generate_and_save(spec)


@router.get("/{scenario_id}", response_model=ScenarioSpec)
def get_scenario(scenario_id: str) -> ScenarioSpec:
    path = spec_json_path(scenario_id)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="scenario not found")
    with open(path, "r", encoding="utf-8") as f:
        return ScenarioSpec.model_validate_json(f.read())
