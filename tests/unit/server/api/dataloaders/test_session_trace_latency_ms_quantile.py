import numpy as np
import pandas as pd
from sqlalchemy import select

from phoenix.db import models
from phoenix.server.api.dataloaders.session_trace_latency_ms_quantile import (
    Key,
    SessionTraceLatencyMsQuantileDataLoader,
)
from phoenix.server.types import DbSessionFactory


async def test_session_trace_latency_ms_quantile(
    db: DbSessionFactory,
    data_for_testing_dataloaders: None,
) -> None:
    psid = models.Trace.project_session_rowid
    async with db() as session:
        trace_df = await session.run_sync(
            lambda s: pd.read_sql_query(
                select(psid, models.Trace.latency_ms.label("latency_ms")),
                s.connection(),
            )
        )
        project_session_rowids = (
            await session.scalars(
                select(models.ProjectSession.id).order_by(models.ProjectSession.id)
            )
        ).all()
    expected = (
        trace_df.groupby("project_session_rowid")["latency_ms"]
        .quantile(np.array([0.25, 0.50, 0.75]))
        .sort_index()
        .to_list()
    )
    keys: list[Key] = [
        (
            project_session_rowid,
            probability,
        )
        for project_session_rowid in project_session_rowids
        for probability in (0.25, 0.50, 0.75)
    ]
    actual = await SessionTraceLatencyMsQuantileDataLoader(db)._load_fn(keys)
    assert actual == expected
