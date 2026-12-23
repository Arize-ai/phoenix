from collections import defaultdict
from datetime import datetime, timezone
from typing import Iterable, Optional

from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.server.api.input_types.TimeBinConfig import TimeBucketSpec
from phoenix.server.online_eval.evaluation_activity import (
    EvaluationCountBin,
    load_evaluation_count_series,
)
from phoenix.server.types import DbSessionFactory

_Bins: TypeAlias = tuple[datetime, Optional[datetime], TimeBucketSpec]
Key: TypeAlias = tuple[int, datetime, Optional[datetime], TimeBucketSpec]


class ProjectEvaluatorEvaluationCountsDataLoader(DataLoader[Key, list[EvaluationCountBin]]):
    """Evaluations project evaluators completed in a time range, per time bin. Keys are
    ``(project_evaluator_id, start, end, time_bins)``, start-inclusive and end-exclusive. A
    missing end means now, resolved once per batch, so evaluators sharing a range and bins
    share one read."""

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: Iterable[Key]) -> list[list[EvaluationCountBin]]:
        keys = list(keys)
        now = datetime.now(timezone.utc)
        ids_by_bins: dict[_Bins, set[int]] = defaultdict(set)
        for project_evaluator_id, start, end, time_bins in keys:
            ids_by_bins[(start, end, time_bins)].add(project_evaluator_id)
        series: dict[Key, list[EvaluationCountBin]] = {}
        for (start, end, time_bins), ids in ids_by_bins.items():
            loaded = await load_evaluation_count_series(
                self._db, sorted(ids), start, end or now, time_bins
            )
            for project_evaluator_id, counts in loaded.items():
                series[(project_evaluator_id, start, end, time_bins)] = counts
        return [series[key] for key in keys]
