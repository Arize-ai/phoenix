from __future__ import annotations

import logging
from typing import Optional

import pytest

from phoenix.client.utils._parse_env_headers import parse_env_headers


@pytest.mark.parametrize(
    ("raw_headers", "expected_headers"),
    [
        (None, {}),
        ("", {}),
        ("x-custom=value", {"x-custom": "value"}),
        (
            "Authorization=Bearer%20token123, x-tenant=acme",
            {"authorization": "Bearer token123", "x-tenant": "acme"},
        ),
        ("x-token=abc=def==", {"x-token": "abc=def=="}),
    ],
)
def test_parse_env_headers_valid_inputs(
    raw_headers: Optional[str],
    expected_headers: dict[str, str],
) -> None:
    assert parse_env_headers(raw_headers) == expected_headers


def test_parse_env_headers_redacts_invalid_header_value_in_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    token_value = "example-token-98765"
    raw_headers = f"x-valid=ok,Authorization=Bearer {token_value}"

    with caplog.at_level(logging.WARNING):
        parsed_headers = parse_env_headers(raw_headers)

    assert parsed_headers == {"x-valid": "ok"}
    assert "Authorization: ****" in caplog.text
    assert token_value not in caplog.text
    assert "Bearer" not in caplog.text


@pytest.mark.parametrize(
    "malformed_segment",
    [
        "bare-token-12345",
        "=empty-name-value-12345",
        "   =whitespace-name-value-12345",
        "Bearer base64-value-12345==",
    ],
)
def test_parse_env_headers_does_not_log_malformed_segment_without_valid_name(
    malformed_segment: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        parsed_headers = parse_env_headers(malformed_segment)

    assert parsed_headers == {}
    assert "Header format invalid!" in caplog.text
    assert "12345" not in caplog.text
    assert malformed_segment.strip() not in caplog.text
