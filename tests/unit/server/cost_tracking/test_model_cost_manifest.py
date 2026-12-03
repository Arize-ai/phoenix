"""
Regression tests for src/phoenix/server/cost_tracking/manifests/v1.json.

Guards that LiteLLM whole-prompt tier rates (``*_above_NNNk_tokens``) survive the
sync from LiteLLM through ``scripts/cost_tracking/sync_models.py`` and land in the
manifest as ``threshold_based`` customizations. See Arize-ai/phoenix#14314.

Also guards that the current flagship lineup stays priced and, just as importantly,
stays distinguishable: several model IDs are prefixes of newer ones (``claude-opus-5``
of ``claude-opus-5-5``), so a span must bill against its own entry rather than the
older, pricier one it happens to be a prefix of.

And guards that the models never change without ``generated_at``: servers apply the manifest
only if it is newer than the one they have.
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

import phoenix
from phoenix.db import models
from phoenix.server.cost_tracking.cost_model_lookup import CostModelLookup
from phoenix.server.cost_tracking.manifest import (
    BUNDLED_MANIFEST_PATH,
    DEFAULT_MANIFEST_URL,
    SUPPORTED_SCHEMA_VERSION,
    compute_models_sha256,
    parse_manifest,
)

MANIFEST_PATH = (
    Path(__file__).resolve().parents[4]
    / "src"
    / "phoenix"
    / "server"
    / "cost_tracking"
    / "manifests"
    / "v1.json"
)


@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    with MANIFEST_PATH.open() as source:
        data: dict[str, Any] = json.load(source)
        return data


@pytest.fixture(scope="module")
def models_by_name(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {model["name"]: model for model in manifest["models"]}


@pytest.mark.parametrize(
    "model_name, token_type, threshold, base_rate, elevated_rate",
    [
        ("gemini-2.5-pro", "input", 200_000, 1.25e-6, 2.5e-6),
        ("gemini-2.5-pro", "output", 200_000, 1e-5, 1.5e-5),
        ("gpt-5.4", "input", 272_000, 2.5e-6, 5e-6),
        ("gpt-5.4", "output", 272_000, 1.5e-5, 2.25e-5),
        ("gpt-5.5", "input", 272_000, 5e-6, 1e-5),
        ("gpt-5.5", "output", 272_000, 3e-5, 4.5e-5),
        ("gpt-6-sol", "input", 272_000, 2e-6, 4e-6),
        ("gpt-6-sol", "output", 272_000, 1e-5, 1.5e-5),
        ("gpt-6-sol", "cache_read", 272_000, 2e-7, 4e-7),
        ("gpt-6-sol", "cache_write", 272_000, 2.5e-6, 5e-6),
        ("gpt-6-luna", "input", 272_000, 1e-7, 2e-7),
        ("gpt-6-luna", "output", 272_000, 5e-7, 7.5e-7),
        ("gpt-6-luna", "cache_read", 272_000, 1e-8, 2e-8),
        ("gpt-6-luna", "cache_write", 272_000, 1.25e-7, 2.5e-7),
        ("gpt-5.6-terra", "input", 272_000, 2e-6, 4e-6),
        ("gpt-5.6-terra", "output", 272_000, 1.2e-5, 1.8e-5),
        ("gpt-5.6-terra", "cache_read", 272_000, 2e-7, 4e-7),
        ("gpt-5.6-terra", "cache_write", 272_000, 2.5e-6, 5e-6),
        ("minimax/MiniMax-M3", "input", 512_000, 3e-7, 6e-7),
        ("minimax/MiniMax-M3", "output", 512_000, 1.2e-6, 2.4e-6),
        ("minimax/MiniMax-M3", "cache_read", 512_000, 6e-8, 1.2e-7),
    ],
)
def test_flagship_models_carry_threshold_based_tier_rates(
    models_by_name: dict[str, dict[str, Any]],
    model_name: str,
    token_type: str,
    threshold: float,
    base_rate: float,
    elevated_rate: float,
) -> None:
    assert model_name in models_by_name, f"missing model entry: {model_name}"
    prices = models_by_name[model_name]["token_prices"]

    matching = [price for price in prices if price["token_type"] == token_type]
    assert matching, f"{model_name} is missing a {token_type!r} token_price row"
    price = matching[0]

    assert price["base_rate"] == pytest.approx(base_rate, rel=1e-9)

    customization = price.get("customization")
    assert customization is not None, (
        f"{model_name}/{token_type} is missing a threshold_based customization; "
        "LiteLLM tier rates were dropped by the sync"
    )
    assert customization["type"] == "threshold_based"
    assert customization["key"] == "llm.token_count.prompt"
    assert customization["threshold"] == pytest.approx(threshold, rel=1e-9)
    assert customization["new_rate"] == pytest.approx(elevated_rate, rel=1e-9)


@pytest.mark.parametrize(
    "model_name, input_rate, output_rate, image_input_rate, image_output_rate",
    [
        # LiteLLM prices image generation output only as ``output_cost_per_image_token``;
        # the sync must fall back to that rate rather than dropping the model.
        ("gpt-image-2", 5e-6, 3e-5, 8e-6, 3e-5),
        ("gpt-image-1", 5e-6, 4e-5, 1e-5, 4e-5),
        ("gpt-image-1-mini", 2e-6, 8e-6, 2.5e-6, 8e-6),
        # Manually maintained until LiteLLM publishes them (released 2026-09-08).
        ("gpt-image-2.5-flare", 5e-6, 3e-5, 8e-6, 3e-5),
        ("gpt-image-2.5-sunburst", 5e-6, 3e-5, 8e-6, 3e-5),
    ],
)
def test_image_generation_models_carry_output_and_image_token_rates(
    models_by_name: dict[str, dict[str, Any]],
    model_name: str,
    input_rate: float,
    output_rate: float,
    image_input_rate: float,
    image_output_rate: float,
) -> None:
    assert model_name in models_by_name, f"missing model entry: {model_name}"
    prices = {
        (price["token_type"], price["is_prompt"]): price["base_rate"]
        for price in models_by_name[model_name]["token_prices"]
    }
    assert prices[("input", True)] == pytest.approx(input_rate, rel=1e-9)
    assert prices[("output", False)] == pytest.approx(output_rate, rel=1e-9)
    assert prices[("image", True)] == pytest.approx(image_input_rate, rel=1e-9)
    assert prices[("image", False)] == pytest.approx(image_output_rate, rel=1e-9)


@pytest.mark.parametrize(
    "model_name, input_rate, output_rate, cache_read_rate, cache_write_rate",
    [
        # LiteLLM prices Claude Opus 5.5 without long-context tiers, so its rows carry no
        # threshold_based customization: $4/$20 per MTok, with cache reads at 5% of input.
        ("claude-opus-5-5", 4e-6, 2e-5, 2e-7, 5e-6),
        ("claude-opus-5", 5e-6, 2.5e-5, 5e-7, 6.25e-6),
    ],
)
def test_flat_rate_models_carry_every_token_rate(
    models_by_name: dict[str, dict[str, Any]],
    model_name: str,
    input_rate: float,
    output_rate: float,
    cache_read_rate: float,
    cache_write_rate: float,
) -> None:
    assert model_name in models_by_name, f"missing model entry: {model_name}"
    prices = {price["token_type"]: price for price in models_by_name[model_name]["token_prices"]}
    for token_type, expected_rate in (
        ("input", input_rate),
        ("output", output_rate),
        ("cache_read", cache_read_rate),
        ("cache_write", cache_write_rate),
    ):
        assert token_type in prices, f"{model_name} is missing a {token_type!r} token_price row"
        assert prices[token_type]["base_rate"] == pytest.approx(expected_rate, rel=1e-9)
        assert prices[token_type].get("customization") is None, (
            f"{model_name}/{token_type} gained a tier customization; LiteLLM does not publish one"
        )


@pytest.mark.parametrize(
    "model_name, provider, input_rate, output_rate, cache_read_rate",
    [
        # Direct Mistral AI API prices from LiteLLM ``mistral/*`` IDs. OpenInference uses
        # ``llm.provider = "mistralai"`` (not LiteLLM's ``mistral`` string).
        ("mistral/mistral-large-latest", "mistralai", 7e-7, 2.1e-6, 7e-8),
        ("mistral/mistral-small-latest", "mistralai", 1.5e-7, 6e-7, 1.5e-8),
        ("mistral/codestral-latest", "mistralai", 3e-7, 9e-7, 3e-8),
        ("mistral/pixtral-large-latest", "mistralai", 2e-6, 6e-6, 2e-7),
    ],
)
def test_direct_mistral_models_carry_openinference_provider_and_rates(
    models_by_name: dict[str, dict[str, Any]],
    model_name: str,
    provider: str,
    input_rate: float,
    output_rate: float,
    cache_read_rate: float,
) -> None:
    assert model_name in models_by_name, f"missing model entry: {model_name}"
    model = models_by_name[model_name]
    assert model.get("provider") == provider
    assert model["name_pattern"] == (model_name.removeprefix("mistral/") + r"(?!-\d{1,2}(?!\d))")
    prices = {price["token_type"]: price for price in model["token_prices"]}
    assert prices["input"]["base_rate"] == pytest.approx(input_rate, rel=1e-9)
    assert prices["output"]["base_rate"] == pytest.approx(output_rate, rel=1e-9)
    assert prices["cache_read"]["base_rate"] == pytest.approx(cache_read_rate, rel=1e-9)
    assert "cache_write" not in prices


@pytest.mark.parametrize(
    "span_model_name, span_provider, expected_entry",
    [
        ("mistral-large-latest", "mistralai", "mistral/mistral-large-latest"),
        ("mistral-small-latest", "mistralai", "mistral/mistral-small-latest"),
        ("codestral-latest", "mistralai", "mistral/codestral-latest"),
        # Provider-less spans still match by name_pattern alone.
        ("mistral-large-latest", None, "mistral/mistral-large-latest"),
        # Together-hosted Mistral stays on the together provider entry.
        (
            "mistralai/Mistral-7B-Instruct-v0.3",
            "together",
            "together_ai/mistralai/Mistral-7B-Instruct-v0.3",
        ),
        # Unknown model name does not resolve.
        ("totally-unknown-mistral-model", "mistralai", None),
    ],
)
def test_mistral_span_model_names_resolve_to_manifest_entries(
    built_in_lookup: CostModelLookup,
    span_model_name: str,
    span_provider: str | None,
    expected_entry: str | None,
) -> None:
    attributes: dict[str, Any] = {"llm": {"model_name": span_model_name}}
    if span_provider is not None:
        attributes["llm"]["provider"] = span_provider
    model = built_in_lookup.find_model(
        start_time=datetime.now(timezone.utc),
        attributes=attributes,
    )
    if expected_entry is None:
        assert model is None
    else:
        assert model is not None, f"no built-in model priced {span_model_name}"
        assert model.name == expected_entry
        if span_provider is not None:
            assert model.provider == span_provider


@pytest.fixture(scope="module")
def built_in_lookup(manifest: dict[str, Any]) -> CostModelLookup:
    """A lookup over every built-in model, mirroring how the facilitator seeds them."""
    now = datetime.now(timezone.utc)
    all_models = [*manifest["models"], *manifest.get("non_llm_models", [])]
    return CostModelLookup(
        models.GenerativeModel(
            id=index,
            name=model["name"],
            provider=model.get("provider") or "",
            type=model.get("type", "LLM"),
            start_time=None,
            name_pattern=re.compile(model["name_pattern"]),
            is_built_in=True,
            created_at=now,
            updated_at=now,
        )
        # Enumerate from 1 so that the built-in tie-breaker (-id) stays ordered by
        # manifest position, as it is for database-assigned ids.
        for index, model in enumerate(all_models, start=1)
    )


@pytest.mark.parametrize(
    "span_model_name, expected_entry",
    [
        # A model ID that is a prefix of a newer one must not bill at the newer model's rates,
        # and vice versa: claude-opus-5's pattern also matches claude-opus-5-5.
        ("claude-opus-5-5", "claude-opus-5-5"),
        ("claude-opus-5", "claude-opus-5"),
        # Platform-specific IDs for the same model resolve to the same entry, unless LiteLLM
        # lists the platform ID with its own prices.
        ("anthropic.claude-opus-5-5", "anthropic.claude-opus-5-5"),
        ("claude-opus-5-5@default", "claude-opus-5-5"),
        # The GPT-6 tiers released alongside the flagship, plus the GPT-5.6 Terra tier
        # that has no GPT-6 counterpart.
        ("gpt-6-astra", "gpt-6-astra"),
        ("gpt-6-sol", "gpt-6-sol"),
        ("gpt-6-luna", "gpt-6-luna"),
        # LiteLLM lists this regional ID with its own prices.
        ("us.openai.gpt-6-luna", "us.openai.gpt-6-luna"),
        ("gpt-5.6-sol", "gpt-5.6-sol"),
        ("gpt-5.6-terra", "gpt-5.6-terra"),
        ("gpt-5.6-luna", "gpt-5.6-luna"),
        # LiteLLM lists the Gemini 4 models only under gemini/ and vertex_ai/.
        ("gemini-4-argon", "gemini/gemini-4-argon"),
        ("gemini-4-neon", "gemini/gemini-4-neon"),
        ("muse-wonder-1.0", "meta/muse-wonder-1.0"),
    ],
)
def test_current_lineup_resolves_to_its_own_manifest_entry(
    built_in_lookup: CostModelLookup,
    span_model_name: str,
    expected_entry: str,
) -> None:
    model = built_in_lookup.find_model(
        start_time=datetime.now(timezone.utc),
        attributes={"llm": {"model_name": span_model_name}},
    )
    assert model is not None, f"no built-in model priced {span_model_name}"
    assert model.name == expected_entry


def test_every_manifest_entry_resolves_to_itself(
    manifest: dict[str, Any], built_in_lookup: CostModelLookup
) -> None:
    mismatched = {}
    for entry in [*manifest["models"], *manifest["non_llm_models"]]:
        model = built_in_lookup.find_model(
            start_time=datetime.now(timezone.utc),
            attributes={
                "openinference": {"span": {"kind": entry.get("type", "LLM")}},
                "llm": {"model_name": entry["name"]},
            },
        )
        # The same model ID listed under several providers shares one pattern, and
        # without a provider attribute any of those entries is a correct match.
        if model is None or model.name_pattern.pattern != entry["name_pattern"]:
            mismatched[entry["name"]] = model.name if model else None
    assert not mismatched


@pytest.mark.parametrize(
    "span_model_name, expected_entry",
    [
        # Dated snapshots and alternation groups still resolve to the base entry.
        ("claude-opus-5-20261001", "claude-opus-5"),
        ("gpt-35-turbo", "gpt-3.5-turbo"),
        ("gpt-35-turbo-16k", "gpt-3.5-turbo-16k"),
        # Letter and version suffixes still fall back to the entry they extend.
        ("anthropic.claude-opus-5-v1:0", "anthropic.claude-opus-5"),
        ("claude-opus-5-latest", "claude-opus-5"),
        ("chatgpt-4o-latest", "gpt-4o"),
        ("gpt-4o-audio-preview", "gpt-4o"),
        ("gpt-4.1-mini-latest", "gpt-4.1-mini"),
        ("gpt-5.4-mini-high", "gpt-5.4-mini"),
        ("gemini-2.5-flash-preview-05-20", "gemini-2.5-flash"),
        ("gemini-2.5-flash-image-preview", "gemini-2.5-flash-image"),
        ("o1-mini", "o1"),
        ("o3-mini-high", "o3-mini"),
    ],
)
def test_version_boundary_keeps_snapshot_and_alias_matches(
    built_in_lookup: CostModelLookup,
    span_model_name: str,
    expected_entry: str,
) -> None:
    model = built_in_lookup.find_model(
        start_time=datetime.now(timezone.utc),
        attributes={"llm": {"model_name": span_model_name}},
    )
    assert model is not None, f"no built-in model priced {span_model_name}"
    assert model.name == expected_entry


def test_every_manifest_pattern_ends_with_the_version_boundary(
    manifest: dict[str, Any],
) -> None:
    # sync_models.py sets name_pattern only when it adds an entry, so an entry added by
    # hand or carried in by a merge keeps whatever pattern it came with.
    missing = [
        entry["name"]
        for entry in [*manifest["models"], *manifest["non_llm_models"]]
        if not entry["name_pattern"].endswith(r"(?!-\d{1,2}(?!\d))")
    ]
    assert not missing


@pytest.mark.parametrize(
    "span_kind, span_model_name, unexpected_entry",
    [
        # A not-yet-priced model whose ID extends an existing one must not
        # silently bill at the older model's rates (#16405).
        ("LLM", "claude-opus-5-7", "claude-opus-5"),
        ("LLM", "us.anthropic.claude-opus-5-7", "us.anthropic.claude-opus-5"),
        ("LLM", "gpt-6-luna-2", "gpt-6-luna"),
        ("EMBEDDING", "gemini-embedding-2-1", "gemini-embedding-2"),
        ("DECISION", "gpt-6-luna-2", "gpt-6-luna"),
    ],
)
def test_unpriced_model_extending_existing_id_does_not_bill_as_prefix(
    built_in_lookup: CostModelLookup,
    span_kind: str,
    span_model_name: str,
    unexpected_entry: str,
) -> None:
    model = built_in_lookup.find_model(
        start_time=datetime.now(timezone.utc),
        attributes={
            "openinference": {"span": {"kind": span_kind}},
            "llm": {"model_name": span_model_name},
        },
    )
    assert model is None, f"{span_model_name} billed as {model.name}, not {unexpected_entry}"


@pytest.mark.parametrize(
    "span_model_name, input_rate, output_rate",
    [
        # Bedrock cross-region inference profiles bill at Bedrock's regional rate, 10% above
        # Anthropic's list price, as LiteLLM lists for these ids: $3.30/$16.50 per MTok for
        # Sonnet 4.5 and $5.50/$27.50 for Opus 4.5.
        ("us.anthropic.claude-sonnet-4-5-20250929-v1:0", 3.3e-6, 1.65e-5),
        ("jp.anthropic.claude-sonnet-4-5-20250929-v1:0", 3.3e-6, 1.65e-5),
        ("eu.anthropic.claude-opus-4-5-20251101-v1:0", 5.5e-6, 2.75e-5),
    ],
)
def test_bedrock_cross_region_claude_ids_resolve_to_regional_rates(
    built_in_lookup: CostModelLookup,
    models_by_name: dict[str, dict[str, Any]],
    span_model_name: str,
    input_rate: float,
    output_rate: float,
) -> None:
    model = built_in_lookup.find_model(
        start_time=datetime.now(timezone.utc),
        attributes={"llm": {"model_name": span_model_name}},
    )
    assert model is not None, f"no built-in model priced {span_model_name}"
    prices = {
        (price["token_type"], price["is_prompt"]): price["base_rate"]
        for price in models_by_name[model.name]["token_prices"]
    }
    billed_at = f"{span_model_name} bills at the rates of {model.name}"
    assert prices[("input", True)] == pytest.approx(input_rate, rel=1e-9), billed_at
    assert prices[("output", False)] == pytest.approx(output_rate, rel=1e-9), billed_at


def test_embedding_entries_carry_only_an_input_rate(manifest: dict[str, Any]) -> None:
    # Embedding spans report no output tokens, so the sync prices embedding models on input
    # tokens alone.
    embeddings = [model for model in manifest["non_llm_models"] if model["type"] == "EMBEDDING"]
    assert embeddings
    for model in embeddings:
        prices = [(p["token_type"], p["is_prompt"]) for p in model["token_prices"]]
        assert prices == [("input", True)], model["name"]


@pytest.mark.parametrize(
    "span_model_name, span_provider, expected_entry",
    [
        ("text-embedding-3-small", None, "text-embedding-3-small"),
        # Prefix pairs must resolve to their own entry rather than the shorter prefix.
        ("text-embedding-ada-002", None, "text-embedding-ada-002"),
        ("text-embedding-ada-002-v2", None, "text-embedding-ada-002-v2"),
        # google-genai prefixes embedding model IDs with ``models/``.
        ("models/gemini-embedding-001", "google", "gemini-embedding-001"),
        ("gemini-embedding-2", None, "gemini-embedding-2"),
        ("gemini-embedding-2-preview", None, "gemini-embedding-2-preview"),
        ("mistral-embed", "mistralai", "mistral/mistral-embed"),
        ("mistral-embed", None, "mistral/mistral-embed"),
        ("mistral-embed-2312", "mistralai", "mistral/mistral-embed-2312"),
        ("codestral-embed", "mistralai", "mistral/codestral-embed"),
        ("codestral-embed-2505", "mistralai", "mistral/codestral-embed-2505"),
        ("BAAI/bge-base-en-v1.5", "together", "together_ai/BAAI/bge-base-en-v1.5"),
    ],
)
def test_embedding_span_model_names_resolve_apart_from_other_types(
    built_in_lookup: CostModelLookup,
    span_model_name: str,
    span_provider: str | None,
    expected_entry: str,
) -> None:
    now = datetime.now(timezone.utc)
    embedding_attrs: dict[str, Any] = {
        "openinference": {"span": {"kind": "EMBEDDING"}},
        "embedding": {"model_name": span_model_name},
    }
    if span_provider is not None:
        embedding_attrs["llm"] = {"provider": span_provider}
    embedding_model = built_in_lookup.find_model(start_time=now, attributes=embedding_attrs)
    assert embedding_model is not None
    assert (embedding_model.name, embedding_model.type) == (expected_entry, "EMBEDDING")

    assert (
        built_in_lookup.find_model(
            start_time=now,
            attributes={"llm": {"model_name": span_model_name}},
        )
        is None
    )
    assert (
        built_in_lookup.find_model(
            start_time=now,
            attributes={
                "openinference": {"span": {"kind": "DECISION"}},
                "decision": {"model_name": span_model_name},
            },
        )
        is None
    )


def test_checked_in_manifest_parses_without_skipping_entries(
    manifest: dict[str, Any],
) -> None:
    # Servers fetch this file from GitHub, so anything parse_manifest rejects or skips here
    # would be rejected or skipped by every running server too.
    parsed = parse_manifest(MANIFEST_PATH.read_bytes())
    assert parsed.schema_version == SUPPORTED_SCHEMA_VERSION
    assert [model.key for model in parsed.models] == [
        *((model["name"], "LLM") for model in manifest["models"]),
        *((model["name"], model["type"]) for model in manifest["non_llm_models"]),
    ]


def test_checked_in_manifest_reads_the_same_on_servers_that_predate_types(
    manifest: dict[str, Any],
) -> None:
    # Servers released before model types (such as 21.0.0) fetch this same file. They ignore
    # non_llm_models and price every entry in models as an LLM, keyed by name alone, so models
    # must hold only LLMs. Removing non_llm_models must leave exactly the LLMs.
    assert all("type" not in model for model in manifest["models"])
    without_types = {key: value for key, value in manifest.items() if key != "non_llm_models"}
    parsed_without_types = parse_manifest(json.dumps(without_types))
    parsed = parse_manifest(MANIFEST_PATH.read_bytes())
    assert parsed_without_types.models == [model for model in parsed.models if model.type == "LLM"]


def test_decision_entries_carry_expected_rates_and_tiers(manifest: dict[str, Any]) -> None:
    decisions = {
        model["name"]: model for model in manifest["non_llm_models"] if model["type"] == "DECISION"
    }

    luna = decisions["gpt-6-luna"]
    assert luna.get("provider") is None
    luna_prices = {price["token_type"]: price for price in luna["token_prices"]}
    assert set(luna_prices) == {"input", "output", "cache_read", "cache_write"}
    assert luna_prices["output"]["base_rate"] == 0.0
    assert luna_prices["output"].get("customization") is None
    for token_type, base_rate, elevated_rate in (
        ("input", 1e-7, 2e-7),
        ("cache_read", 1e-8, 2e-8),
        ("cache_write", 1.25e-7, 2.5e-7),
    ):
        assert luna_prices[token_type]["base_rate"] == pytest.approx(base_rate, rel=1e-9)
        assert luna_prices[token_type]["customization"] == {
            "type": "threshold_based",
            "key": "decision.token_count.input",
            "threshold": 272_000.0,
            "new_rate": pytest.approx(elevated_rate, rel=1e-9),
        }

    for jev_name in (
        "typesafe/jev-latest",
        "typesafe/jev-1.14.0",
        "typesafe/jev-1.13.0",
        "typesafe/jev-preview",
    ):
        jev = decisions[jev_name]
        assert jev.get("provider") == "typesafe"
        assert jev["token_prices"] == [
            {
                "base_rate": pytest.approx(4.2e-8, rel=1e-9),
                "is_prompt": True,
                "token_type": "input",
            },
            {"base_rate": 0.0, "is_prompt": False, "token_type": "output"},
        ]


@pytest.mark.parametrize(
    "span_model_name, span_provider, expected_decision_entry, expected_llm_entry",
    [
        ("gpt-6-luna", None, "gpt-6-luna", "gpt-6-luna"),
        ("us.openai.gpt-6-luna", None, "gpt-6-luna", "us.openai.gpt-6-luna"),
        ("jev-latest", "typesafe", "typesafe/jev-latest", None),
        ("jev-latest", None, "typesafe/jev-latest", None),
        ("jev-1.13.0", "typesafe", "typesafe/jev-1.13.0", None),
        ("gemini-decision-1", None, "gemini/gemini-decision-1", None),
    ],
)
def test_decision_span_model_names_resolve_apart_from_llm_entries(
    built_in_lookup: CostModelLookup,
    span_model_name: str,
    span_provider: str | None,
    expected_decision_entry: str,
    expected_llm_entry: str | None,
) -> None:
    now = datetime.now(timezone.utc)
    decision_attrs: dict[str, Any] = {
        "openinference": {"span": {"kind": "DECISION"}},
        "decision": {"model_name": span_model_name},
    }
    if span_provider is not None:
        decision_attrs["decision"]["provider"] = span_provider
    decision_model = built_in_lookup.find_model(start_time=now, attributes=decision_attrs)
    assert decision_model is not None
    assert (decision_model.name, decision_model.type) == (expected_decision_entry, "DECISION")

    llm_model = built_in_lookup.find_model(
        start_time=now,
        attributes={"llm": {"model_name": span_model_name}},
    )
    if expected_llm_entry is None:
        assert llm_model is None
    else:
        assert llm_model is not None
        assert (llm_model.name, llm_model.type) == (expected_llm_entry, "LLM")


def test_bundled_manifest_is_the_one_servers_fetch() -> None:
    # Servers fetch the bundled file from GitHub, and the sync script writes it, so the URL
    # must point at it. Compared within the package, since CI tests an installed copy of it.
    package_path = BUNDLED_MANIFEST_PATH.relative_to(Path(phoenix.__file__).parent)
    assert package_path == MANIFEST_PATH.relative_to(MANIFEST_PATH.parents[3])
    repo_root = MANIFEST_PATH.parents[5]
    assert DEFAULT_MANIFEST_URL.endswith("/main/" + MANIFEST_PATH.relative_to(repo_root).as_posix())


def test_models_are_not_changed_without_bumping_generated_at(manifest: dict[str, Any]) -> None:
    models = [*manifest["models"], *manifest.get("non_llm_models", [])]
    assert manifest.get("models_sha256") == compute_models_sha256(models), (
        "The manifest's models changed without generated_at. Servers would skip the change, "
        "since they apply only a newer manifest. Run "
        "`uv run python scripts/cost_tracking/sync_models.py --bump-generated-at`."
    )
