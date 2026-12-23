from sqlalchemy import select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

DeliveryId: TypeAlias = int
Key: TypeAlias = DeliveryId
Result: TypeAlias = list[models.DeliveryAttempt]


class DeliveryAttemptsByDeliveryDataLoader(DataLoader[Key, Result]):
    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: list[Key]) -> list[Result]:
        attempts: dict[Key, Result] = {}
        stmt = (
            select(models.DeliveryAttempt)
            .where(models.DeliveryAttempt.delivery_id.in_(set(keys)))
            .order_by(models.DeliveryAttempt.id)
        )
        async with self._db.read() as session:
            for attempt in await session.scalars(stmt):
                attempts.setdefault(attempt.delivery_id, []).append(attempt)
        return [attempts.get(delivery_id, []) for delivery_id in keys]
