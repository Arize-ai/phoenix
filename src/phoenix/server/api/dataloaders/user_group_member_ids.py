from collections import defaultdict
from typing import Iterable

from sqlalchemy import select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

UserGroupId: TypeAlias = int
UserId: TypeAlias = int
Key: TypeAlias = UserGroupId
Result: TypeAlias = list[UserId]


class UserGroupMemberIdsDataLoader(DataLoader[Key, Result]):
    """Lists the ids of each user group's members, in ascending order."""

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: Iterable[Key]) -> list[Result]:
        user_group_ids = list(set(keys))
        member_ids: defaultdict[UserGroupId, list[UserId]] = defaultdict(list)
        async with self._db.read() as session:
            rows = await session.stream(
                select(
                    models.UserGroupMembership.user_group_id,
                    models.UserGroupMembership.user_id,
                )
                .where(models.UserGroupMembership.user_group_id.in_(user_group_ids))
                .order_by(models.UserGroupMembership.user_id)
            )
            async for user_group_id, user_id in rows:
                member_ids[user_group_id].append(user_id)
        return [member_ids[user_group_id] for user_group_id in keys]
