from typing import Optional

from sqlalchemy import select
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

OAuth2ClientId: TypeAlias = str
Key: TypeAlias = OAuth2ClientId
Result: TypeAlias = Optional[str]


class OAuth2ClientNamesDataLoader(DataLoader[Key, Result]):
    """DataLoader that batches together OAuth2 client names by their public client ids."""

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: list[Key]) -> list[Result]:
        async with self._db.read() as session:
            rows = await session.execute(
                select(models.OAuth2Client.client_id, models.OAuth2Client.name).where(
                    models.OAuth2Client.client_id.in_(set(keys))
                )
            )
            names_by_client_id: dict[Key, str] = {client_id: name for client_id, name in rows}
        return [names_by_client_id.get(client_id) for client_id in keys]
