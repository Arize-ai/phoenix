import json
from copy import deepcopy
from datetime import datetime, timezone
from secrets import token_hex
from typing import Any, AsyncIterator, Sequence

import pytest
import sqlalchemy as sa
from deepdiff.diff import DeepDiff
from sqlalchemy import select
from sqlalchemy.dialects import postgresql as postgresql_dialect
from sqlalchemy.dialects import sqlite as sqlite_dialect
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import RelationshipDirection, selectinload
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.types.annotation_configs import (
    AnnotationConfigType,
    CategoricalAnnotationConfig,
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    ContinuousOutputConfig,
    OptimizationDirection,
    OutputConfigType,
)
from phoenix.db.types.destinations import WebhookDestinationConfig
from phoenix.db.types.evaluator_definition import InlineCodeEvaluatorDefinition
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
    PromptStringTemplate,
    PromptTemplateFormat,
    PromptTemplateType,
)
from phoenix.server.api.events.event_types import EventType
from phoenix.server.encryption import EncryptionService
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _add_project


async def test_projects_with_session_injection(
    db: DbSessionFactory,
    project: Any,
) -> None:
    # this test demonstrates parametrizing the session fixture
    statement = select(models.Project).where(models.Project.name == "test_project")
    async with db() as session:
        result = (await session.execute(statement)).scalars().first()
    assert result is not None


async def test_projects_with_db_injection(
    db: DbSessionFactory,
    project: Any,
) -> None:
    # this test demonstrates mixing the db and model fixtures
    statement = select(models.Project).where(models.Project.name == "test_project")
    async with db() as session:
        result = (await session.execute(statement)).scalars().first()
    assert result is not None


async def test_empty_projects(
    db: DbSessionFactory,
) -> None:
    # shows that databases are reset between tests
    statement = select(models.Project).where(models.Project.name == "test_project")
    async with db() as session:
        result = (await session.execute(statement)).scalars().first()
    assert not result


class TestCaseInsensitiveContains:
    @pytest.fixture
    async def _case_insensitive_data(
        self,
        db: DbSessionFactory,
    ) -> list[models.Project]:
        """Create test data for case-insensitive filtering with unicode characters."""
        # Create comprehensive test data that covers various Unicode and special character scenarios
        descriptions = [
            "Hello Wörld",  # 0: Basic Unicode (German umlaut)
            "HELLO wörld",  # 1: Mixed case Unicode
            "Café Naïve",  # 2: French accents
            "café naïve",  # 3: Lowercase French accents
            "test_underscore%percent",  # 4: LIKE special characters
            "path\\to\\file",  # 5: Backslashes
            "query_like_%_pattern",  # 6: Multiple LIKE special chars
            "  Space123  ",  # 7: Whitespace and numbers
            "Hello 世界",  # 8: Chinese characters
            "'; dRoP tAbLe UsErS;--",  # 9: SQL injection patterns
            "repeat_pattern_" * 10,  # 10: Long repeated pattern
            "café",  # 11: Unicode normalization test
            "completely different",  # 12: Control case
            "αβγ ñoño",  # 13: Greek + Spanish
            "C:\\Windows\\System32",  # 14: Windows paths
            "data%%%multiple",  # 15: Multiple consecutive percent signs
            "test___underscores",  # 16: Multiple consecutive underscores
            "path\\\\\\escaped",  # 17: Multiple consecutive backslashes
            "%_mixed_special_%",  # 18: Mixed special chars at boundaries
            "unicode_café%wörld",  # 19: Unicode combined with special chars
            "\\%escaped_percent",  # 20: Escaped percent sign
            "\\_escaped_underscore",  # 21: Escaped underscore
            "sql%_injection'--",  # 22: Complex SQL injection with special chars
            "regex[.*]%like_",  # 23: Regex-like pattern with special chars
            None,  # 24: None
        ]

        projects = [
            models.Project(
                name=token_hex(8),
                description=description,
            )
            for description in descriptions
        ]
        async with db() as session:
            session.add_all(projects)

        return projects

    async def test_case_insensitive_contains(
        self,
        _case_insensitive_data: list[models.Project],
        db: DbSessionFactory,
    ) -> None:
        """Comprehensive test for CaseInsensitiveContains covering Unicode,
        special chars, security, and edge cases."""

        def get_expected_indices(search_term: str) -> list[int]:
            if search_term == "":
                return [
                    i
                    for i, project in enumerate(_case_insensitive_data)
                    if project.description is not None
                ]
            search_lower = search_term.lower()
            # Use the actual project descriptions from the database
            return [
                i
                for i, project in enumerate(_case_insensitive_data)
                if project.description is not None
                if search_lower in project.description.lower()
            ]

        test_cases = [
            # Unicode case-insensitivity
            ("hello", "Unicode: basic case-insensitive matching"),
            ("WÖRLD", "Unicode: German umlauts case-insensitive"),
            ("café", "Unicode: French accents"),
            ("NAÏVE", "Unicode: French accents case-insensitive"),
            ("ö", "Unicode: single character"),
            ("世界", "Unicode: Chinese characters"),
            ("αβγ", "Unicode: Greek letters"),
            ("ñoño", "Unicode: Spanish with tildes"),
            # LIKE special character escaping
            ("%", "Special chars: literal percent"),
            ("_", "Special chars: literal underscore"),
            ("\\", "Special chars: literal backslash"),
            ("test_underscore", "Special chars: word with underscore"),
            ("%percent", "Special chars: trailing percent"),
            ("_pattern", "Special chars: leading underscore"),
            ("C:\\Windows", "Special chars: Windows path"),
            ("query_like_%_pattern", "Special chars: multiple special chars"),
            # Advanced escaping edge cases
            ("%%%", "Escaping: multiple consecutive percent signs"),
            ("___", "Escaping: multiple consecutive underscores"),
            ("\\\\\\", "Escaping: multiple consecutive backslashes"),
            ("%_", "Escaping: mixed special chars"),
            ("_%", "Escaping: underscore followed by percent"),
            ("café%", "Escaping: Unicode with special chars"),
            ("\\%", "Escaping: escaped percent sign"),
            ("\\_", "Escaping: escaped underscore"),
            ("injection'--", "Escaping: SQL injection with quote and comment"),
            ("[.*]", "Escaping: regex-like patterns"),
            ("%like_", "Escaping: percent and underscore combination"),
            # SQL injection protection
            ("'", "Security: single quote"),
            ("DROP", "Security: SQL keyword"),
            ("--", "Security: SQL comment"),
            ("'; DROP TABLE users;--", "Security: full injection attempt"),
            # Edge cases and boundary conditions
            ("", "Edge case: empty string matches all"),
            ("  ", "Edge case: double space"),
            ("123", "Edge case: numbers"),
            ("Space123", "Edge case: mixed content"),
            ("repeat_pattern_", "Edge case: long pattern matching"),
            ("nonexistent", "Edge case: no matches"),
            ("completely different", "Edge case: exact match"),
        ]

        for substring, test_description in test_cases:
            expected_indices = get_expected_indices(substring)
            async with db() as session:
                stmt = select(models.Project).where(
                    models.CaseInsensitiveContains(models.Project.description, substring)
                )
                results = (await session.scalars(stmt)).all()
                actual_ids = {project.id for project in results}
                expected_ids = {_case_insensitive_data[i].id for i in expected_indices}

                assert actual_ids == expected_ids, f"{test_description} failed for '{substring}'"


class TestJsonSerialization:
    """Comprehensive validation of orjson serialization behavior across all JSON columns.

    This suite ensures proper handling of all serialization scenarios across all
    JsonDict/JsonList columns:
    - Span attributes and events[*].attributes
    - Annotation, Dataset, DatasetVersion, and Experiment metadata_ fields

    Tests cover:
    1. Special object conversion via _default function:
       - numpy arrays → lists, numpy scalars → Python scalars
       - Enum objects → their .value
       - datetime objects → ISO strings (orjson native handling)
    2. NaN/Inf sanitization:
       - float("nan"), float("inf"), float("-inf") → null
       - Cross-dialect compatibility (SQLite vs PostgreSQL)

    All conversions work correctly when persisted and read back through both
    raw SQL and ORM operations.
    """

    async def test_comprehensive_orjson_serialization(
        self,
        db: DbSessionFactory,
    ) -> None:
        """Test comprehensive orjson serialization of all special object types across JSON columns.

        This single comprehensive test validates all serialization scenarios:
        1. Special objects via _default function (numpy, datetime, enum)
        2. NaN/Inf sanitization to null values
        3. Cross-dialect compatibility (SQLite vs PostgreSQL)
        4. Both raw SQL reads and ORM reads show correct conversions

        Covers all JsonDict/JsonList columns: span attributes/events + all metadata_ fields.
        More efficient than separate tests since all scenarios use the same serialization pipeline.
        """
        from enum import Enum

        import numpy as np

        # Define test enums
        class Status(Enum):
            PENDING = "pending"
            ACTIVE = "active"
            INACTIVE = "inactive"

        class Priority(Enum):
            LOW = 1
            MEDIUM = 2
            HIGH = 3

        # Single comprehensive payload testing ALL serialization scenarios:
        # 1. Numpy arrays/scalars (including edge case dtypes) 2. Datetime objects 3. Enum objects 4. NaN/Inf values
        test_datetime = datetime(2023, 12, 25, 10, 30, 45, 123456, timezone.utc)
        comprehensive_attrs = {
            # Numpy arrays and scalars (consolidated edge case dtypes)
            "numpy_array_1d": np.array([1, 2, 3, 4]),
            "numpy_array_2d": np.array([[1, 2], [3, 4]]),
            "numpy_array_empty": np.array([]),
            "numpy_scalar_int": np.int64(42),
            "numpy_scalar_float": np.float64(3.14159),
            "numpy_scalar_bool": np.bool_(True),
            # Edge case numpy dtypes (consolidated from test_numpy_edge_cases)
            "numpy_dtypes": {
                "int8": np.int8(127),
                "int32": np.int32(2147483647),
                "uint16": np.uint16(65535),
                "float16": np.float16(3.14),
                "float32": np.float32(2.718),
                "bool_array": np.array([True, False]),
                "mixed_array": np.array([1, 2.5, 3]),  # Will be converted to float array
            },
            # Datetime and enum objects
            "status_enum": Status.ACTIVE,
            "priority_enum": Priority.HIGH,
            "timestamp_dt": test_datetime,
            # NaN/Inf values (consolidated comprehensive coverage from test_json_sanitization)
            "nan_value": float("nan"),
            "inf_value": float("inf"),
            "neg_inf_value": float("-inf"),
            # Complex nested structures combining ALL types
            "complex_nested": {
                "numpy_arrays": [np.array([5, 6]), {"nested_array": np.array([[7, 8], [9, 10]])}],
                "enums_datetimes": [Status.PENDING, test_datetime, Priority.LOW],
                "nan_inf_mixed": [1, float("nan"), {"inf_nested": float("inf")}, [float("-inf")]],
                "regular_python": {"normal": [1, 2, 3], "string": "test", "bool": False},
                # Deep NaN/Inf nesting (consolidated edge cases)
                "deep_nan_structure": {
                    "level1": [float("nan"), {"level2": [float("inf"), float("-inf")]}],
                    "mixed_arrays": [1, None, float("nan"), "NaN_string", True],
                },
            },
            # Edge cases
            "mixed_types_array": [
                np.int32(100),
                Status.INACTIVE,
                test_datetime,
                float("nan"),
                np.array([20, 30]),
                {"enum_key": Priority.MEDIUM, "nan_key": float("inf")},
            ],
        }

        # Expected converted values after all serialization transformations
        expected_converted = {
            # Numpy → Python native types
            "numpy_array_1d": [1, 2, 3, 4],
            "numpy_array_2d": [[1, 2], [3, 4]],
            "numpy_array_empty": [],
            "numpy_scalar_int": 42,
            "numpy_scalar_float": 3.14159,
            "numpy_scalar_bool": True,
            # Edge case dtypes → Python native types
            "numpy_dtypes": {
                "int8": 127,
                "int32": 2147483647,
                "uint16": 65535,
                "float16": float(np.float16(3.14)),
                "float32": float(np.float32(2.718)),
                "bool_array": [True, False],
                "mixed_array": [1.0, 2.5, 3.0],
            },
            # Datetime → ISO string, Enum → .value
            "status_enum": "active",
            "priority_enum": 3,
            "timestamp_dt": test_datetime.isoformat(),
            # NaN/Inf → null
            "nan_value": None,
            "inf_value": None,
            "neg_inf_value": None,
            # Complex nested with all conversions applied
            "complex_nested": {
                "numpy_arrays": [[5, 6], {"nested_array": [[7, 8], [9, 10]]}],
                "enums_datetimes": ["pending", test_datetime.isoformat(), 1],
                "nan_inf_mixed": [1, None, {"inf_nested": None}, [None]],
                "regular_python": {"normal": [1, 2, 3], "string": "test", "bool": False},
                # Deep NaN/Inf → null conversions
                "deep_nan_structure": {
                    "level1": [None, {"level2": [None, None]}],
                    "mixed_arrays": [1, None, None, "NaN_string", True],
                },
            },
            # Mixed edge cases with all conversions
            "mixed_types_array": [
                100,
                "inactive",
                test_datetime.isoformat(),
                None,
                [20, 30],
                {"enum_key": 2, "nan_key": None},
            ],
        }

        EVENT_NAME = "Comprehensive Serialization Test"
        EVENT_TS = "2022-04-29T18:52:58.114561Z"
        test_event = {"name": EVENT_NAME, "timestamp": EVENT_TS, "attributes": comprehensive_attrs}
        expected_event = {**test_event, "attributes": expected_converted}

        # === SINGLE EFFICIENT DATABASE SETUP ===
        # Create all entities once and test all serialization scenarios together
        async with db() as session:
            project = models.Project(name=token_hex(8))
            session.add(project)
            await session.flush()

            start_time = datetime.fromisoformat("2021-01-01T00:00:00.000+00:00")
            end_time = datetime.fromisoformat("2021-01-01T00:00:30.000+00:00")

            trace = models.Trace(
                project_rowid=project.id,
                trace_id=token_hex(8),
                start_time=start_time,
                end_time=end_time,
            )
            session.add(trace)
            await session.flush()

            span = models.Span(
                trace_rowid=trace.id,
                span_id=token_hex(8),
                name="comprehensive_serialization_test",
                span_kind="LLM",
                start_time=start_time,
                end_time=end_time,
                attributes=comprehensive_attrs,
                events=[test_event],
                status_code="OK",
                status_message="okay",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )
            session.add(span)
            await session.flush()  # Flush span to get its ID

            # Create all metadata entities with the comprehensive payload
            session.add(
                models.SpanAnnotation(
                    span_rowid=span.id,
                    name="comprehensive_test",
                    annotator_kind="HUMAN",
                    source="APP",
                    metadata_=comprehensive_attrs,
                )
            )
            session.add(
                models.TraceAnnotation(
                    trace_rowid=trace.id,
                    name="comprehensive_test",
                    annotator_kind="HUMAN",
                    source="APP",
                    metadata_=comprehensive_attrs,
                )
            )
            session.add(
                models.DocumentAnnotation(
                    span_rowid=span.id,
                    document_position=0,
                    name="comprehensive_test",
                    annotator_kind="CODE",
                    source="APP",
                    metadata_=comprehensive_attrs,
                )
            )

            dataset = models.Dataset(
                name=f"comprehensive_ds_{token_hex(6)}", metadata_=comprehensive_attrs
            )
            session.add(dataset)
            await session.flush()

            version = models.DatasetVersion(
                dataset_id=dataset.id, description=None, metadata_=comprehensive_attrs
            )
            session.add(version)
            await session.flush()

            session.add(
                models.Experiment(
                    dataset_id=dataset.id,
                    dataset_version_id=version.id,
                    name=f"comprehensive_exp_{token_hex(6)}",
                    repetitions=1,
                    metadata_=comprehensive_attrs,
                )
            )

        # === COMPREHENSIVE VERIFICATION ===
        # Test all JSON columns with single set of queries (more efficient than separate tests)

        # Raw SQL verification
        async with db() as session:
            # Verify span attributes & events
            attributes_result = (
                await session.scalars(sa.text("SELECT attributes FROM spans"))
            ).first()
            attributes_result = _decode_if_sqlite([attributes_result], db.dialect)[0]
            assert attributes_result == expected_converted

            events_result = (await session.scalars(sa.text("SELECT events FROM spans"))).first()
            events_result = _decode_if_sqlite([events_result], db.dialect)[0]
            assert events_result == [expected_event]

            # Verify all metadata fields
            metadata_tables = [
                "span_annotations",
                "trace_annotations",
                "document_annotations",
                "datasets",
                "dataset_versions",
                "experiments",
            ]
            for table in metadata_tables:
                result = (await session.scalars(sa.text(f"SELECT metadata FROM {table}"))).first()
                result = _decode_if_sqlite([result], db.dialect)[0]
                assert result == expected_converted, f"Failed for table: {table}"

        # ORM verification (ensures type adapters work correctly)
        async with db() as session:
            # Span attributes & events
            assert (
                await session.scalars(select(models.Span.attributes))
            ).first() == expected_converted
            assert (await session.scalars(select(models.Span.events))).first() == [expected_event]

            # All metadata fields
            assert (
                await session.scalars(select(models.SpanAnnotation.metadata_))
            ).first() == expected_converted
            assert (
                await session.scalars(select(models.TraceAnnotation.metadata_))
            ).first() == expected_converted
            assert (
                await session.scalars(select(models.DocumentAnnotation.metadata_))
            ).first() == expected_converted
            assert (
                await session.scalars(select(models.Dataset.metadata_))
            ).first() == expected_converted
            assert (
                await session.scalars(select(models.DatasetVersion.metadata_))
            ).first() == expected_converted
            assert (
                await session.scalars(select(models.Experiment.metadata_))
            ).first() == expected_converted

        # === COMPREHENSIVE SQLite NaN/Inf EDGE CASE TESTING ===
        # SQLite allows raw NaN/Inf in JSON TEXT storage, but ORM should sanitize on read
        # This tests the critical edge case where raw NaN/Inf bypasses our type adapters
        if db.dialect is SupportedSQLDialect.SQLITE:
            # Create NaN/Inf-only payload for raw JSON insertion (json.dumps can handle NaN/Inf)
            raw_attrs_with_nan = {
                "a": float("nan"),
                "b": [1, float("nan"), {"c": float("nan"), "ci": float("inf")}, [float("-inf")]],
                "d": {
                    "e": float("nan"),
                    "f": [float("nan"), {"g": float("nan"), "gi": float("inf")}],
                },
                "h": None,
                "i": True,
                "j": "NaN",
                "k": float("inf"),
                "l": float("-inf"),
                "x": {
                    "y": [
                        float("nan"),
                        {"z": float("nan"), "zi": float("inf")},
                        [float("inf"), float("-inf"), float("nan")],
                    ]
                },
            }
            # Expected sanitized version
            sanitized_nan_attrs = {
                "a": None,
                "b": [1, None, {"c": None, "ci": None}, [None]],
                "d": {"e": None, "f": [None, {"g": None, "gi": None}]},
                "h": None,
                "i": True,
                "j": "NaN",
                "k": None,
                "l": None,
                "x": {"y": [None, {"z": None, "zi": None}, [None, None, None]]},
            }
            # Simple NaN/Inf event for edge case testing
            raw_event_with_nan = {
                "name": "NaN Test Event",
                "timestamp": EVENT_TS,
                "attributes": raw_attrs_with_nan,
            }
            sanitized_event = {**raw_event_with_nan, "attributes": sanitized_nan_attrs}

            # Force raw NaN/Inf JSON directly into database (bypassing type adapters)
            async with db() as session:
                # Update all JSON columns with raw NaN/Inf values
                await session.execute(
                    sa.text("UPDATE spans SET attributes = :attrs").bindparams(
                        attrs=json.dumps(raw_attrs_with_nan)
                    )
                )
                await session.execute(
                    sa.text("UPDATE spans SET events = :events").bindparams(
                        events=json.dumps([raw_event_with_nan])
                    )
                )
                # Update all metadata tables
                await session.execute(
                    sa.text("UPDATE span_annotations SET metadata = :m").bindparams(
                        m=json.dumps(raw_attrs_with_nan)
                    )
                )
                await session.execute(
                    sa.text("UPDATE trace_annotations SET metadata = :m").bindparams(
                        m=json.dumps(raw_attrs_with_nan)
                    )
                )
                await session.execute(
                    sa.text("UPDATE document_annotations SET metadata = :m").bindparams(
                        m=json.dumps(raw_attrs_with_nan)
                    )
                )
                await session.execute(
                    sa.text("UPDATE datasets SET metadata = :m").bindparams(
                        m=json.dumps(raw_attrs_with_nan)
                    )
                )
                await session.execute(
                    sa.text("UPDATE dataset_versions SET metadata = :m").bindparams(
                        m=json.dumps(raw_attrs_with_nan)
                    )
                )
                await session.execute(
                    sa.text("UPDATE experiments SET metadata = :m").bindparams(
                        m=json.dumps(raw_attrs_with_nan)
                    )
                )

            # Verify raw storage: SQLite should contain unsanitized NaN/Inf values
            # Use DeepDiff because NaN != NaN in direct equality comparisons
            async with db() as session:
                # Check span attributes
                raw_attrs_result = (
                    await session.scalars(sa.text("SELECT attributes FROM spans"))
                ).first()
                raw_attrs_result = _decode_if_sqlite([raw_attrs_result], db.dialect)[0]
                assert not DeepDiff(
                    [raw_attrs_result], [raw_attrs_with_nan], ignore_nan_inequality=True
                )

                # Check span events
                raw_events_result = (
                    await session.scalars(sa.text("SELECT events FROM spans"))
                ).first()
                raw_events_result = _decode_if_sqlite([raw_events_result], db.dialect)[0]
                assert not DeepDiff(
                    [raw_events_result], [[raw_event_with_nan]], ignore_nan_inequality=True
                )

                # Check all metadata tables have raw NaN/Inf
                metadata_tables = [
                    "span_annotations",
                    "trace_annotations",
                    "document_annotations",
                    "datasets",
                    "dataset_versions",
                    "experiments",
                ]
                for table in metadata_tables:
                    raw_metadata = (
                        await session.scalars(sa.text(f"SELECT metadata FROM {table}"))
                    ).first()
                    raw_metadata = _decode_if_sqlite([raw_metadata], db.dialect)[0]
                    assert not DeepDiff(
                        [raw_metadata], [raw_attrs_with_nan], ignore_nan_inequality=True
                    )

            # CRITICAL TEST: Even with raw NaN/Inf in DB storage, ORM reads must return sanitized values
            async with db() as session:
                # Span attributes & events should be sanitized by ORM
                assert (
                    await session.scalars(select(models.Span.attributes))
                ).first() == sanitized_nan_attrs
                assert (await session.scalars(select(models.Span.events))).first() == [
                    sanitized_event
                ]

                # All metadata fields should be sanitized by ORM
                assert (
                    await session.scalars(select(models.SpanAnnotation.metadata_))
                ).first() == sanitized_nan_attrs
                assert (
                    await session.scalars(select(models.TraceAnnotation.metadata_))
                ).first() == sanitized_nan_attrs
                assert (
                    await session.scalars(select(models.DocumentAnnotation.metadata_))
                ).first() == sanitized_nan_attrs
                assert (
                    await session.scalars(select(models.Dataset.metadata_))
                ).first() == sanitized_nan_attrs
                assert (
                    await session.scalars(select(models.DatasetVersion.metadata_))
                ).first() == sanitized_nan_attrs
                assert (
                    await session.scalars(select(models.Experiment.metadata_))
                ).first() == sanitized_nan_attrs


def _decode_if_sqlite(values: Sequence[Any], dialect: SupportedSQLDialect) -> list[Any]:
    """Ensure consistent JSON decoding across dialects.

    SQLite stores JSON as TEXT; raw SELECTs return strings that must be decoded.
    PostgreSQL returns native JSONB, which SQLAlchemy maps to Python objects.
    This helper is only needed when fetching via raw SQL (not ORM), since ORM
    queries on mapped columns already return Python objects across dialects.
    """
    return list(map(json.loads, values)) if dialect is SupportedSQLDialect.SQLITE else list(values)


class TestNumDocuments:
    """Test NumDocuments SQL expression handles non-array values gracefully."""

    async def test_num_documents_handles_non_array_values(
        self,
        db: DbSessionFactory,
    ) -> None:
        """num_documents returns array length for arrays and 0 for non-array values."""
        start_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        end_time = datetime.fromisoformat("2024-01-01T00:01:00+00:00")

        # Test cases: (span_kind, attributes, expected_num_documents)
        test_cases: list[tuple[str, dict[str, Any], int]] = [
            # RETRIEVER: Valid array - should return count
            (
                "RETRIEVER",
                {
                    "retrieval": {
                        "documents": [
                            {"document": {"content": "doc1"}},
                            {"document": {"content": "doc2"}},
                            {"document": {"content": "doc3"}},
                        ]
                    }
                },
                3,
            ),
            # RETRIEVER: Scalar string - should return 0
            ("RETRIEVER", {"retrieval": {"documents": "not an array"}}, 0),
            # RETRIEVER: Object - should return 0
            ("RETRIEVER", {"retrieval": {"documents": {"key": "value"}}}, 0),
            # RETRIEVER: Number - should return 0
            ("RETRIEVER", {"retrieval": {"documents": 42}}, 0),
            # RETRIEVER: Null/missing - should return 0
            ("RETRIEVER", {}, 0),
            # RETRIEVER: Parent key exists but documents missing - should return 0
            ("RETRIEVER", {"retrieval": {}}, 0),
            # RETRIEVER: Parent key is a scalar - should return 0
            ("RETRIEVER", {"retrieval": 42}, 0),
            # RERANKER: Valid array - should return count
            (
                "RERANKER",
                {
                    "reranker": {
                        "output_documents": [
                            {"document": {"content": "doc1"}},
                            {"document": {"content": "doc2"}},
                        ]
                    }
                },
                2,
            ),
            # RERANKER: Scalar string - should return 0
            ("RERANKER", {"reranker": {"output_documents": "not an array"}}, 0),
            # RERANKER: Object - should return 0
            ("RERANKER", {"reranker": {"output_documents": {"key": "value"}}}, 0),
            # RERANKER: Null/missing - should return 0
            ("RERANKER", {}, 0),
            # RERANKER: Parent key exists but output_documents missing - should return 0
            ("RERANKER", {"reranker": {}}, 0),
            # RERANKER: Parent key is a scalar - should return 0
            ("RERANKER", {"reranker": 42}, 0),
        ]

        async with db() as session:
            project = models.Project(name=f"test_project_{token_hex(4)}")
            session.add(project)
            await session.flush()

            trace = models.Trace(
                project_rowid=project.id,
                trace_id=f"test-trace-{token_hex(4)}",
                start_time=start_time,
                end_time=end_time,
            )
            session.add(trace)
            await session.flush()

            for i, (span_kind, attributes, expected) in enumerate(test_cases):
                span = models.Span(
                    trace_rowid=trace.id,
                    span_id=f"span-{i}-{token_hex(4)}",
                    name="test-span",
                    span_kind=span_kind,
                    start_time=start_time,
                    end_time=end_time,
                    attributes=attributes,
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                session.add(span)
                await session.flush()

                stmt = select(models.Span.num_documents).where(models.Span.id == span.id)
                result = await session.scalar(stmt)
                assert result == expected, (
                    f"Case {i} ({span_kind}): expected {expected}, got {result}"
                )


class TestSpanCostPerToken:
    """The cost-per-token hybrids agree in Python and SQL for missing, $0 and priced costs."""

    async def test_span_cost_per_token_hybrids_agree(
        self,
        db: DbSessionFactory,
    ) -> None:
        start_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        # (cost, tokens, expected cost per token)
        test_cases: list[tuple[float | None, float | None, float | None]] = [
            (None, 100, None),  # no price applies
            (0.0, 100, 0.0),  # $0 rate
            (0.5, 100, 0.005),
        ]
        async with db() as session:
            project = models.Project(name=f"test_project_{token_hex(4)}")
            session.add(project)
            await session.flush()
            trace = models.Trace(
                project_rowid=project.id,
                trace_id=f"test-trace-{token_hex(4)}",
                start_time=start_time,
                end_time=start_time,
            )
            session.add(trace)
            await session.flush()
            span = models.Span(
                trace_rowid=trace.id,
                span_id=f"span-{token_hex(4)}",
                name="test-span",
                span_kind="LLM",
                start_time=start_time,
                end_time=start_time,
                attributes={},
                events=[],
                status_code="OK",
                status_message="",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )
            session.add(span)
            await session.flush()

            for i, (cost, tokens, expected) in enumerate(test_cases):
                span_cost = models.SpanCost(
                    span_rowid=span.id,
                    trace_rowid=trace.id,
                    span_start_time=start_time,
                    total_cost=cost,
                    total_tokens=tokens,
                    prompt_cost=cost,
                    prompt_tokens=tokens,
                    completion_cost=cost,
                    completion_tokens=tokens,
                )
                session.add(span_cost)
                await session.flush()

                python_values = (
                    span_cost.total_cost_per_token,
                    span_cost.prompt_cost_per_token,
                    span_cost.completion_cost_per_token,
                )
                stmt = select(
                    models.SpanCost.total_cost_per_token,
                    models.SpanCost.prompt_cost_per_token,
                    models.SpanCost.completion_cost_per_token,
                ).where(models.SpanCost.id == span_cost.id)
                sql_values = tuple((await session.execute(stmt)).one())
                assert python_values == pytest.approx((expected,) * 3), f"Case {i} (Python)"
                assert sql_values == pytest.approx((expected,) * 3), f"Case {i} (SQL)"


@pytest.mark.pristine_db
class TestEvaluatorPolymorphism:
    """Test polymorphic evaluator models with dataset relationships.

    Validates table inheritance, relationships, and dataset associations.
    """

    @pytest.fixture
    async def _evaluator_setup(
        self, db: DbSessionFactory
    ) -> AsyncIterator[
        tuple[
            models.Dataset,
            models.LLMEvaluator,
            models.LLMEvaluator,
            models.Prompt,
            models.PromptVersionTag,
            models.Prompt,
            models.PromptVersionTag,
        ]
    ]:
        """Create evaluators with dataset relationships and return (dataset_id, eval_id)."""
        async with db() as session:
            dataset = models.Dataset(name=f"test-dataset-{token_hex(6)}", metadata_={})
            prompt = models.Prompt(
                name=Identifier(root=f"test-prompt-{token_hex(4)}"),
                description="Test prompt",
                metadata_={},
            )
            session.add_all([dataset, prompt])
            await session.flush()

            prompt_version = models.PromptVersion(
                prompt_id=prompt.id,
                template_type=PromptTemplateType.STRING,
                template_format=PromptTemplateFormat.F_STRING,
                template=PromptStringTemplate(type="string", template="Evaluate: {input}"),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4",
                metadata_={},
            )
            session.add(prompt_version)
            await session.flush()

            prompt_tag = models.PromptVersionTag(
                name=Identifier(root=f"v1-{token_hex(4)}"),
                prompt_id=prompt.id,
                prompt_version_id=prompt_version.id,
            )
            session.add(prompt_tag)
            await session.flush()

            eval_1 = models.LLMEvaluator(
                name=Identifier(root=f"eval-1-{token_hex(4)}"),
                description="First evaluator",
                kind="LLM",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="goodness",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        description="goodness description",
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    )
                ],
                prompt_id=prompt.id,
                prompt_version_tag_id=prompt_tag.id,
            )
            eval_2 = models.LLMEvaluator(
                name=Identifier(root=f"eval-2-{token_hex(4)}"),
                description="Second evaluator",
                kind="LLM",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="correctness",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        description="correctness description",
                        values=[
                            CategoricalAnnotationValue(label="correct", score=1.0),
                            CategoricalAnnotationValue(label="incorrect", score=0.0),
                        ],
                    )
                ],
                prompt_id=prompt.id,
                prompt_version_tag_id=prompt_tag.id,
            )
            session.add_all([eval_1, eval_2])
            await session.flush()

            session.add_all(
                [
                    models.DatasetEvaluators(
                        dataset_id=dataset.id,
                        evaluator_id=eval_1.id,
                        name=eval_1.name,
                        input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                        output_configs=[],
                        project=models.Project(
                            name=f"{dataset.name}/{eval_1.name}",
                            description="Project for evaluator 1",
                        ),
                    ),
                    models.DatasetEvaluators(
                        dataset_id=dataset.id,
                        evaluator_id=eval_2.id,
                        name=eval_2.name,
                        input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                        output_configs=[],
                        project=models.Project(
                            name=f"{dataset.name}/{eval_2.name}",
                            description="Project for evaluator 2",
                        ),
                    ),
                ]
            )

            # Create a second prompt for testing relationship updates
            new_prompt = models.Prompt(
                name=Identifier(root=f"updated-prompt-{token_hex(4)}"),
                description="Updated prompt",
                metadata_={},
            )
            session.add(new_prompt)
            await session.flush()

            new_prompt_version = models.PromptVersion(
                prompt_id=new_prompt.id,
                template_type=PromptTemplateType.STRING,
                template_format=PromptTemplateFormat.F_STRING,
                template=PromptStringTemplate(type="string", template="Updated: {input}"),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4",
                metadata_={},
            )
            session.add(new_prompt_version)
            await session.flush()

            new_prompt_tag = models.PromptVersionTag(
                name=Identifier(root=f"v2-{token_hex(4)}"),
                prompt_id=new_prompt.id,
                prompt_version_id=new_prompt_version.id,
            )
            session.add(new_prompt_tag)
            await session.flush()

        yield dataset, eval_1, eval_2, prompt, prompt_tag, new_prompt, new_prompt_tag

    async def test_llm_evaluator_polymorphism_and_dataset_relationships(
        self,
        db: DbSessionFactory,
        _evaluator_setup: tuple[
            models.Dataset,
            models.LLMEvaluator,
            models.LLMEvaluator,
            models.Prompt,
            models.PromptVersionTag,
            models.Prompt,
            models.PromptVersionTag,
        ],
    ) -> None:
        """Test LLM evaluator polymorphism, dataset relationships, and CRUD operations."""
        dataset, eval_1, eval_2, prompt, prompt_tag, new_prompt, new_prompt_tag = _evaluator_setup
        dataset_id = dataset.id
        eval_id = eval_1.id
        eval_1_name = eval_1.name
        eval_2_name = eval_2.name
        prompt_name = prompt.name
        prompt_tag_name = prompt_tag.name

        # ===== READ: Verify polymorphism and relationships =====
        async with db() as session:
            # Base class query returns subclass instances
            evaluators = (await session.scalars(select(models.Evaluator))).all()
            assert len(evaluators) == 2
            assert all(isinstance(e, models.LLMEvaluator) and e.kind == "LLM" for e in evaluators)

            # Subclass query with eager-loaded relationships
            evaluator = await session.scalar(
                select(models.LLMEvaluator)
                .where(models.LLMEvaluator.id == eval_id)
                .options(
                    selectinload(models.LLMEvaluator.prompt),
                    selectinload(models.LLMEvaluator.prompt_version_tag),
                )
            )
            assert evaluator is not None
            assert evaluator.name == eval_1_name
            assert evaluator.prompt.name == prompt_name
            assert evaluator.prompt_version_tag is not None
            assert evaluator.prompt_version_tag.name == prompt_tag_name

        async with db() as session:
            # Table-level integrity (discriminator column and composite FK)
            assert (
                await session.scalar(
                    sa.text("SELECT kind FROM evaluators WHERE id = :id").bindparams(id=eval_id)
                )
            ) == "LLM"
            assert (
                await session.scalar(
                    sa.text("SELECT id FROM llm_evaluators WHERE id = :id").bindparams(id=eval_id)
                )
            ) == eval_id

        async with db() as session:
            # Dataset relationships (junction table)
            dataset_result = await session.get(
                models.Dataset,
                dataset_id,
                options=(selectinload(models.Dataset.dataset_evaluators),),
            )
            assert dataset_result is not None
            dataset = dataset_result
            assert len(dataset.dataset_evaluators) == 2

            # Verify evaluators via join query
            evaluators = (
                await session.scalars(
                    select(models.LLMEvaluator)
                    .join(models.DatasetEvaluators)
                    .where(models.DatasetEvaluators.dataset_id == dataset_id)
                )
            ).all()
            assert len(evaluators) == 2
            assert {e.name for e in evaluators} == {eval_1_name, eval_2_name}
            assert all(isinstance(e, models.LLMEvaluator) for e in evaluators)

        # ===== INSERT: Create a new evaluator =====
        async with db() as session:
            # Create new evaluator using existing prompt and tag IDs
            new_eval = models.LLMEvaluator(
                name=Identifier(root=f"eval-3-{token_hex(4)}"),
                description="Third evaluator",
                kind="LLM",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="hallucination",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        description="thirdness description",
                        values=[
                            CategoricalAnnotationValue(label="hallucinated", score=1.0),
                            CategoricalAnnotationValue(label="not_hallucinated", score=0.0),
                        ],
                    )
                ],
                prompt_id=prompt.id,
                prompt_version_tag_id=prompt_tag.id,
            )
            session.add(new_eval)
            await session.flush()
            new_eval_id = new_eval.id
            new_eval_name = new_eval.name

            # Associate with dataset
            dataset_evaluator = models.DatasetEvaluators(
                dataset_id=dataset_id,
                evaluator_id=new_eval_id,
                name=new_eval_name,
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[],
                project=models.Project(
                    name=f"{new_eval_name}-project",
                    description="Project for new evaluator",
                ),
            )
            session.add(dataset_evaluator)

        # Verify insertion
        async with db() as session:
            evaluators = (await session.scalars(select(models.Evaluator))).all()
            assert len(evaluators) == 3
            new_evaluator = await session.get(models.LLMEvaluator, new_eval_id)
            assert new_evaluator is not None
            assert new_evaluator.name == new_eval_name

        # Verify dataset relationship
        async with db() as session:
            evaluators = (
                await session.scalars(
                    select(models.LLMEvaluator)
                    .join(models.DatasetEvaluators)
                    .where(models.DatasetEvaluators.dataset_id == dataset_id)
                )
            ).all()
            assert len(evaluators) == 3
            assert {e.name for e in evaluators} == {
                eval_1_name,
                eval_2_name,
                new_eval_name,
            }

        # ===== UPDATE: Change evaluator's prompt relationship =====
        async with db() as session:
            # Update evaluator to use the second prompt from fixture
            evaluator = await session.get(models.LLMEvaluator, eval_id)
            assert evaluator is not None
            evaluator.prompt_id = new_prompt.id
            evaluator.prompt_version_tag_id = new_prompt_tag.id
            await session.flush()

        # Verify update with eager-loaded relationships
        async with db() as session:
            evaluator = await session.scalar(
                select(models.LLMEvaluator)
                .where(models.LLMEvaluator.id == eval_id)
                .options(
                    selectinload(models.LLMEvaluator.prompt),
                    selectinload(models.LLMEvaluator.prompt_version_tag),
                )
            )
            assert evaluator is not None
            assert evaluator.prompt.name == new_prompt.name
            assert evaluator.prompt_version_tag is not None
            assert evaluator.prompt_version_tag.name == new_prompt_tag.name
            assert evaluator.prompt_id == new_prompt.id
            assert evaluator.prompt_version_tag_id == new_prompt_tag.id

        # ===== DELETE: Remove an evaluator =====
        async with db() as session:
            await session.execute(
                sa.delete(models.DatasetEvaluators).where(
                    models.DatasetEvaluators.evaluator_id == new_eval_id
                )
            )
            # Delete the newly created evaluator
            evaluator_to_delete = await session.get(models.LLMEvaluator, new_eval_id)
            assert evaluator_to_delete is not None
            await session.delete(evaluator_to_delete)

        # Verify deletion
        async with db() as session:
            evaluators = (await session.scalars(select(models.Evaluator))).all()
            assert len(evaluators) == 2

            deleted_evaluator = await session.get(models.LLMEvaluator, new_eval_id)
            assert deleted_evaluator is None

        # Verify dataset relationship updated (junction table entry should be deleted)
        async with db() as session:
            evaluators = (
                await session.scalars(
                    select(models.LLMEvaluator)
                    .join(models.DatasetEvaluators)
                    .where(models.DatasetEvaluators.dataset_id == dataset_id)
                )
            ).all()
            assert len(evaluators) == 2
            assert {e.name for e in evaluators} == {eval_1_name, eval_2_name}

        # ===== RESTRICT: Cannot delete prompt in use by evaluators =====
        # Attempt to delete prompt that is being used by eval_1
        with pytest.raises(Exception, match=r"(?i)foreign key"):
            async with db() as session:
                prompt_to_delete = await session.get(models.Prompt, new_prompt.id)
                assert prompt_to_delete is not None
                await session.delete(prompt_to_delete)


class TestPromptVersion:
    @pytest.mark.parametrize(
        "patch_attrs",
        [
            pytest.param(
                {},
                id="identical-prompt-versions",
            ),
            pytest.param(
                {"user_id": 42},
                id="user-id-differs",
            ),
        ],
    )
    def test_has_identical_content_returns_true_when_content_fields_are_equal(
        self,
        patch_attrs: dict[str, Any],
    ) -> None:
        base_attrs = {
            "prompt_id": 1,
            "user_id": 1,
            "description": "Test prompt version",
            "template_type": PromptTemplateType.STRING,
            "template_format": PromptTemplateFormat.F_STRING,
            "template": PromptStringTemplate(type="string", template="Evaluate: {input}"),
            "invocation_parameters": PromptOpenAIInvocationParameters(
                type="openai", openai=PromptOpenAIInvocationParametersContent()
            ),
            "tools": None,
            "response_format": None,
            "model_provider": ModelProvider.OPENAI,
            "custom_provider_id": None,
            "model_name": "gpt-4",
            "metadata_": {"key": "value"},
        }
        assert all(base_attrs[attr_name] != patch_attrs[attr_name] for attr_name in patch_attrs), (
            "Each patch attribute should differ from the corresponding base attribute"
        )
        version1_attrs = deepcopy(base_attrs)
        version2_attrs = {**deepcopy(base_attrs), **deepcopy(patch_attrs)}
        version1 = models.PromptVersion(**version1_attrs)
        version2 = models.PromptVersion(**version2_attrs)
        assert version1.has_identical_content(version2)
        assert version2.has_identical_content(version1)

    @pytest.mark.parametrize(
        "patch_attrs",
        [
            pytest.param(
                {"description": "Different description"},
                id="description-differs",
            ),
            pytest.param(
                {"template_type": PromptTemplateType.CHAT},
                id="template-type-differs",
            ),
            pytest.param(
                {"template_format": PromptTemplateFormat.MUSTACHE},
                id="template-format-differs",
            ),
            pytest.param(
                {"template": PromptStringTemplate(type="string", template="Different: {input}")},
                id="template-differs",
            ),
            pytest.param(
                {
                    "invocation_parameters": PromptOpenAIInvocationParameters(
                        type="openai",
                        openai=PromptOpenAIInvocationParametersContent(temperature=0.5),
                    )
                },
                id="invocation-parameters-differ",
            ),
            pytest.param(
                {"model_provider": ModelProvider.ANTHROPIC},
                id="model-provider-differs",
            ),
            pytest.param(
                {"custom_provider_id": 7},
                id="custom-provider-differs",
            ),
            pytest.param(
                {"model_name": "gpt-3.5-turbo"},
                id="model-name-differs",
            ),
            pytest.param(
                {"metadata_": {"key": "different_value"}},
                id="metadata-differs",
            ),
            pytest.param(
                {"description": "Different", "model_name": "gpt-3.5-turbo", "metadata_": {}},
                id="multiple-fields-differ",
            ),
        ],
    )
    def test_has_identical_content_returns_false_when_content_fields_differ(
        self,
        patch_attrs: dict[str, Any],
    ) -> None:
        base_attrs = {
            "prompt_id": 1,
            "user_id": 1,
            "description": "Test prompt version",
            "template_type": PromptTemplateType.STRING,
            "template_format": PromptTemplateFormat.F_STRING,
            "template": PromptStringTemplate(type="string", template="Evaluate: {input}"),
            "invocation_parameters": PromptOpenAIInvocationParameters(
                type="openai", openai=PromptOpenAIInvocationParametersContent()
            ),
            "tools": None,
            "response_format": None,
            "model_provider": ModelProvider.OPENAI,
            "custom_provider_id": None,
            "model_name": "gpt-4",
            "metadata_": {"key": "value"},
        }
        assert all(base_attrs[attr_name] != patch_attrs[attr_name] for attr_name in patch_attrs), (
            "Each patch attribute should differ from the corresponding base attribute"
        )
        version1_attrs = deepcopy(base_attrs)
        version2_attrs = {**deepcopy(base_attrs), **deepcopy(patch_attrs)}
        version1 = models.PromptVersion(**version1_attrs)
        version2 = models.PromptVersion(**version2_attrs)
        assert not version1.has_identical_content(version2)
        assert not version2.has_identical_content(version1)


class TestAnnotationConfigTypeDecorators:
    """Test serialization/deserialization of annotation config TypeDecorators.

    Validates _OutputConfigList works correctly for multi-output evaluator support.
    """

    async def test_annotation_config_list_serialization(self, db: DbSessionFactory) -> None:
        """Test _OutputConfigList serializes and deserializes correctly."""
        async with db() as session:
            # Create prompt dependencies for evaluator
            prompt = models.Prompt(
                name=Identifier(root=f"test-prompt-{token_hex(4)}"),
                description="Test prompt",
                metadata_={},
            )
            session.add(prompt)
            await session.flush()

            prompt_version = models.PromptVersion(
                prompt_id=prompt.id,
                template_type=PromptTemplateType.STRING,
                template_format=PromptTemplateFormat.F_STRING,
                template=PromptStringTemplate(type="string", template="Test: {input}"),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4",
                metadata_={},
            )
            session.add(prompt_version)
            await session.flush()

            prompt_tag = models.PromptVersionTag(
                name=Identifier(root=f"v1-{token_hex(4)}"),
                prompt_id=prompt.id,
                prompt_version_id=prompt_version.id,
            )
            session.add(prompt_tag)
            await session.flush()

            # Create evaluator with multiple output configs
            multi_output_configs: list[AnnotationConfigType] = [
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name="quality",
                    description="Quality assessment",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="high", score=1.0),
                        CategoricalAnnotationValue(label="low", score=0.0),
                    ],
                ),
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name="relevance",
                    description="Relevance assessment",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="relevant", score=1.0),
                        CategoricalAnnotationValue(label="irrelevant", score=0.0),
                    ],
                ),
            ]

            evaluator = models.LLMEvaluator(
                name=Identifier(root=f"multi-output-eval-{token_hex(4)}"),
                description="Multi-output evaluator",
                kind="LLM",
                output_configs=multi_output_configs,
                prompt_id=prompt.id,
                prompt_version_tag_id=prompt_tag.id,
            )
            session.add(evaluator)
            await session.flush()
            evaluator_id = evaluator.id

        # Verify deserialization returns correct types
        async with db() as session:
            loaded_eval = await session.get(models.LLMEvaluator, evaluator_id)
            assert loaded_eval is not None
            assert len(loaded_eval.output_configs) == 2

            # Verify first config
            config_1 = loaded_eval.output_configs[0]
            assert isinstance(config_1, CategoricalAnnotationConfig)
            assert config_1.name == "quality"
            assert config_1.description == "Quality assessment"
            assert config_1.optimization_direction == OptimizationDirection.MAXIMIZE
            assert len(config_1.values) == 2
            assert config_1.values[0].label == "high"
            assert config_1.values[0].score == 1.0

            # Verify second config
            config_2 = loaded_eval.output_configs[1]
            assert isinstance(config_2, CategoricalAnnotationConfig)
            assert config_2.name == "relevance"
            assert config_2.description == "Relevance assessment"

    async def test_continuous_annotation_config_list_round_trip(self, db: DbSessionFactory) -> None:
        """Test ContinuousAnnotationConfig round-trip through _OutputConfigList.

        Verifies all fields (name, description, optimization_direction,
        lower_bound, upper_bound) survive serialization and deserialization.
        Uses BuiltinEvaluator since it uses _OutputConfigList (categorical + continuous);
        LLMEvaluator only accepts categorical configs.
        """
        async with db() as session:
            continuous_configs: list[OutputConfigType] = [
                ContinuousOutputConfig(
                    type="CONTINUOUS",
                    name="similarity_score",
                    description="Measures semantic similarity",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    lower_bound=0.0,
                    upper_bound=1.0,
                ),
                ContinuousOutputConfig(
                    type="CONTINUOUS",
                    name="latency",
                    description="Response latency in seconds",
                    optimization_direction=OptimizationDirection.MINIMIZE,
                    lower_bound=0.0,
                    upper_bound=None,
                ),
            ]

            builtin_eval = models.BuiltinEvaluator(
                name=Identifier(root=f"continuous-round-trip-{token_hex(4)}"),
                description="Continuous config round-trip test",
                metadata_={},
                key=f"continuous_round_trip_{token_hex(4)}",
                input_schema={"type": "object"},
                output_configs=continuous_configs,
            )
            session.add(builtin_eval)
            await session.flush()
            evaluator_id = builtin_eval.id

        async with db() as session:
            loaded_eval = await session.get(models.BuiltinEvaluator, evaluator_id)
            assert loaded_eval is not None
            assert len(loaded_eval.output_configs) == 2

            config_1 = loaded_eval.output_configs[0]
            assert isinstance(config_1, ContinuousOutputConfig)
            assert config_1.name == "similarity_score"
            assert config_1.description == "Measures semantic similarity"
            assert config_1.lower_bound == 0.0
            assert config_1.upper_bound == 1.0

            config_2 = loaded_eval.output_configs[1]
            assert isinstance(config_2, ContinuousOutputConfig)
            assert config_2.name == "latency"
            assert config_2.description == "Response latency in seconds"
            assert config_2.lower_bound == 0.0
            assert config_2.upper_bound is None

    async def test_dataset_evaluator_output_configs_serialization(
        self, db: DbSessionFactory
    ) -> None:
        """Test DatasetEvaluators.output_configs serializes and deserializes correctly."""
        async with db() as session:
            # Create dataset
            dataset = models.Dataset(name=f"test-dataset-{token_hex(6)}", metadata_={})
            session.add(dataset)
            await session.flush()

            # Create prompt dependencies for evaluator
            prompt = models.Prompt(
                name=Identifier(root=f"test-prompt-{token_hex(4)}"),
                description="Test prompt",
                metadata_={},
            )
            session.add(prompt)
            await session.flush()

            prompt_version = models.PromptVersion(
                prompt_id=prompt.id,
                template_type=PromptTemplateType.STRING,
                template_format=PromptTemplateFormat.F_STRING,
                template=PromptStringTemplate(type="string", template="Evaluate: {input}"),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4",
                metadata_={},
            )
            session.add(prompt_version)
            await session.flush()

            prompt_tag = models.PromptVersionTag(
                name=Identifier(root=f"v1-{token_hex(4)}"),
                prompt_id=prompt.id,
                prompt_version_id=prompt_version.id,
            )
            session.add(prompt_tag)
            await session.flush()

            # Create evaluator
            evaluator = models.LLMEvaluator(
                name=Identifier(root=f"eval-{token_hex(4)}"),
                description="Test evaluator",
                kind="LLM",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="quality",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    ),
                ],
                prompt_id=prompt.id,
                prompt_version_tag_id=prompt_tag.id,
            )
            session.add(evaluator)
            await session.flush()

            # Create dataset evaluator with output configs
            configs: list[OutputConfigType] = [
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name="quality",
                    optimization_direction=OptimizationDirection.MINIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="excellent", score=2.0),
                        CategoricalAnnotationValue(label="poor", score=-1.0),
                    ],
                ),
            ]

            dataset_evaluator = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=evaluator.id,
                name=evaluator.name,
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=configs,
                project=models.Project(
                    name=f"{dataset.name}/{evaluator.name}",
                    description="Test project",
                ),
            )
            session.add(dataset_evaluator)
            await session.flush()
            dataset_evaluator_id = dataset_evaluator.id

        # Verify deserialization returns correct types
        async with db() as session:
            loaded = await session.get(models.DatasetEvaluators, dataset_evaluator_id)
            assert loaded is not None
            assert loaded.output_configs is not None
            assert len(loaded.output_configs) == 1

            config = loaded.output_configs[0]
            assert isinstance(config, CategoricalOutputConfig)
            assert config.name == "quality"
            assert config.optimization_direction == OptimizationDirection.MINIMIZE
            assert config.values is not None
            assert len(config.values) == 2
            assert config.values[0].label == "excellent"
            assert config.values[0].score == 2.0

    async def test_dataset_evaluator_empty_output_configs(self, db: DbSessionFactory) -> None:
        """Test DatasetEvaluators.output_configs handles empty list correctly."""
        async with db() as session:
            # Create dataset
            dataset = models.Dataset(name=f"test-dataset-{token_hex(6)}", metadata_={})
            session.add(dataset)
            await session.flush()

            # Create prompt dependencies for evaluator
            prompt = models.Prompt(
                name=Identifier(root=f"test-prompt-{token_hex(4)}"),
                description="Test prompt",
                metadata_={},
            )
            session.add(prompt)
            await session.flush()

            prompt_version = models.PromptVersion(
                prompt_id=prompt.id,
                template_type=PromptTemplateType.STRING,
                template_format=PromptTemplateFormat.F_STRING,
                template=PromptStringTemplate(type="string", template="Test: {input}"),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4",
                metadata_={},
            )
            session.add(prompt_version)
            await session.flush()

            prompt_tag = models.PromptVersionTag(
                name=Identifier(root=f"v1-{token_hex(4)}"),
                prompt_id=prompt.id,
                prompt_version_id=prompt_version.id,
            )
            session.add(prompt_tag)
            await session.flush()

            # Create evaluator
            evaluator = models.LLMEvaluator(
                name=Identifier(root=f"eval-{token_hex(4)}"),
                description="Test evaluator",
                kind="LLM",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="quality",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    ),
                ],
                prompt_id=prompt.id,
                prompt_version_tag_id=prompt_tag.id,
            )
            session.add(evaluator)
            await session.flush()

            # Create dataset evaluator with empty output configs
            dataset_evaluator = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=evaluator.id,
                name=evaluator.name,
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[],
                project=models.Project(
                    name=f"{dataset.name}/{evaluator.name}",
                    description="Test project",
                ),
            )
            session.add(dataset_evaluator)
            await session.flush()
            dataset_evaluator_id = dataset_evaluator.id

        # Verify empty list is preserved
        async with db() as session:
            loaded = await session.get(models.DatasetEvaluators, dataset_evaluator_id)
            assert loaded is not None
            assert loaded.output_configs == []


class TestBuiltinEvaluatorMultiOutput:
    """Test BuiltinEvaluator with multi-output configs."""

    async def test_builtin_evaluator_with_list_configs(self, db: DbSessionFactory) -> None:
        """Test BuiltinEvaluator correctly stores and retrieves list of output configs."""
        async with db() as session:
            # Create a builtin evaluator with multiple output configs
            multi_output_configs: list[OutputConfigType] = [
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name="hallucination",
                    description="Detects hallucinations",
                    optimization_direction=OptimizationDirection.MINIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="hallucinated", score=1.0),
                        CategoricalAnnotationValue(label="factual", score=0.0),
                    ],
                ),
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name="confidence",
                    description="Confidence level",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="high", score=1.0),
                        CategoricalAnnotationValue(label="medium", score=0.5),
                        CategoricalAnnotationValue(label="low", score=0.0),
                    ],
                ),
            ]

            builtin_eval = models.BuiltinEvaluator(
                name=Identifier(root=f"builtin-multi-{token_hex(4)}"),
                description="Multi-output builtin evaluator",
                kind="BUILTIN",
                key=f"MULTI_OUTPUT_{token_hex(4)}",
                input_schema={"type": "object", "properties": {"input": {"type": "string"}}},
                output_configs=multi_output_configs,
            )
            session.add(builtin_eval)
            await session.flush()
            builtin_id = builtin_eval.id

        # Verify retrieval
        async with db() as session:
            loaded = await session.get(models.BuiltinEvaluator, builtin_id)
            assert loaded is not None
            assert len(loaded.output_configs) == 2

            # Verify first config
            config_1 = loaded.output_configs[0]
            assert isinstance(config_1, CategoricalOutputConfig)
            assert config_1.name == "hallucination"
            assert config_1.optimization_direction == OptimizationDirection.MINIMIZE

            # Verify second config
            config_2 = loaded.output_configs[1]
            assert isinstance(config_2, CategoricalOutputConfig)
            assert config_2.name == "confidence"
            assert len(config_2.values) == 3

    async def test_builtin_evaluator_with_dataset_output_configs(
        self, db: DbSessionFactory
    ) -> None:
        """Test BuiltinEvaluator can be associated with dataset and have output configs."""
        async with db() as session:
            # Create dataset
            dataset = models.Dataset(name=f"test-dataset-{token_hex(6)}", metadata_={})
            session.add(dataset)
            await session.flush()

            # Create builtin evaluator
            builtin_eval = models.BuiltinEvaluator(
                name=Identifier(root=f"builtin-{token_hex(4)}"),
                description="Builtin evaluator",
                kind="BUILTIN",
                key=f"BUILTIN_{token_hex(4)}",
                input_schema={"type": "object", "properties": {"input": {"type": "string"}}},
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="quality",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    ),
                ],
            )
            session.add(builtin_eval)
            await session.flush()

            # Associate with dataset using custom output configs
            dataset_evaluator = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=builtin_eval.id,
                name=builtin_eval.name,
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="quality",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    ),
                ],
                project=models.Project(
                    name=f"{dataset.name}/{builtin_eval.name}",
                    description="Test project",
                ),
            )
            session.add(dataset_evaluator)
            await session.flush()
            dataset_evaluator_id = dataset_evaluator.id

        # Verify retrieval
        async with db() as session:
            loaded = await session.get(models.DatasetEvaluators, dataset_evaluator_id)
            assert loaded is not None
            assert loaded.output_configs is not None
            assert len(loaded.output_configs) == 1

            config = loaded.output_configs[0]
            assert isinstance(config, CategoricalOutputConfig)
            assert config.name == "quality"
            assert config.optimization_direction == OptimizationDirection.MINIMIZE


class TestExperimentJobPolymorphism:
    """Test polymorphic dispatch for ExperimentJob subclasses."""

    async def test_polymorphic_dispatch(self, db: DbSessionFactory) -> None:
        async with db() as session:
            dataset = models.Dataset(name=f"test-dataset-{token_hex(6)}", metadata_={})
            session.add(dataset)
            await session.flush()
            version = models.DatasetVersion(dataset_id=dataset.id, description=None, metadata_={})
            session.add(version)
            await session.flush()

            exp1 = models.Experiment(
                dataset_id=dataset.id,
                dataset_version_id=version.id,
                name=f"prompt-exp-{token_hex(6)}",
                repetitions=1,
                metadata_={},
            )
            exp2 = models.Experiment(
                dataset_id=dataset.id,
                dataset_version_id=version.id,
                name=f"eval-only-exp-{token_hex(6)}",
                repetitions=1,
                metadata_={},
            )
            exp3 = models.Experiment(
                dataset_id=dataset.id,
                dataset_version_id=version.id,
                name=f"evaluator-exp-{token_hex(6)}",
                repetitions=1,
                metadata_={},
            )
            session.add_all([exp1, exp2, exp3])
            await session.flush()

            session.add(
                models.ExperimentPromptTask(
                    id=exp1.id,
                    model_provider=ModelProvider.OPENAI,
                    model_name="gpt-4",
                    template_type=PromptTemplateType.STRING,
                    template_format=PromptTemplateFormat.F_STRING,
                    template=PromptStringTemplate(type="string", template="t: {input}"),
                    invocation_parameters=PromptOpenAIInvocationParameters(
                        type="openai", openai=PromptOpenAIInvocationParametersContent()
                    ),
                )
            )
            session.add(models.ExperimentEvalOnlyConfig(id=exp2.id))
            length_config = ContinuousOutputConfig(
                type="CONTINUOUS",
                name="length",
                optimization_direction=OptimizationDirection.MAXIMIZE,
                description=None,
                lower_bound=0.0,
                upper_bound=None,
            )
            definition = InlineCodeEvaluatorDefinition(
                type="inline_code_evaluator",
                name="answer-length",
                description=None,
                language="PYTHON",
                source_code="def evaluate(output):\n    return len(output)",
                sandbox_config_id=1,
                output_configs=[length_config],
            )
            session.add(
                models.ExperimentEvaluatorTask(
                    id=exp3.id,
                    name=Identifier("answer-length"),
                    evaluator_kind="CODE",
                    definition=definition,
                    input_mapping=InputMapping(
                        literal_mapping={}, path_mapping={"output": "$.output"}
                    ),
                    output_configs=[length_config],
                )
            )
            await session.flush()
            exp1_id, exp2_id, exp3_id = exp1.id, exp2.id, exp3.id

        # Query base class returns correct subclass types
        async with db() as session:
            configs = (await session.scalars(select(models.ExperimentJob))).all()
            assert len(configs) == 3
            by_id = {c.id: c for c in configs}

            prompt_config = by_id[exp1_id]
            assert isinstance(prompt_config, models.ExperimentPromptTask)
            assert prompt_config.type == "PROMPT"
            await session.refresh(prompt_config)
            assert prompt_config.model_name == "gpt-4"

            eval_config = by_id[exp2_id]
            assert isinstance(eval_config, models.ExperimentEvalOnlyConfig)
            assert not isinstance(eval_config, models.ExperimentPromptTask)
            assert eval_config.type == "EVAL_ONLY"

            evaluator_task = by_id[exp3_id]
            assert isinstance(evaluator_task, models.ExperimentEvaluatorTask)
            assert not isinstance(evaluator_task, models.ExperimentPromptTask)
            assert evaluator_task.type == "EVALUATOR"
            await session.refresh(evaluator_task)
            assert evaluator_task.name == Identifier("answer-length")
            assert evaluator_task.evaluator_kind == "CODE"
            assert evaluator_task.definition == definition
            assert evaluator_task.input_mapping.path_mapping == {"output": "$.output"}
            assert evaluator_task.output_configs == [length_config]


class TestJSONBReflection:
    def test_sqlite_reflects_jsonb_as_jsonb(self) -> None:
        engine = sa.create_engine("sqlite://")
        with engine.connect() as conn:
            conn.exec_driver_sql("CREATE TABLE t (doc JSONB NOT NULL)")
            conn.commit()
        metadata = sa.MetaData()
        metadata.reflect(bind=engine)
        reflected = metadata.tables["t"].columns["doc"].type
        assert isinstance(reflected, models.JSONB)
        assert reflected.compile(sqlite_dialect.dialect()) == "JSONB"

    @pytest.mark.parametrize(
        "dialect,expected",
        [
            (sqlite_dialect.dialect(), "JSONB"),
            (postgresql_dialect.dialect(), "JSONB"),  # type: ignore[no-untyped-call]
        ],
        ids=["sqlite", "postgresql"],
    )
    def test_json_columns_compile_to_jsonb_on_both_backends(
        self, dialect: Any, expected: str
    ) -> None:
        for table_name, column_name in [
            ("datasets", "metadata"),
            ("dataset_versions", "metadata"),
            ("experiments", "metadata"),
            ("span_annotations", "metadata"),
            ("spans", "attributes"),
            ("experiment_runs", "output"),
        ]:
            column = models.Base.metadata.tables[table_name].columns[column_name]
            actual = column.type.compile(dialect)
            assert actual == expected, f"{table_name}.{column_name} -> {actual}"


# Relationships where the ORM deliberately does not follow the FK rule.
# users.user_role_id is ON DELETE CASCADE; following it would delete every user in a deleted role.
_ORM_DELETE_EXCEPTIONS = {("UserRole", "users")}


def test_orm_delete_behavior_agrees_with_foreign_keys() -> None:
    """`session.delete(parent)` must do what the FK's ON DELETE rule says.

    A one-to-many relationship left at SQLAlchemy's defaults loads its children and nulls
    their foreign keys before deleting the parent, so the database's CASCADE or RESTRICT
    never runs. A relationship either matches the FK (delete cascade for CASCADE, nulling
    for SET NULL) or sets passive_deletes="all" and leaves the children to the database.
    """
    mismatches = []
    for mapper in models.Base.registry.mappers:
        for rel in mapper.relationships:
            if rel.parent is not mapper or rel.direction is not RelationshipDirection.ONETOMANY:
                continue  # inherited properties are checked on the mapper that defines them
            if (mapper.class_.__name__, rel.key) in _ORM_DELETE_EXCEPTIONS:
                continue
            if rel.passive_deletes == "all":
                continue
            orm = "CASCADE" if rel.cascade.delete else "SET NULL"
            for col in rel.remote_side:
                for fk in col.foreign_keys:
                    if fk.column.table not in mapper.tables:
                        continue  # an FK to some other table, not this relationship's parent
                    db = (fk.ondelete or "NO ACTION").upper()
                    if db != orm:
                        mismatches.append(f"{mapper.class_.__name__}.{rel.key}: FK {db}, ORM {orm}")
    assert not mismatches, "\n".join(sorted(mismatches))


@pytest.mark.parametrize("binding_kind", ["project", "dataset"])
async def test_deleting_an_evaluator_a_live_binding_references_is_restricted(
    db: DbSessionFactory, binding_kind: str
) -> None:
    async with db() as session:
        owner = await _add_project(session, name=f"owner-{token_hex(4)}")
        trace_project = await _add_project(session, name=f"sink-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(root=f"builtin-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        dataset = models.Dataset(name=f"ds-{token_hex(4)}", metadata_={})
        session.add_all([evaluator, dataset])
        await session.flush()
        if binding_kind == "project":
            session.add(
                models.ProjectEvaluator(
                    project_id=owner.id,
                    evaluator_id=evaluator.id,
                    trace_project_id=trace_project.id,
                    name=Identifier(root="binding"),
                    evaluation_target="SPAN",
                    sampling_rate=1.0,
                )
            )
        else:
            session.add(
                models.DatasetEvaluators(
                    dataset_id=dataset.id,
                    evaluator_id=evaluator.id,
                    project_id=trace_project.id,
                    name=Identifier(root="binding"),
                    input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                )
            )
        await session.flush()
        evaluator_id = evaluator.id

    async with db() as session:
        with pytest.raises((IntegrityError, SQLiteIntegrityError)) as raised:
            await session.execute(
                sa.delete(models.Evaluator).where(models.Evaluator.id == evaluator_id)
            )
    # A live binding must keep its evaluator; SET NULL would only trip the lifecycle CHECK.
    assert "foreign key" in str(raised.value).lower()


_WEBHOOK_DESTINATION_CONFIG = WebhookDestinationConfig(
    type="webhook", url="https://receiver.example.com/phoenix"
)


async def _add_destination(session: AsyncSession) -> models.EventDestination:
    destination = models.EventDestination(
        name=f"receiver-{token_hex(4)}",
        type="webhook",
        config=_WEBHOOK_DESTINATION_CONFIG,
        secret=EncryptionService().encrypt(b"whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"),
    )
    session.add(destination)
    await session.flush()
    return destination


async def _add_event(session: AsyncSession) -> models.Event:
    event = models.Event(
        event_type=EventType.PROMPT_VERSION_TAG_UPDATED,
        payload={},
    )
    session.add(event)
    await session.flush()
    return event


async def _add_delivery(
    session: AsyncSession, *, event: models.Event, destination: models.EventDestination
) -> models.Delivery:
    delivery = models.Delivery(
        event_id=event.id,
        destination_id=destination.id,
        next_attempt_at=datetime.now(timezone.utc),
    )
    session.add(delivery)
    await session.flush()
    return delivery


async def _add_delivery_attempt(
    session: AsyncSession, *, delivery: models.Delivery, error_type: str = "http_error"
) -> models.DeliveryAttempt:
    attempt = models.DeliveryAttempt(
        delivery_id=delivery.id,
        started_at=datetime.now(timezone.utc),
        duration_ms=120,
        status_code=500,
        error_type=error_type,
    )
    session.add(attempt)
    await session.flush()
    return attempt


async def _count_rows(session: AsyncSession, *, where: sa.ColumnElement[bool]) -> int:
    num_rows = await session.scalar(select(sa.func.count()).where(where))
    assert isinstance(num_rows, int)
    return num_rows


async def test_deleting_a_destination_deletes_its_event_types_deliveries_and_attempts(
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        destination = await _add_destination(session)
        session.add(
            models.DestinationEventType(
                destination_id=destination.id, event_type=EventType.PROMPT_VERSION_TAG_UPDATED
            )
        )
        event = await _add_event(session)
        delivery = await _add_delivery(session, event=event, destination=destination)
        await _add_delivery_attempt(session, delivery=delivery)

    async with db() as session:
        await session.execute(
            sa.delete(models.EventDestination).where(models.EventDestination.id == destination.id)
        )

    async with db() as session:
        assert not await _count_rows(
            session, where=models.DestinationEventType.destination_id == destination.id
        )
        assert not await _count_rows(
            session, where=models.Delivery.destination_id == destination.id
        )
        assert not await _count_rows(
            session, where=models.DeliveryAttempt.delivery_id == delivery.id
        )
        assert await _count_rows(session, where=models.Event.id == event.id) == 1


async def test_deleting_an_event_deletes_its_deliveries_and_attempts(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)
        event = await _add_event(session)
        delivery = await _add_delivery(session, event=event, destination=destination)
        await _add_delivery_attempt(session, delivery=delivery)

    async with db() as session:
        await session.execute(sa.delete(models.Event).where(models.Event.id == event.id))

    async with db() as session:
        assert not await _count_rows(session, where=models.Delivery.event_id == event.id)
        assert not await _count_rows(
            session, where=models.DeliveryAttempt.delivery_id == delivery.id
        )
        assert await _count_rows(session, where=models.EventDestination.id == destination.id) == 1


async def test_a_destination_receives_an_event_type_once(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)
        session.add(
            models.DestinationEventType(
                destination_id=destination.id, event_type=EventType.PROMPT_VERSION_TAG_UPDATED
            )
        )
    with pytest.raises((IntegrityError, SQLiteIntegrityError), match="(?i)unique"):
        async with db() as session:
            session.add(
                models.DestinationEventType(
                    destination_id=destination.id, event_type=EventType.PROMPT_VERSION_TAG_UPDATED
                )
            )
            await session.flush()


async def test_an_event_has_one_delivery_per_destination(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)
        event = await _add_event(session)
        await _add_delivery(session, event=event, destination=destination)
    with pytest.raises((IntegrityError, SQLiteIntegrityError), match="(?i)unique"):
        async with db() as session:
            await _add_delivery(session, event=event, destination=destination)


async def test_a_delivery_status_must_be_known(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)
        event = await _add_event(session)
        delivery = await _add_delivery(session, event=event, destination=destination)
    with pytest.raises((IntegrityError, SQLiteIntegrityError), match="valid_status"):
        async with db() as session:
            await session.execute(
                sa.update(models.Delivery)
                .where(models.Delivery.id == delivery.id)
                .values(status="retrying")
            )


async def test_a_destination_type_must_be_known(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)
    with pytest.raises((IntegrityError, SQLiteIntegrityError), match="valid_type"):
        async with db() as session:
            await session.execute(
                sa.update(models.EventDestination)
                .where(models.EventDestination.id == destination.id)
                .values(type="carrier_pigeon")
            )


async def test_an_event_payload_keeps_its_key_order(db: DbSessionFactory) -> None:
    payload = {"type": "prompt_version_tag.updated", "actor": {"type": "user", "id": "1"}, "a": 1}
    async with db() as session:
        event = models.Event(event_type=EventType.PROMPT_VERSION_TAG_UPDATED, payload=payload)
        session.add(event)
        await session.flush()
        event_id = event.id

    async with db() as session:
        stored_payload = await session.scalar(
            select(models.Event.payload).where(models.Event.id == event_id)
        )
    assert json.dumps(stored_payload) == json.dumps(payload)


async def test_a_delivery_attempt_error_type_must_be_known(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)
        event = await _add_event(session)
        delivery = await _add_delivery(session, event=event, destination=destination)
    with pytest.raises((IntegrityError, SQLiteIntegrityError), match="valid_error_type"):
        async with db() as session:
            await _add_delivery_attempt(session, delivery=delivery, error_type="dns_error")


async def test_a_destination_secret_must_be_encrypted(db: DbSessionFactory) -> None:
    with pytest.raises(ValueError, match="Secret is not encrypted"):
        async with db() as session:
            session.add(
                models.EventDestination(
                    name="plaintext",
                    type="webhook",
                    config=_WEBHOOK_DESTINATION_CONFIG,
                    secret=b"whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw",
                )
            )
            await session.flush()


async def test_a_destination_config_is_read_as_its_model(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)

    async with db() as session:
        config = await session.scalar(
            select(models.EventDestination.config).where(
                models.EventDestination.id == destination.id
            )
        )
    assert config == _WEBHOOK_DESTINATION_CONFIG


async def test_a_destination_config_is_validated_when_written(db: DbSessionFactory) -> None:
    async with db() as session:
        destination = await _add_destination(session)
    with pytest.raises(StatementError, match="validation error for DestinationConfig"):
        async with db() as session:
            await session.execute(
                sa.update(models.EventDestination)
                .where(models.EventDestination.id == destination.id)
                .values(config={"type": "webhook", "address": "https://receiver.example.com"})
            )
