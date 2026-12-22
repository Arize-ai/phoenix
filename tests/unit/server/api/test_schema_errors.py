import logging
from typing import Optional

import pytest
import strawberry
from graphql import ExperimentalIncrementalExecutionResults
from strawberry.schema.config import StrawberryConfig

from phoenix.config import ENV_PHOENIX_MASK_INTERNAL_SERVER_ERRORS
from phoenix.server.api.exceptions import NotFound, PhoenixErrorMasker
from phoenix.server.api.schema import PhoenixSchema

SECRET = "alice@example.com"
SCHEMA_LOGGER_NAMES = ("strawberry.execution", "phoenix.server.api.schema")


@strawberry.type
class Query:
    @strawberry.field
    def user(self, email: str) -> str:
        raise NotFound(f"No user with email {email}")

    @strawberry.field
    def boom(self, email: str) -> str:
        raise RuntimeError(f"lookup failed for {email}")

    @strawberry.field
    def ok(self) -> str:
        return "ok"

    @strawberry.field
    def optional_boom(self) -> Optional[str]:
        raise RuntimeError("lookup failed")


@pytest.fixture
def schema() -> strawberry.Schema:
    return PhoenixSchema(
        query=Query,
        extensions=[PhoenixErrorMasker],
        config=StrawberryConfig(enable_experimental_incremental_execution=True),
    )


@pytest.fixture(autouse=True)
def _capture_error_logs(caplog: pytest.LogCaptureFixture) -> None:
    for logger_name in SCHEMA_LOGGER_NAMES:
        caplog.set_level(logging.DEBUG, logger=logger_name)


def list_schema_log_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """Other tests' leftovers, such as connections the garbage collector closes, log here too."""
    return [record for record in caplog.records if record.name in SCHEMA_LOGGER_NAMES]


class TestPhoenixSchemaProcessErrors:
    async def test_expected_errors_are_not_logged(
        self, schema: strawberry.Schema, caplog: pytest.LogCaptureFixture
    ) -> None:
        result = await schema.execute(f'query Q {{ user(email: "{SECRET}") }}')

        assert result.errors and SECRET in result.errors[0].message
        assert list_schema_log_records(caplog) == []

    async def test_resolver_faults_are_logged_without_the_message(
        self, schema: strawberry.Schema, caplog: pytest.LogCaptureFixture
    ) -> None:
        result = await schema.execute(f'query Q {{ boom(email: "{SECRET}") }}')

        assert result.errors
        (record,) = list_schema_log_records(caplog)
        assert record.name == "phoenix.server.api.schema"
        assert record.levelno == logging.ERROR
        assert record.getMessage() == "GraphQL operation Q failed at path ['boom']"
        assert record.exc_info is not None
        assert isinstance(record.exc_info[1], RuntimeError)

    async def test_rejected_requests_are_logged_by_position_only(
        self, schema: strawberry.Schema, caplog: pytest.LogCaptureFixture
    ) -> None:
        result = await schema.execute(f'query Q {{ nope(email: "{SECRET}") }}')

        assert result.errors
        (record,) = list_schema_log_records(caplog)
        assert record.levelno == logging.WARNING
        assert record.getMessage() == "GraphQL operation Q rejected at [(1, 11)]"
        assert SECRET not in record.getMessage()
        assert "nope" not in record.getMessage()

    @pytest.mark.parametrize(
        "query",
        [
            pytest.param("query Q { ok optionalBoom }", id="plain"),
            pytest.param(
                "query Q { optionalBoom ... @defer { ok } }",
                id="initial-payload-with-deferred-work",
            ),
            pytest.param("query Q { ok ... @defer { optionalBoom } }", id="deferred-fragment"),
        ],
    )
    async def test_masked_resolver_faults_are_logged_once(
        self,
        schema: strawberry.Schema,
        caplog: pytest.LogCaptureFixture,
        monkeypatch: pytest.MonkeyPatch,
        query: str,
    ) -> None:
        monkeypatch.setenv(ENV_PHOENIX_MASK_INTERNAL_SERVER_ERRORS, "true")

        result = await schema.execute(query)

        if isinstance(result, ExperimentalIncrementalExecutionResults):
            errors = list(result.initial_result.errors or [])
            async for subsequent in result.subsequent_results:
                for entry in subsequent.incremental or ():
                    errors.extend(entry.errors or [])
        else:
            errors = list(result.errors or [])
        assert [error.message for error in errors] == ["an unexpected error occurred"]
        (record,) = list_schema_log_records(caplog)
        assert record.levelno == logging.ERROR
        assert record.getMessage() == "GraphQL operation Q failed at path ['optionalBoom']"
        assert record.exc_info is not None
        assert isinstance(record.exc_info[1], RuntimeError)
