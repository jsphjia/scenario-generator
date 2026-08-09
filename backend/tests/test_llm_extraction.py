"""Golden-prompt tests for the local-model text -> ScenarioSpec extraction.

These call the real local Ollama model (no cost, no external network --
everything runs on localhost), so they're skipped automatically if Ollama
or the model isn't available rather than failing the whole suite.
"""

from __future__ import annotations

import httpx
import pytest

from app.generators.xodr_builder import build_road_network
from app.generators.xosc_builder import build_xosc
from app.llm.client import MODEL_ID
from app.llm.extract import extract_scenario_spec


def _ollama_available() -> bool:
    try:
        resp = httpx.get("http://localhost:11434/api/tags", timeout=2.0)
        models = [m["name"] for m in resp.json().get("models", [])]
        return MODEL_ID in models
    except httpx.HTTPError:
        return False


pytestmark = pytest.mark.skipif(
    not _ollama_available(),
    reason=f"Ollama with model '{MODEL_ID}' not reachable at localhost:11434",
)

GOLDEN_PROMPTS = [
    "A truck cuts off a car on a 3 lane highway.",
    "A pedestrian crosses the road at a 4-way intersection while a car approaches from the west at 40 mph and has to stop.",
    "A motorcycle overtakes ego on a curved road in the rain.",
    "Two cars driving on a quiet residential street.",
]


@pytest.mark.parametrize("prompt", GOLDEN_PROMPTS)
def test_extraction_produces_structurally_sound_spec(prompt):
    spec = extract_scenario_spec(prompt)

    ego_entities = [e for e in spec.entities if e.role == "ego"]
    assert len(ego_entities) == 1

    entity_ids = {e.id for e in spec.entities}
    assert len(entity_ids) == len(spec.entities)

    valid_road_ids = (
        {1, 2, 3, 4} if spec.road_network.template == "simple_intersection" else {1}
    )
    for entity in spec.entities:
        assert entity.init_position.road_id in valid_road_ids

    for maneuver in spec.storyboard.maneuvers:
        assert maneuver.actor_id in entity_ids
        if maneuver.trigger.type == "relative_distance":
            assert maneuver.trigger.reference_actor_id in entity_ids


def test_extracted_spec_compiles_to_xosc_and_xodr(tmp_path):
    spec = extract_scenario_spec("A truck cuts off a car on a 3 lane highway.")

    odr = build_road_network(spec.road_network)
    xodr_path = tmp_path / "road.xodr"
    odr.write_xml(str(xodr_path))

    paths = build_xosc(spec, xodr_path="road.xodr", output_dir=str(tmp_path))

    assert (tmp_path / "scenario.xosc").is_file()
    assert (tmp_path / "vehicle_catalog.xosc").is_file()
    assert (tmp_path / "pedestrian_catalog.xosc").is_file()
    assert paths["scenario"] == str(tmp_path / "scenario.xosc")
