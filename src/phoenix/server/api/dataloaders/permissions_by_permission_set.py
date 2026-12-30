from sqlalchemy import select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

PermissionSetId: TypeAlias = int
Key: TypeAlias = PermissionSetId
Result: TypeAlias = list[models.AccessPermission]


class PermissionsByPermissionSetDataLoader(DataLoader[Key, Result]):
    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: list[Key]) -> list[Result]:
        permissions: dict[Key, Result] = {}
        stmt = (
            select(models.PermissionSetItem.permission_set_id, models.PermissionSetItem.permission)
            .where(models.PermissionSetItem.permission_set_id.in_(set(keys)))
            .order_by(models.PermissionSetItem.permission)
        )
        async with self._db.read() as session:
            async for permission_set_id, permission in await session.stream(stmt):
                permissions.setdefault(permission_set_id, []).append(permission)
        return [permissions.get(permission_set_id, []) for permission_set_id in keys]
