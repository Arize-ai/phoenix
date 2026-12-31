from typing import Iterable

from sqlalchemy import func, select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

UserGroupId: TypeAlias = int
Key: TypeAlias = UserGroupId
Result: TypeAlias = int


class UserGroupAccessPolicyCountsDataLoader(DataLoader[Key, Result]):
    """Counts the access policies that name each user group as their subject."""

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: Iterable[Key]) -> list[Result]:
        user_group_ids = list(set(keys))
        policy_counts: dict[UserGroupId, int] = {}
        async with self._db.read() as session:
            rows = await session.stream(
                select(models.AccessPolicy.user_group_id, func.count())
                .where(models.AccessPolicy.user_group_id.in_(user_group_ids))
                .group_by(models.AccessPolicy.user_group_id)
            )
            async for user_group_id, count in rows:
                if user_group_id is not None:
                    policy_counts[user_group_id] = count
        return [policy_counts.get(user_group_id, 0) for user_group_id in keys]
