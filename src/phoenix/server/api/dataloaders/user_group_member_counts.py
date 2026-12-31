from typing import Iterable

from sqlalchemy import func, select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

UserGroupId: TypeAlias = int
Key: TypeAlias = UserGroupId
Result: TypeAlias = int


class UserGroupMemberCountsDataLoader(DataLoader[Key, Result]):
    """Counts the members of each user group."""

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: Iterable[Key]) -> list[Result]:
        user_group_ids = list(set(keys))
        member_counts: dict[UserGroupId, int] = {}
        async with self._db.read() as session:
            rows = await session.stream(
                select(models.UserGroupMembership.user_group_id, func.count())
                .where(models.UserGroupMembership.user_group_id.in_(user_group_ids))
                .group_by(models.UserGroupMembership.user_group_id)
            )
            async for user_group_id, count in rows:
                member_counts[user_group_id] = count
        return [member_counts.get(user_group_id, 0) for user_group_id in keys]
