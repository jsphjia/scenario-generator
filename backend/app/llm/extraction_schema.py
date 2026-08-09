"""The LLM-facing extraction schema: everything in `ScenarioSpec` except the
fields we assign ourselves (spec id, spec_version, source_prompt). Kept as a
separate model so the LLM is never asked to invent an id or version string --
`extract.py` merges this into a full `ScenarioSpec`.
"""

from __future__ import annotations

from pydantic import BaseModel

from app.scenario_spec.models import EnvironmentSpec, RoadNetworkSpec, StoryboardSpec
from app.scenario_spec.models import EntitySpec


class ExtractedScenario(BaseModel):
    name: str
    description: str
    road_network: RoadNetworkSpec
    environment: EnvironmentSpec
    entities: list[EntitySpec]
    storyboard: StoryboardSpec
