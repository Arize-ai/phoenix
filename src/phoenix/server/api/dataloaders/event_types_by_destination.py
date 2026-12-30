from sqlalchemy import select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

DestinationId: TypeAlias = int
Key: TypeAlias = DestinationId
Result: TypeAlias = list[str]


class EventTypesByDestinationDataLoader(DataLoader[Key, Result]):
    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: list[Key]) -> list[Result]:
        event_types: dict[Key, Result] = {}
        stmt = (
            select(
                models.DestinationEventType.destination_id,
                models.DestinationEventType.event_type,
            )
            .where(models.DestinationEventType.destination_id.in_(set(keys)))
            .order_by(models.DestinationEventType.id)
        )
        async with self._db.read() as session:
            for destination_id, event_type in await session.execute(stmt):
                event_types.setdefault(destination_id, []).append(event_type)
        return [event_types.get(destination_id, []) for destination_id in keys]
