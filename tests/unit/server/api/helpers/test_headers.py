import pytest

from phoenix.server.api.helpers.headers import (
    DuplicateHeaderError,
    InvalidHeaderError,
    build_headers,
)


class TestBuildHeaders:
    @pytest.mark.parametrize("headers", [None, []])
    def test_no_headers_is_none(self, headers: list[tuple[str, str]] | None) -> None:
        assert build_headers(headers) is None

    def test_blank_values_and_names_are_dropped(self) -> None:
        assert build_headers(
            [("X-Foo", ""), ("X-Bar", " \t"), ("  ", "value"), ("X-Baz", "baz")]
        ) == {"X-Baz": "baz"}

    def test_only_blank_entries_is_none(self) -> None:
        assert build_headers([("X-Foo", ""), ("X-Bar", "  ")]) is None

    def test_names_are_trimmed_and_values_kept_verbatim(self) -> None:
        assert build_headers([(" X-Foo ", "  hello world  ")]) == {"X-Foo": "  hello world  "}

    def test_duplicate_names_ignoring_case_are_rejected(self) -> None:
        with pytest.raises(DuplicateHeaderError, match="X-Key"):
            build_headers([("x-key", "a"), ("X-Key", "b")])

    @pytest.mark.parametrize(
        "name, value",
        [
            pytest.param("X Bad", "value", id="space_in_name"),
            pytest.param("X-Bad:", "value", id="colon_in_name"),
            pytest.param("X-Key", "secret\r\nHost: attacker.example", id="line_break_in_value"),
            pytest.param("X-Key", "caf\u00e9", id="non_ascii_value"),
        ],
    )
    def test_names_and_values_outside_rfc_7230_are_rejected_without_the_value(
        self, name: str, value: str
    ) -> None:
        with pytest.raises(InvalidHeaderError) as error:
            build_headers([(name, value)])
        assert value not in str(error.value)

    def test_a_token_value_is_accepted(self) -> None:
        token = "\ue000REDACTED\ue000ab12\ue000payload"
        assert build_headers([("X-Key", token)]) == {"X-Key": token}
