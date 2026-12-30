from collections import defaultdict
from typing import Iterable

from sqlalchemy import ColumnElement, func, or_, select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db.constants import DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID
from phoenix.db.models import Project
from phoenix.server.types import DbSessionFactory

PolicyRowId: TypeAlias = int
Key: TypeAlias = PolicyRowId
Result: TypeAlias = int


class ProjectCountsByTraceRetentionPolicyIdDataLoader(DataLoader[Key, Result]):
    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: Iterable[Key]) -> list[Result]:
        policy_ids = set(keys)
        policy_filter: ColumnElement[bool] = Project.trace_retention_policy_id.in_(policy_ids)
        if DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID in policy_ids:
            policy_filter = or_(policy_filter, Project.trace_retention_policy_id.is_(None))
        stmt = (
            select(Project.trace_retention_policy_id, func.count())
            .where(policy_filter)
            .where(Project.deleted_at.is_(None))
            .group_by(Project.trace_retention_policy_id)
        )
        counts: defaultdict[Key, Result] = defaultdict(int)
        async with self._db.read() as session:
            async for policy_id, count in await session.stream(stmt):
                # A project without a policy of its own is on the default policy, which other
                # projects can also reference by id, so its two groups add up.
                counts[policy_id or DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID] += count
        return [counts.get(policy_id, 0) for policy_id in keys]
