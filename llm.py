"""Shared LLM helper. Sends prompts, returns parsed JSON.

Modes (set via env var LLM_MODE):
  mock (default) — returns canned answers; runs with no API key, deterministic.
  real           — calls the Anthropic API (needs ANTHROPIC_API_KEY).
"""

import os
import json
import re

MODE = os.environ.get("LLM_MODE", "mock")


def ask_json(system_prompt, user_prompt, mock_answer=None):
    """Return parsed JSON from the model. In mock mode, returns mock_answer."""
    if MODE == "mock":
        return mock_answer if mock_answer is not None else []

    import anthropic
    client = anthropic.Anthropic()
    resp = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=1500,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    text = "".join(block.text for block in resp.content if block.type == "text")
    return _parse_json(text)


def _parse_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    match = re.search(r"(\[.*\]|\{.*\})", text, re.DOTALL)
    if match:
        text = match.group(1)
    return json.loads(text)
