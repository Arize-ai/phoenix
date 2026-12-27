import pytest

from phoenix.trace.utils import json_lines_to_df


@pytest.mark.parametrize("lines", [[], [""], ["\n", " \t "]])
def test_json_lines_to_df_rejects_input_without_records(lines: list[str]) -> None:
    with pytest.raises(ValueError, match=r"JSONL input contains no records\."):
        json_lines_to_df(lines)
