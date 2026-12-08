"""litellm_config.yaml: a model with a fallback chain fails fast to it.

Regression: with litellm's router defaults, an overloaded gemini-flash (503 "high demand" after 9-40 s)
was retried twice per call and never cooled down (a single-deployment model group is exempt), so every
agent call paid that wait before reaching groq-llama and a chat turn took 17-40 s.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

CONFIG = Path(__file__).resolve().parents[1] / "litellm_config.yaml"


def _config() -> dict[str, Any]:
    return yaml.safe_load(CONFIG.read_text())


def _fallback_chains() -> dict[str, list[str]]:
    chains: dict[str, list[str]] = {}
    for entry in _config()["litellm_settings"]["fallbacks"]:
        chains.update(entry)
    return chains


def _routes() -> dict[str, dict[str, Any]]:
    return {route["model_name"]: route for route in _config()["model_list"]}


def test_fallback_chains_name_existing_routes() -> None:
    routes = _routes()
    for primary, chain in _fallback_chains().items():
        assert primary in routes
        assert all(name in routes for name in chain), chain


@pytest.mark.parametrize("primary", sorted(_fallback_chains()))
def test_first_fallback_sustains_an_agent_turn(primary: str) -> None:
    """An agent turn makes several calls within a minute: a first fallback with a small token-per-minute
    quota (Groq's free gpt-oss-120b: 8000) answered a multi-tool turn in ~150 s of 429 retries.
    """
    first = _fallback_chains()[primary][0]
    assert _routes()[first]["litellm_params"]["tpm"] >= 50_000, first


@pytest.mark.parametrize("primary", sorted(_fallback_chains()))
def test_primary_with_fallbacks_fails_fast(primary: str) -> None:
    route = _routes()[primary]
    params = route["litellm_params"]

    assert params["num_retries"] == 0  # the fallback chain is the retry
    assert params["stream_timeout"] <= 15
    assert params["timeout"] <= 30
    assert params["cooldown_time"] >= 30

    # Named exception types: a bare `allowed_fails` keeps litellm's single-deployment exemption.
    policy = route["model_info"]["allowed_fails_policy"]
    for name in ("ServiceUnavailableErrorAllowedFails", "TimeoutErrorAllowedFails", "RateLimitErrorAllowedFails"):
        assert policy[name] == 0
