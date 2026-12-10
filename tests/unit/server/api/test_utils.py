from datetime import datetime, timezone

from sqlalchemy import insert, select

from phoenix.db import models
from phoenix.server.api.utils import delete_traces
from phoenix.server.types import DbSessionFactory


async def test_delete_traces_empty_and_duplicates(db: DbSessionFactory) -> None:
    await delete_traces(db)

    now = datetime.now(timezone.utc)
    async with db() as session:
        project_id = await session.scalar(
            insert(models.Project).values(name="dedup-trace-project").returning(models.Project.id)
        )
        assert project_id is not None
        await session.execute(
            insert(models.Trace).values(
                project_rowid=project_id,
                trace_id="trace-dup-target",
                start_time=now,
                end_time=now,
            )
        )

    await delete_traces(db, "trace-dup-target", "trace-dup-target", "missing-trace")

    async with db() as session:
        remaining = list(await session.scalars(select(models.Trace.trace_id)))
    assert remaining == []


async def test_delete_traces_batches_large_input(db: DbSessionFactory) -> None:
    now = datetime.now(timezone.utc)
    trace_ids = [f"eval-trace-{idx:06d}" for idx in range(250_005)]
    target_trace_ids = [trace_ids[0], trace_ids[125_000], trace_ids[-1]]

    async with db() as session:
        project_id = await session.scalar(
            insert(models.Project).values(name="eval-trace-project").returning(models.Project.id)
        )
        assert project_id is not None
        await session.execute(
            insert(models.Trace).values(
                [
                    {
                        "project_rowid": project_id,
                        "trace_id": trace_id,
                        "start_time": now,
                        "end_time": now,
                    }
                    for trace_id in target_trace_ids
                ]
            )
        )
        await session.execute(
            insert(models.Trace).values(
                project_rowid=project_id,
                trace_id="unrelated-trace",
                start_time=now,
                end_time=now,
            )
        )

    await delete_traces(db, *trace_ids)

    async with db() as session:
        remaining = list(await session.scalars(select(models.Trace.trace_id)))
    assert remaining == ["unrelated-trace"]
