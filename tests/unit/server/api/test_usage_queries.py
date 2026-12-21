"""Server-wide usage fields on Query: span volume, projects and spans removed by retention."""

from datetime import datetime, timedelta, timezone
from secrets import token_hex
from types import SimpleNamespace
from typing import Any, Optional

import pytest
from fastapi import FastAPI

from phoenix.db import models
from phoenix.db.models import UserRoleName
from phoenix.db.types.trace_retention import (
    MaxDaysRule,
    TraceRetentionCronExpression,
    TraceRetentionRule,
)
from phoenix.server.api.auth import MSG_ADMIN_ONLY
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.types import (
    AccessTokenAttributes,
    AccessTokenClaims,
    AccessTokenId,
    DbSessionFactory,
    RefreshTokenId,
    UserId,
)
from tests.unit._helpers import _add_project, _add_span, _add_trace
from tests.unit.graphql import AsyncGraphQLClient

_SPAN_COUNT_TIME_SERIES_QUERY = """
  query ($timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
    spanCountTimeSeries(timeRange: $timeRange, timeBinConfig: $timeBinConfig) {
      data {
        timestamp
        totalCount
        okCount
        errorCount
      }
    }
  }
"""


async def _list_span_counts(
    gql_client: AsyncGraphQLClient,
    *,
    start: datetime,
    end: datetime,
) -> list[dict[str, Any]]:
    response = await gql_client.execute(
        query=_SPAN_COUNT_TIME_SERIES_QUERY,
        variables={
            "timeRange": {"start": start.isoformat(), "end": end.isoformat()},
            "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
        },
    )
    assert not response.errors
    assert (data := response.data) is not None
    return list(data["spanCountTimeSeries"]["data"])


class TestSpanCountTimeSeries:
    async def test_counts_spans_of_every_live_project_in_each_bin(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        async with db() as session:
            chatbot = await _add_project(session)
            agent = await _add_project(session)
            deleted = models.Project(name=token_hex(4), deleted_at=start)
            session.add(deleted)
            await session.flush()
            for project, day, num_spans in (
                (chatbot, 0, 2),
                (agent, 0, 3),
                (chatbot, 1, 1),
                (deleted, 0, 4),
                (deleted, 1, 5),
            ):
                trace = await _add_trace(
                    session, project, start_time=start + timedelta(days=day, hours=1)
                )
                for _ in range(num_spans):
                    await _add_span(
                        session, trace=trace, start_time=start + timedelta(days=day, hours=2)
                    )

        data = await _list_span_counts(gql_client, start=start, end=start + timedelta(days=2))

        assert [(point["timestamp"], point["totalCount"]) for point in data] == [
            ("2026-11-01T00:00:00+00:00", 5),
            ("2026-11-02T00:00:00+00:00", 1),
        ]

    async def test_fills_empty_bins(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        async with db() as session:
            project = await _add_project(session)
            trace = await _add_trace(session, project, start_time=start + timedelta(days=2))
            await _add_span(session, trace=trace, start_time=start + timedelta(days=2, hours=3))

        data = await _list_span_counts(gql_client, start=start, end=start + timedelta(days=4))

        assert [(point["timestamp"], point["totalCount"]) for point in data] == [
            ("2026-11-01T00:00:00+00:00", None),
            ("2026-11-02T00:00:00+00:00", None),
            ("2026-11-03T00:00:00+00:00", 1),
            ("2026-11-04T00:00:00+00:00", None),
        ]

    async def test_requires_a_start_time(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        response = await gql_client.execute(
            query=_SPAN_COUNT_TIME_SERIES_QUERY,
            variables={"timeRange": {"end": datetime.now(timezone.utc).isoformat()}},
        )
        assert response.errors
        assert response.errors[0].message == "Start time is required"


class TestNumProjects:
    async def test_counts_projects_that_are_not_deleted(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        query = "query { numProjects }"
        response = await gql_client.execute(query=query)
        assert not response.errors and response.data is not None
        num_projects_before = response.data["numProjects"]

        async with db() as session:
            await _add_project(session)
            await _add_project(session)
            session.add(models.Project(name=token_hex(4), deleted_at=datetime.now(timezone.utc)))

        response = await gql_client.execute(query=query)
        assert not response.errors and response.data is not None
        assert response.data["numProjects"] == num_projects_before + 2


class TestNumSpansRemovedByRetention:
    async def test_sums_runs_that_started_in_the_time_range(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        end = start + timedelta(days=30)
        async with db() as session:
            policy = models.ProjectTraceRetentionPolicy(
                name=token_hex(4),
                cron_expression=TraceRetentionCronExpression(root="0 0 * * *"),
                rule=TraceRetentionRule(root=MaxDaysRule(max_days=7)),
            )
            session.add(policy)
            await session.flush()
            session.add_all(
                models.ProjectTraceRetentionRun(
                    policy_id=policy_id,
                    ran_at=ran_at,
                    num_traces_deleted=1,
                    num_spans_deleted=num_spans_deleted,
                )
                for policy_id, ran_at, num_spans_deleted in (
                    (policy.id, start - timedelta(seconds=1), 1000),
                    (policy.id, start, 10),
                    (None, start + timedelta(days=10), 20),
                    (policy.id, end - timedelta(seconds=1), 30),
                    (policy.id, end, 2000),
                )
            )

        response = await gql_client.execute(
            query="query ($timeRange: TimeRange!) { numSpansRemovedByRetention(timeRange: $timeRange) }",
            variables={"timeRange": {"start": start.isoformat(), "end": end.isoformat()}},
        )

        assert not response.errors and response.data is not None
        assert response.data["numSpansRemovedByRetention"] == 60

    async def test_sums_past_a_32_bit_integer(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        num_spans_per_run = 3 * 2**31
        async with db() as session:
            session.add_all(
                models.ProjectTraceRetentionRun(
                    policy_id=None,
                    ran_at=start + timedelta(days=day),
                    num_traces_deleted=num_spans_per_run // 5,
                    num_spans_deleted=num_spans_per_run,
                )
                for day in range(2)
            )

        response = await gql_client.execute(
            query="query ($timeRange: TimeRange!) { numSpansRemovedByRetention(timeRange: $timeRange) }",
            variables={"timeRange": {"start": start.isoformat()}},
        )

        assert not response.errors and response.data is not None
        assert response.data["numSpansRemovedByRetention"] == 2 * num_spans_per_run

    async def test_is_zero_without_runs(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        response = await gql_client.execute(
            query="query ($timeRange: TimeRange!) { numSpansRemovedByRetention(timeRange: $timeRange) }",
            variables={"timeRange": {"start": start.isoformat()}},
        )

        assert not response.errors and response.data is not None
        assert response.data["numSpansRemovedByRetention"] == 0


_USAGE_FIELD_QUERIES = {
    "spanCountTimeSeries": """
      query ($timeRange: TimeRange!) {
        spanCountTimeSeries(timeRange: $timeRange) {
          data {
            totalCount
          }
        }
      }
    """,
    "numSpansRemovedByRetention": """
      query ($timeRange: TimeRange!) {
        numSpansRemovedByRetention(timeRange: $timeRange)
      }
    """,
    "numProjects": "query { numProjects }",
    "dbStorageCapacityBytes": "query { dbStorageCapacityBytes }",
    "dbTableStats": "query { dbTableStats { numBytes } }",
}


def _phoenix_user(role: UserRoleName) -> PhoenixUser:
    user_id = UserId(1)
    return PhoenixUser(
        user_id,
        AccessTokenClaims(
            subject=user_id,
            token_id=AccessTokenId(1),
            attributes=AccessTokenAttributes(user_role=role, refresh_token_id=RefreshTokenId(1)),
        ),
    )


class TestUsageFieldsAreAdminOnly:
    @pytest.mark.parametrize("field_name", list(_USAGE_FIELD_QUERIES))
    @pytest.mark.parametrize(
        "auth_enabled, role, is_allowed",
        [
            pytest.param(True, "VIEWER", False, id="viewer"),
            pytest.param(True, "MEMBER", False, id="member"),
            pytest.param(True, "ADMIN", True, id="admin"),
            pytest.param(False, None, True, id="authentication-disabled"),
        ],
    )
    async def test_only_admins_read_usage_when_authentication_is_enabled(
        self,
        app: FastAPI,
        db: DbSessionFactory,
        field_name: str,
        auth_enabled: bool,
        role: Optional[UserRoleName],
        is_allowed: bool,
    ) -> None:
        user = _phoenix_user(role) if role is not None else None
        end = datetime(2026, 12, 1, tzinfo=timezone.utc)
        result = await app.state.graphql_schema.execute(
            _USAGE_FIELD_QUERIES[field_name],
            variable_values={
                "timeRange": {
                    "start": (end - timedelta(days=1)).isoformat(),
                    "end": end.isoformat(),
                }
            },
            context_value=SimpleNamespace(auth_enabled=auth_enabled, user=user, db=db),
        )
        if is_allowed:
            assert not result.errors
            assert result.data is not None
            assert field_name in result.data
        else:
            assert [error.message for error in result.errors or []] == [MSG_ADMIN_ONLY]
            assert not (result.data or {}).get(field_name)
