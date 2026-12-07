import pytest

from phoenix.server.api.helpers.headers import DuplicateHeaderError, build_headers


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
