"""Thin wrapper around the local Ollama server used for text -> spec
extraction. No API key, no external network calls -- everything runs on
localhost against a model pulled with `ollama pull`.
"""

from __future__ import annotations

import ollama

MODEL_ID = "qwen2.5:7b-instruct"


def chat_json(system_prompt: str, user_prompt: str, json_schema: dict) -> str:
    """Send a structured-output chat request to the local Ollama model and
    return the raw JSON string it produced."""
    response = ollama.chat(
        model=MODEL_ID,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        format=json_schema,
        options={"temperature": 0.2},
    )
    return response.message.content
