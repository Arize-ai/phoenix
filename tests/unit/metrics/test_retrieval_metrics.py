from typing import Optional

import numpy as np
import pytest
from sklearn.metrics import ndcg_score

from phoenix.metrics.retrieval_metrics import RetrievalMetrics


@pytest.mark.parametrize("k", [None, -1, 0, 1, 2, 1000])
@pytest.mark.parametrize(
    "scores",
    [
        [],
        [0],
        [1],
        [0, 0, 1],
        [2, 0, 1],
        [0.1, 0.4, 0.2],
        [np.nan, 1],
        [np.nan],
        [0, 2, np.nan],
        [np.inf],
        [-np.inf],
    ],
)
def test_ranking_metrics_ndcg(k: Optional[int], scores: list[float]) -> None:
    actual = RetrievalMetrics(scores).ndcg(k)
    if not np.all(np.isfinite(np.array(scores))):
        desired = np.nan
    elif k is not None and k < 1:
        desired = 0
    else:
        if len(scores) < 2:
            _scores = np.zeros(2)
            _scores[: len(scores)] = scores
        else:
            _scores = np.array(scores)  # type: ignore[assignment,unused-ignore]
        y_true, y_score = [_scores], [list(reversed(range(len(_scores))))]
        desired = ndcg_score(y_true, y_score, k=k, ignore_ties=True)
    assert np.isclose(actual, desired, equal_nan=True)


@pytest.mark.parametrize("scores", [[-1], [0, -1, 2], [1, -0.1]])
@pytest.mark.parametrize("k", [None, 1, 1000])
def test_ranking_metrics_ndcg_rejects_negative_scores(
    scores: list[float], k: Optional[int]
) -> None:
    with pytest.raises(ValueError):
        RetrievalMetrics(scores).ndcg(k)


@pytest.mark.parametrize("k", [None, -1, 0, 1, 2, 1000])
@pytest.mark.parametrize("scores", [[], [0], [1], [0, 0, 1], [np.nan, 1], [np.nan], [0, 2, np.nan]])
def test_ranking_metrics_precision(k: Optional[int], scores: list[float]) -> None:
    actual = RetrievalMetrics(scores).precision(k)
    k = len(scores) if k is None else k
    desired: float
    if k < 1:
        desired = 0.0
    elif not np.all(np.isfinite(np.array(scores[:k]))):
        desired = np.nan
    else:
        desired = sum(map(bool, scores[:k])) / k
    assert np.isclose(actual, desired, equal_nan=True)


@pytest.mark.parametrize(
    "scores,k,desired",
    [
        ([1, 0, 1, np.nan, np.nan], 3, 2 / 3),
        ([0, 2, np.nan], 1, 0.0),
        ([1, 0, 1, np.nan, np.nan], 4, np.nan),
        ([1, np.nan, 1], 2, np.nan),
    ],
)
def test_ranking_metrics_precision_ignores_scores_past_k(
    scores: list[float], k: int, desired: float
) -> None:
    actual = RetrievalMetrics(scores).precision(k)
    assert np.isclose(actual, desired, equal_nan=True)


@pytest.mark.parametrize(
    "scores,desired",
    [
        ([], 0),
        ([0], 0),
        ([1], 1),
        ([0, 0, 1], 1 / 3),
        ([np.nan, 1], np.nan),
        ([np.nan], np.nan),
        ([0, 2, np.nan], 1 / 2),
    ],
)
def test_ranking_metrics_reciprocal_rank(scores: list[float], desired: float) -> None:
    actual = RetrievalMetrics(scores).reciprocal_rank()
    assert np.isclose(actual, desired, equal_nan=True)


@pytest.mark.parametrize(
    "scores,desired",
    [
        ([], 0),
        ([0], 0),
        ([1], 1),
        ([0, 0, 1], 1),
        ([np.nan, 1], 1),
        ([np.nan], np.nan),
        ([0, 2, np.nan], 1),
    ],
)
def test_ranking_metrics_hit(scores: list[float], desired: float) -> None:
    actual = RetrievalMetrics(scores).hit()
    assert np.isclose(actual, desired, equal_nan=True)
