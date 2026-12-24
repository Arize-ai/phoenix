from collections import defaultdict
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import aliased
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

DestinationId: TypeAlias = int
Limit: TypeAlias = int
AfterDeliveryId: TypeAlias = Optional[int]
Key: TypeAlias = tuple[DestinationId, Limit, AfterDeliveryId]
Result: TypeAlias = list[models.Delivery]


class DeliveriesByDestinationDataLoader(DataLoader[Key, Result]):
    """Loads up to `limit` of a destination's deliveries, newest first, that are older than the
    delivery with ID `after_delivery_id` when one is given."""

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: list[Key]) -> list[Result]:
        destination_ids_by_page: defaultdict[tuple[Limit, AfterDeliveryId], set[DestinationId]] = (
            defaultdict(set)
        )
        for destination_id, limit, after_delivery_id in keys:
            destination_ids_by_page[limit, after_delivery_id].add(destination_id)
        deliveries: dict[Key, Result] = {}
        async with self._db.read() as session:
            for (limit, after_delivery_id), destination_ids in destination_ids_by_page.items():
                rank = (
                    func.row_number()
                    .over(
                        partition_by=models.Delivery.destination_id,
                        order_by=models.Delivery.id.desc(),
                    )
                    .label("rank")
                )
                ranked = select(models.Delivery, rank).where(
                    models.Delivery.destination_id.in_(destination_ids)
                )
                if after_delivery_id is not None:
                    ranked = ranked.where(models.Delivery.id < after_delivery_id)
                ranked_subquery = ranked.subquery()
                delivery = aliased(models.Delivery, ranked_subquery)
                stmt = (
                    select(delivery)
                    .where(ranked_subquery.c.rank <= limit)
                    .order_by(delivery.id.desc())
                )
                for row in await session.scalars(stmt):
                    key = (row.destination_id, limit, after_delivery_id)
                    deliveries.setdefault(key, []).append(row)
        return [deliveries.get(key, []) for key in keys]
