"""
The built-in cost models from the bundled manifest must not price a model whose ID only
extends a priced model's ID with a version number: that is a newer model, not a snapshot
or alias of the older one (#16405).
"""

from datetime import datetime, timezone
from typing import Optional

import pytest

from phoenix.db import models
from phoenix.server.cost_tracking.cost_model_lookup import CostModelLookup
from phoenix.server.cost_tracking.manifest import BUNDLED_MANIFEST_PATH, parse_manifest


@pytest.fixture(scope="module")
def bundled_lookup() -> CostModelLookup:
    now = datetime.now(timezone.utc)
    manifest = parse_manifest(BUNDLED_MANIFEST_PATH.read_bytes())
    return CostModelLookup(
        models.GenerativeModel(
            id=model_id,
            name=manifest_model.name,
            provider=manifest_model.provider or "",
            type=manifest_model.type,
            start_time=None,
            name_pattern=manifest_model.name_pattern,
            is_built_in=True,
            created_at=now,
            updated_at=now,
        )
        for model_id, manifest_model in enumerate(manifest.models, start=1)
    )


@pytest.mark.parametrize(
    "span_model_name, expected_entry",
    [
        # Newer minor versions that the manifest does not price yet.
        ("claude-opus-5-7", None),
        ("us.anthropic.claude-opus-5-7", None),
        # Priced models, dated snapshots, platform prefixes, and letter suffixes keep
        # resolving to their own or their family's entry.
        ("claude-opus-5", "claude-opus-5"),
        ("claude-opus-5-5", "claude-opus-5-5"),
        ("claude-opus-5-20261001", "claude-opus-5"),
        ("claude-opus-5-latest", "claude-opus-5"),
        ("anthropic.claude-opus-5-v1:0", "anthropic.claude-opus-5"),
    ],
)
def test_bundled_models_do_not_price_a_newer_version_as_its_prefix(
    bundled_lookup: CostModelLookup,
    span_model_name: str,
    expected_entry: Optional[str],
) -> None:
    model = bundled_lookup.find_model(
        start_time=datetime.now(timezone.utc),
        attributes={"llm": {"model_name": span_model_name}},
    )
    assert (model.name if model else None) == expected_entry
