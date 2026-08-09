"""Turns a free-text scenario description into a validated `ScenarioSpec`.

The local model fills an `ExtractedScenario` (structured-output constrained
to that JSON schema); this module then validates it semantically (entity
ids consistent, exactly one ego, references resolve), retrying with the
validation error fed back to the model if it doesn't hold up, and finally
merges in the fields we assign ourselves (id, spec_version, source_prompt)
to produce the full `ScenarioSpec`.
"""

from __future__ import annotations

import json
import uuid

from pydantic import ValidationError

from app.llm.client import chat_json
from app.llm.extraction_schema import ExtractedScenario
from app.llm.prompts import SYSTEM_PROMPT
from app.scenario_spec.models import ScenarioMetadata, ScenarioSpec

MAX_ATTEMPTS = 3

_JSON_SCHEMA = ExtractedScenario.model_json_schema()


class ExtractionError(Exception):
    """Raised when the model fails to produce a semantically valid
    ExtractedScenario within MAX_ATTEMPTS tries."""


def _semantic_errors(extracted: ExtractedScenario) -> list[str]:
    errors: list[str] = []

    entity_ids = [e.id for e in extracted.entities]
    if len(entity_ids) != len(set(entity_ids)):
        errors.append("entity ids must be unique")

    ego_count = sum(1 for e in extracted.entities if e.role == "ego")
    if ego_count != 1:
        errors.append(f"exactly one entity must have role 'ego', found {ego_count}")

    entity_id_set = set(entity_ids)
    valid_road_ids = {1, 2, 3, 4} if extracted.road_network.template == "simple_intersection" else {1}

    for entity in extracted.entities:
        if entity.init_position.road_id not in valid_road_ids:
            errors.append(
                f"entity '{entity.id}' has road_id {entity.init_position.road_id}, "
                f"which is not valid for template '{extracted.road_network.template}' "
                f"(valid road_ids: {sorted(valid_road_ids)})"
            )

    for maneuver in extracted.storyboard.maneuvers:
        if maneuver.actor_id not in entity_id_set:
            errors.append(
                f"maneuver actor_id '{maneuver.actor_id}' does not match any entity id"
            )
        if maneuver.trigger.type == "relative_distance":
            ref_id = maneuver.trigger.reference_actor_id
            if ref_id not in entity_id_set:
                errors.append(
                    f"trigger reference_actor_id '{ref_id}' does not match any entity id"
                )
        if maneuver.trigger.type == "reaches_position":
            if maneuver.trigger.road_id not in valid_road_ids:
                errors.append(
                    f"trigger road_id {maneuver.trigger.road_id} is not valid for "
                    f"template '{extracted.road_network.template}' "
                    f"(valid road_ids: {sorted(valid_road_ids)})"
                )

    return errors


def extract_scenario_spec(prompt: str) -> ScenarioSpec:
    """Run the local model on `prompt`, validate, retry on failure, and
    return a complete ScenarioSpec. Raises ExtractionError if the model
    can't produce a valid result within MAX_ATTEMPTS tries."""
    user_prompt = prompt
    last_error = ""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = chat_json(SYSTEM_PROMPT, user_prompt, _JSON_SCHEMA)

        try:
            data = json.loads(raw)
            extracted = ExtractedScenario.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)
            user_prompt = (
                f"{prompt}\n\n"
                f"Your previous JSON output was invalid: {last_error}\n"
                "Return a corrected JSON object that fixes this."
            )
            continue

        errors = _semantic_errors(extracted)
        if not errors:
            return ScenarioSpec(
                spec_version="1.0",
                metadata=ScenarioMetadata(
                    id=str(uuid.uuid4()),
                    name=extracted.name,
                    description=extracted.description,
                    source_prompt=prompt,
                ),
                road_network=extracted.road_network,
                environment=extracted.environment,
                entities=extracted.entities,
                storyboard=extracted.storyboard,
            )

        last_error = "; ".join(errors)
        user_prompt = (
            f"{prompt}\n\n"
            f"Your previous JSON output had these problems: {last_error}\n"
            "Return a corrected JSON object that fixes every problem listed."
        )

    raise ExtractionError(
        f"failed to extract a valid scenario after {MAX_ATTEMPTS} attempts: {last_error}"
    )
