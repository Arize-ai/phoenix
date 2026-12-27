from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import Dialect

from phoenix.db import models
from phoenix.server.experiment_filters import (
    ExperimentFilterConditionError,
    apply_experiment_filter,
)
from phoenix.server.experiments.filter import compile_experiment_filter


@pytest.mark.parametrize(
    "condition",
    [
        'metadata["model"] == "gpt-5"',
        'metadata["value"] in [0.7, 2]',
        'metadata["value"] not in [-1, 2]',
        'metadata["flag"] in [True, False]',
        '"x" not in metadata["label"]',
        "0 < repetitions < 3",
        'float(metadata["value"]) / repetitions > 0.2',
        'str(metadata["value"]) == "3"',
        "repetitions / 0 > 1",
        "repetitions % 2 == 1",
        'created_at > "2026-01-01T00:00:00Z"',
        '"2026-01-01T00:00:00+01:00" > updated_at',
        'metadata["value"] is None',
        "name in []",
        "name not in []",
        'metadata["x"] > metadata["y"]',
        "repetitions < 3000000000",
    ],
)
def test_compiles_for_both_databases(condition: str) -> None:
    statement = apply_experiment_filter(condition=condition, stmt=select(models.Experiment))
    for dialect in (sqlite.dialect(), postgresql.dialect()):  # type: ignore[no-untyped-call]
        assert "WHERE" in str(statement.compile(dialect=dialect))


@pytest.mark.parametrize(
    ("condition", "sqlite_predicate", "postgresql_predicate"),
    [
        (
            'not (name == "x" or repetitions < 3)',
            (
                "NOT (experiments.name = ? OR "
                "CAST(experiments.repetitions AS NUMERIC) < CAST(? AS NUMERIC))",
                ("x", 3),
            ),
            (
                "NOT (experiments.name = ?::VARCHAR OR "
                "CAST(experiments.repetitions AS NUMERIC) < CAST(?::BIGINT AS NUMERIC))",
                ("x", 3),
            ),
        ),
        (
            'name in ["alpha", "beta"]',
            ("experiments.name IN (?, ?)", ("alpha", "beta")),
            ("experiments.name IN (?::VARCHAR, ?::VARCHAR)", ("alpha", "beta")),
        ),
        (
            '"REFUND_%" in description',
            (
                "text_contains(text_casefold(experiments.description), text_casefold(?)) = 1",
                ("REFUND_%",),
            ),
            (
                "experiments.description ILIKE concat(?::VARCHAR, "
                "replace(replace(replace(?::VARCHAR, ?::VARCHAR, ?::VARCHAR), "
                "?::VARCHAR, ?::VARCHAR), ?::VARCHAR, ?::VARCHAR), ?::VARCHAR)",
                ("%", "REFUND_%", "\\", "\\\\", "%", r"\%", "_", r"\_", "%"),
            ),
        ),
        (
            'created_at > "2026-01-01T01:00:00+01:00"',
            ("experiments.created_at > ?", (datetime(2026, 1, 1, tzinfo=timezone.utc),)),
            (
                "experiments.created_at > ?::TIMESTAMP WITH TIME ZONE",
                (datetime(2026, 1, 1, tzinfo=timezone.utc),),
            ),
        ),
        (
            "None is not description",
            ("experiments.description IS NOT NULL", ()),
            ("experiments.description IS NOT NULL", ()),
        ),
    ],
)
def test_compiles_parameterized_predicate(
    condition: str,
    sqlite_predicate: tuple[str, tuple[object, ...]],
    postgresql_predicate: tuple[str, tuple[object, ...]],
) -> None:
    statement = apply_experiment_filter(condition=condition, stmt=select(models.Experiment.id))
    for dialect, (expected_sql, expected_parameters) in (
        (sqlite.dialect(), sqlite_predicate),
        (postgresql.dialect(paramstyle="qmark"), postgresql_predicate),  # type: ignore[no-untyped-call]
    ):
        compiled = statement.compile(dialect=dialect, compile_kwargs={"render_postcompile": True})
        assert str(compiled).partition("\nWHERE ")[2] == expected_sql
        assert tuple(compiled.params[name] for name in compiled.positiontup or ()) == (
            expected_parameters
        )


@pytest.mark.parametrize(
    ("dialect", "json_type_sql", "text_extraction_sql"),
    [
        (
            sqlite.dialect(),
            "json_type(experiments.metadata, ?) IN (?, ?)",
            "CAST(CAST(JSON_EXTRACT(experiments.metadata, ?) AS VARCHAR) AS VARCHAR) END = ?",
        ),
        (
            postgresql.dialect(paramstyle="qmark"),  # type: ignore[no-untyped-call]
            "jsonb_typeof((experiments.metadata #> ?)) = ?::VARCHAR",
            "CAST(CAST((experiments.metadata #>> ?) AS VARCHAR) AS VARCHAR) END = ?::VARCHAR",
        ),
    ],
)
def test_compiles_parameterized_metadata_path(
    dialect: Dialect,
    json_type_sql: str,
    text_extraction_sql: str,
) -> None:
    statement = apply_experiment_filter(
        condition='metadata["details"]["model"] == "gpt-5"',
        stmt=select(models.Experiment.id),
    )
    compiled = statement.compile(dialect=dialect, compile_kwargs={"render_postcompile": True})
    predicate = str(compiled).partition("\nWHERE ")[2]
    assert json_type_sql in predicate
    assert predicate.endswith(text_extraction_sql)
    assert tuple(compiled.params[name] for name in (compiled.positiontup or ())[-2:]) == (
        ["details", "model"],
        "gpt-5",
    )


@pytest.mark.parametrize(
    "condition",
    [
        "name",
        "True",
        "repetitions + 1",
        "name and repetitions > 1",
        'not metadata["flag"]',
        "name == 1",
        "repetitions == True",
        'name > "x"',
        'created_at > "2026-01-01"',
        'created_at > "0001-01-01T00:00:00+01:00"',
        'metadata["a"][0] == "x"',
        'metadata[name] == "x"',
        'metadata["a"][1:2] == "x"',
        'metadata.model == "x"',
        'name.startswith("x")',
        '__import__("os").system("false") == 0',
        "(lambda: True)()",
        "[value for value in name] == []",
        '{"key": "value"} == name',
        'name == f"{repetitions}"',
        'name == b"x"',
        "repetitions == 1j",
        "repetitions == 1e999",
        "repetitions == 9223372036854775808",
        'name == "x\\x00y"',
        'ｎａｍｅ == "name"',
        'ｎａｍｅ == "x" or name == "y"',
        "repetitions ** 2 > 1",
        "repetitions // 2 > 1",
        "~repetitions > 1",
        "repetitions is 1",
        'metadata["x"] == [1, 2]',
        'name in ["x", 1]',
        'name in ["x", None]',
        "name in [description]",
        'name in "other"',
        'int(metadata["n"]) == 1',
        "float(name) == 1",
        'str(repetitions) == "1"',
        'float(metadata["n"], fallback=0) == 1',
        '"x" in repetitions',
    ],
)
def test_rejects_unsupported_expressions(condition: str) -> None:
    with pytest.raises(ExperimentFilterConditionError):
        apply_experiment_filter(condition=condition, stmt=select(models.Experiment))


def test_binds_untrusted_text_as_a_parameter() -> None:
    value = "x' OR 1=1 --"
    statement = apply_experiment_filter(
        condition=f"name == {value!r}", stmt=select(models.Experiment)
    )
    compiled = statement.compile(dialect=postgresql.dialect())  # type: ignore[no-untyped-call]
    assert value not in str(compiled)
    assert value in compiled.params.values()


@pytest.mark.parametrize(
    "condition", ["-" * 300 + "repetitions > 1", " or ".join(["1 == 1"] * 300)]
)
def test_rejects_excessive_expression_complexity(condition: str) -> None:
    with pytest.raises(ExperimentFilterConditionError, match="nested too deeply"):
        apply_experiment_filter(condition=condition, stmt=select(models.Experiment))


def test_empty_condition_does_not_add_a_predicate() -> None:
    statement = select(models.Experiment)
    assert compile_experiment_filter("") is None
    assert apply_experiment_filter(condition="", stmt=statement) is statement


def test_syntax_error_does_not_report_a_python_filename() -> None:
    with pytest.raises(ExperimentFilterConditionError) as error:
        apply_experiment_filter(condition="repetitions >", stmt=select(models.Experiment))
    assert str(error.value) == "invalid syntax"


@pytest.mark.parametrize("condition", ["name == 'x'" + " " * 4096, "-" * 10000 + "repetitions > 1"])
def test_rejects_overlong_conditions_before_parsing(condition: str) -> None:
    with pytest.raises(ExperimentFilterConditionError, match="at most 4096 characters"):
        apply_experiment_filter(condition=condition, stmt=select(models.Experiment))


def test_rejects_parser_stack_exhaustion_as_input_error() -> None:
    with pytest.raises(ExperimentFilterConditionError, match="nested too deeply"):
        apply_experiment_filter(
            condition="-" * 3000 + "repetitions > 1", stmt=select(models.Experiment)
        )


def test_rejects_excessive_sql_expansion() -> None:
    denominator = "2"
    for _ in range(12):
        denominator = f"(repetitions % {denominator})"
    with pytest.raises(ExperimentFilterConditionError, match="expands to too much SQL"):
        apply_experiment_filter(condition=f"{denominator} > 1", stmt=select(models.Experiment))


@pytest.mark.parametrize(
    ("condition", "conversion"),
    [
        ('metadata["score"] * 2 > 1', "float(metadata['score'])"),
        ('-metadata["score"] < 0', "float(metadata['score'])"),
    ],
)
def test_suggests_converting_metadata_in_arithmetic(condition: str, conversion: str) -> None:
    with pytest.raises(ExperimentFilterConditionError) as error:
        apply_experiment_filter(condition=condition, stmt=select(models.Experiment))
    assert f"convert it with `{conversion}`" in str(error.value)


def test_unexpected_compiler_errors_are_not_reported_as_bad_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_attribute_error(condition: str) -> None:
        raise AttributeError("internal")

    monkeypatch.setattr(
        "phoenix.server.experiment_filters.compile_experiment_filter", raise_attribute_error
    )
    with pytest.raises(AttributeError):
        apply_experiment_filter(condition="repetitions > 1", stmt=select(models.Experiment))
