from sqlalchemy import select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

AccessPolicyId: TypeAlias = int
Key: TypeAlias = AccessPolicyId
Result: TypeAlias = list[models.AccessPolicyCondition]


class ConditionsByAccessPolicyDataLoader(DataLoader[Key, Result]):
    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: list[Key]) -> list[Result]:
        conditions: dict[Key, Result] = {}
        stmt = (
            select(models.AccessPolicyCondition)
            .where(models.AccessPolicyCondition.access_policy_id.in_(set(keys)))
            .order_by(models.AccessPolicyCondition.id)
        )
        async with self._db.read() as session:
            async for condition in await session.stream_scalars(stmt):
                conditions.setdefault(condition.access_policy_id, []).append(condition)
        return [conditions.get(access_policy_id, []) for access_policy_id in keys]
