"""
A span that wraps a same-kind span carries a copy of its child's token counts, and both get a
`span_costs` row. Every aggregate over `span_costs` skips the wrapper
(`span_cost_has_same_kind_child`), so the call is counted once.
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.helpers import span_cost_has_same_kind_child
from phoenix.server.api.dataloaders.span_cost_detail_summary_entries_by_model_and_scope import (
    CostDetailSummaryScope,
    GenerativeModelCostDetailSummaryKey,
    SpanCostDetailSummaryEntriesByModelAndScopeDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_detail_summary_entries_by_project_session import (
    SpanCostDetailSummaryEntriesByProjectSessionDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_detail_summary_entries_by_span_cumulative import (
    SpanCostDetailSummaryEntriesBySpanCumulativeDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_detail_summary_entries_by_trace import (
    SpanCostDetailSummaryEntriesByTraceDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_experiment import (
    SpanCostSummaryByExperimentDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_experiment_repeated_run_group import (
    SpanCostSummaryByExperimentRepeatedRunGroupDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_experiment_run import (
    SpanCostSummaryByExperimentRunDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_generative_model import (
    SpanCostSummaryByGenerativeModelDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_project import (
    SpanCostSummaryByProjectDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_project_session import (
    SpanCostSummaryByProjectSessionDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_trace import (
    SpanCostSummaryByTraceDataLoader,
)
from phoenix.server.api.dataloaders.types import SpanCostDetailSummaryEntry, SpanCostSummary
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _add_project, _add_project_session, _add_span, _add_trace
from tests.unit.graphql import AsyncGraphQLClient

WRAPPER_RULE_START_TIME = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
COST_PER_TOKEN = 0.002

# (prompt tokens, completion tokens) of each `span_costs` row in the wrapper-rule trace.
WRAPPER_TOKENS = (100, 50)
LEAF_TOKENS = (100, 50)
SIBLING_TOKENS = (10, 5)
LLM_OVER_DECISION_TOKENS = (20, 10)
DECISION_TOKENS = (4, 2)
LLM_OVER_UNCOSTED_LLM_TOKENS = (40, 20)

# Every row but the wrapper's.
_COUNTED = (
    LEAF_TOKENS,
    SIBLING_TOKENS,
    LLM_OVER_DECISION_TOKENS,
    DECISION_TOKENS,
    LLM_OVER_UNCOSTED_LLM_TOKENS,
)
EXPECTED_PROMPT_TOKENS = sum(prompt for prompt, _ in _COUNTED)  # 174
EXPECTED_COMPLETION_TOKENS = sum(completion for _, completion in _COUNTED)  # 87
EXPECTED_TOTAL_TOKENS = EXPECTED_PROMPT_TOKENS + EXPECTED_COMPLETION_TOKENS  # 261
EXPECTED_PROMPT_COST = EXPECTED_PROMPT_TOKENS * COST_PER_TOKEN
EXPECTED_COMPLETION_COST = EXPECTED_COMPLETION_TOKENS * COST_PER_TOKEN
EXPECTED_TOTAL_COST = EXPECTED_TOTAL_TOKENS * COST_PER_TOKEN  # 0.522
# What a sum over every row gives: the wrapped call twice.
DOUBLE_COUNTED_TOTAL_TOKENS = EXPECTED_TOTAL_TOKENS + sum(WRAPPER_TOKENS)  # 411


@dataclass
class WrapperRuleTrace:
    """
    AGENT root
    ├── LLM wrapper (100/50) ── LLM leaf (100/50)       wrapper skipped
    ├── LLM sibling (10/5)
    ├── LLM (20/10) ── DECISION (4/2)                   both count: kinds differ
    └── LLM (40/20) ── LLM without a `span_costs` row   parent counts: child has no row
    """

    trace: models.Trace
    root: models.Span
    wrapper: models.Span
    leaf: models.Span
    sibling: models.Span
    llm_over_decision: models.Span
    decision: models.Span
    llm_over_uncosted_llm: models.Span
    uncosted_llm: models.Span


async def add_span_cost(
    session: AsyncSession,
    span: models.Span,
    tokens: tuple[int, int],
    *,
    model: Optional[models.GenerativeModel] = None,
) -> models.SpanCost:
    """A `span_costs` row with an `input` and an `output` detail, at `COST_PER_TOKEN`."""
    prompt_tokens, completion_tokens = tokens
    span_cost = models.SpanCost(
        span_rowid=span.id,
        trace_rowid=span.trace_rowid,
        span_start_time=span.start_time,
        model_id=None if model is None else model.id,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
        prompt_cost=prompt_tokens * COST_PER_TOKEN,
        completion_cost=completion_tokens * COST_PER_TOKEN,
        total_cost=(prompt_tokens + completion_tokens) * COST_PER_TOKEN,
    )
    session.add(span_cost)
    await session.flush()
    for token_type, is_prompt, count in (
        ("input", True, prompt_tokens),
        ("output", False, completion_tokens),
    ):
        session.add(
            models.SpanCostDetail(
                span_cost_id=span_cost.id,
                token_type=token_type,
                is_prompt=is_prompt,
                tokens=count,
                cost=count * COST_PER_TOKEN,
                cost_per_token=COST_PER_TOKEN,
            )
        )
    await session.flush()
    return span_cost


async def add_wrapper_rule_trace(
    session: AsyncSession,
    project: models.Project,
    *,
    project_session: Optional[models.ProjectSession] = None,
    model: Optional[models.GenerativeModel] = None,
) -> WrapperRuleTrace:
    """Adds the trace drawn in `WrapperRuleTrace`. Its counted totals are the `EXPECTED_*`s."""
    start_time = WRAPPER_RULE_START_TIME
    trace = await _add_trace(session, project, project_session, start_time=start_time)

    async def span(parent: Optional[models.Span], span_kind: str) -> models.Span:
        return await _add_span(
            session,
            trace=trace,
            parent_span=parent,
            span_kind=span_kind,
            start_time=start_time,
        )

    root = await span(None, "AGENT")
    wrapper = await span(root, "LLM")
    leaf = await span(wrapper, "LLM")
    sibling = await span(root, "LLM")
    llm_over_decision = await span(root, "LLM")
    decision = await span(llm_over_decision, "DECISION")
    llm_over_uncosted_llm = await span(root, "LLM")
    uncosted_llm = await span(llm_over_uncosted_llm, "LLM")
    for costed_span, tokens in (
        (wrapper, WRAPPER_TOKENS),
        (leaf, LEAF_TOKENS),
        (sibling, SIBLING_TOKENS),
        (llm_over_decision, LLM_OVER_DECISION_TOKENS),
        (decision, DECISION_TOKENS),
        (llm_over_uncosted_llm, LLM_OVER_UNCOSTED_LLM_TOKENS),
    ):
        await add_span_cost(session, costed_span, tokens, model=model)
    return WrapperRuleTrace(
        trace=trace,
        root=root,
        wrapper=wrapper,
        leaf=leaf,
        sibling=sibling,
        llm_over_decision=llm_over_decision,
        decision=decision,
        llm_over_uncosted_llm=llm_over_uncosted_llm,
        uncosted_llm=uncosted_llm,
    )


@dataclass
class WrapperRuleData:
    project: models.Project
    project_session: models.ProjectSession
    model: models.GenerativeModel
    base: WrapperRuleTrace
    base_experiment: models.Experiment
    compare_experiment: models.Experiment
    costed_example: models.DatasetExample
    uncosted_example: models.DatasetExample
    base_costed_run: models.ExperimentRun
    base_uncosted_run: models.ExperimentRun


@pytest.fixture
async def wrapper_rule_data(db: DbSessionFactory) -> WrapperRuleData:
    """
    One project whose session holds the wrapper-rule trace, and two experiments over two
    examples.

    - Costed example: the base run's trace is the wrapper-rule trace. The compare run's trace
      is one LLM span with the counted totals, so the two runs are equal once the wrapper is
      skipped.
    - Uncosted example: neither run's trace has a `span_costs` row.
    """
    async with db() as session:
        project = await _add_project(session)
        project_session = await _add_project_session(
            session, project, start_time=WRAPPER_RULE_START_TIME
        )
        model = models.GenerativeModel(
            name="wrapper-rule-model",
            provider="openai",
            name_pattern=re.compile("wrapper-rule-model"),
            is_built_in=False,
        )
        session.add(model)
        await session.flush()
        base = await add_wrapper_rule_trace(
            session, project, project_session=project_session, model=model
        )

        # The experiment traces other than `base` live in another project, so project, session
        # and model totals above are those of the one wrapper-rule trace.
        other_project = await _add_project(session)
        compare_trace = await _add_trace(session, other_project, start_time=WRAPPER_RULE_START_TIME)
        compare_span = await _add_span(
            session, trace=compare_trace, start_time=WRAPPER_RULE_START_TIME
        )
        await add_span_cost(
            session, compare_span, (EXPECTED_PROMPT_TOKENS, EXPECTED_COMPLETION_TOKENS)
        )
        uncosted_traces = []
        for _ in range(2):
            uncosted_trace = await _add_trace(
                session, other_project, start_time=WRAPPER_RULE_START_TIME
            )
            await _add_span(session, trace=uncosted_trace, start_time=WRAPPER_RULE_START_TIME)
            uncosted_traces.append(uncosted_trace)

        dataset = models.Dataset(name="wrapper-rule-dataset", metadata_={})
        session.add(dataset)
        await session.flush()
        dataset_version = models.DatasetVersion(dataset_id=dataset.id, metadata_={})
        session.add(dataset_version)
        await session.flush()
        costed_example = models.DatasetExample(dataset_id=dataset.id)
        uncosted_example = models.DatasetExample(dataset_id=dataset.id)
        session.add_all([costed_example, uncosted_example])
        await session.flush()
        for example in (costed_example, uncosted_example):
            session.add(
                models.DatasetExampleRevision(
                    dataset_example_id=example.id,
                    dataset_version_id=dataset_version.id,
                    input={},
                    output={},
                    metadata_={},
                    revision_kind="CREATE",
                )
            )
        base_experiment, compare_experiment = (
            models.Experiment(
                dataset_id=dataset.id,
                dataset_version_id=dataset_version.id,
                name=name,
                repetitions=1,
                metadata_={},
                project_name=project.name,
            )
            for name in ("base", "compare")
        )
        session.add_all([base_experiment, compare_experiment])
        await session.flush()

        def run(
            experiment: models.Experiment, example: models.DatasetExample, trace: models.Trace
        ) -> models.ExperimentRun:
            return models.ExperimentRun(
                experiment_id=experiment.id,
                dataset_example_id=example.id,
                repetition_number=1,
                output={},
                start_time=WRAPPER_RULE_START_TIME,
                end_time=WRAPPER_RULE_START_TIME + timedelta(seconds=10),
                trace_id=trace.trace_id,
            )

        base_costed_run = run(base_experiment, costed_example, base.trace)
        base_uncosted_run = run(base_experiment, uncosted_example, uncosted_traces[0])
        session.add_all(
            [
                base_costed_run,
                base_uncosted_run,
                run(compare_experiment, costed_example, compare_trace),
                run(compare_experiment, uncosted_example, uncosted_traces[1]),
            ]
        )
        await session.flush()
    return WrapperRuleData(
        project=project,
        project_session=project_session,
        model=model,
        base=base,
        base_experiment=base_experiment,
        compare_experiment=compare_experiment,
        costed_example=costed_example,
        uncosted_example=uncosted_example,
        base_costed_run=base_costed_run,
        base_uncosted_run=base_uncosted_run,
    )


def assert_counted_once(summary: SpanCostSummary) -> None:
    assert summary.prompt.tokens == EXPECTED_PROMPT_TOKENS
    assert summary.completion.tokens == EXPECTED_COMPLETION_TOKENS
    assert summary.total.tokens == EXPECTED_TOTAL_TOKENS
    assert summary.prompt.cost == pytest.approx(EXPECTED_PROMPT_COST)
    assert summary.completion.cost == pytest.approx(EXPECTED_COMPLETION_COST)
    assert summary.total.cost == pytest.approx(EXPECTED_TOTAL_COST)


def assert_details_counted_once(
    entries: list[SpanCostDetailSummaryEntry],
    prompt_tokens: int = EXPECTED_PROMPT_TOKENS,
    completion_tokens: int = EXPECTED_COMPLETION_TOKENS,
) -> None:
    by_type = {(entry.token_type, entry.is_prompt): entry.value for entry in entries}
    assert set(by_type) == {("input", True), ("output", False)}
    assert by_type[("input", True)].tokens == prompt_tokens
    assert by_type[("output", False)].tokens == completion_tokens
    assert by_type[("input", True)].cost == pytest.approx(prompt_tokens * COST_PER_TOKEN)
    assert by_type[("output", False)].cost == pytest.approx(completion_tokens * COST_PER_TOKEN)


def _assert_gql_details_counted_once(entries: list[dict[str, Any]]) -> None:
    by_type = {(entry["tokenType"], entry["isPrompt"]): entry["value"] for entry in entries}
    assert set(by_type) == {("input", True), ("output", False)}
    assert by_type[("input", True)]["tokens"] == EXPECTED_PROMPT_TOKENS
    assert by_type[("output", False)]["tokens"] == EXPECTED_COMPLETION_TOKENS
    assert by_type[("input", True)]["cost"] == pytest.approx(EXPECTED_PROMPT_COST)
    assert by_type[("output", False)]["cost"] == pytest.approx(EXPECTED_COMPLETION_COST)


async def test_predicate_is_true_for_the_wrapper_only(
    db: DbSessionFactory,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    async with db() as session:
        wrapper_span_rowids = (
            await session.scalars(
                select(models.SpanCost.span_rowid).where(span_cost_has_same_kind_child())
            )
        ).all()
        total_tokens = await session.scalar(
            select(func.sum(models.SpanCost.total_tokens)).where(
                models.SpanCost.trace_rowid == wrapper_rule_data.base.trace.id
            )
        )
    assert wrapper_span_rowids == [wrapper_rule_data.base.wrapper.id]
    # The fixture does double count without the rule.
    assert total_tokens == DOUBLE_COUNTED_TOTAL_TOKENS


async def test_trace_loaders_count_the_wrapped_call_once(
    db: DbSessionFactory,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    trace_rowid = wrapper_rule_data.base.trace.id
    [summary] = await SpanCostSummaryByTraceDataLoader(db)._load_fn([trace_rowid])
    assert_counted_once(summary)
    [entries] = await SpanCostDetailSummaryEntriesByTraceDataLoader(db)._load_fn([trace_rowid])
    assert_details_counted_once(entries)


async def test_session_loaders_count_the_wrapped_call_once(
    db: DbSessionFactory,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    session_rowid = wrapper_rule_data.project_session.id
    [summary] = await SpanCostSummaryByProjectSessionDataLoader(db)._load_fn([session_rowid])
    assert_counted_once(summary)
    [entries] = await SpanCostDetailSummaryEntriesByProjectSessionDataLoader(db)._load_fn(
        [session_rowid]
    )
    assert_details_counted_once(entries)


@pytest.mark.parametrize(
    "filter_condition",
    [
        pytest.param(None, id="no-filter"),
        # The span filter joins `spans`, which the predicate must not collide with.
        pytest.param("span_kind in ['LLM', 'DECISION']", id="span-filter"),
    ],
)
async def test_project_loader_counts_the_wrapped_call_once(
    db: DbSessionFactory,
    wrapper_rule_data: WrapperRuleData,
    filter_condition: Optional[str],
) -> None:
    key = (wrapper_rule_data.project.id, None, filter_condition, None)
    [summary] = await SpanCostSummaryByProjectDataLoader(db)._load_fn([key])
    assert_counted_once(summary)


async def test_model_loaders_count_the_wrapped_call_once(
    db: DbSessionFactory,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    model_id = wrapper_rule_data.model.id
    [summary] = await SpanCostSummaryByGenerativeModelDataLoader(db)._load_fn([model_id])
    assert_counted_once(summary)
    keys = [
        GenerativeModelCostDetailSummaryKey(model_id=model_id),
        GenerativeModelCostDetailSummaryKey(
            model_id=model_id,
            scope=CostDetailSummaryScope(
                project_id=wrapper_rule_data.project.id,
                start_time=WRAPPER_RULE_START_TIME,
                end_time=WRAPPER_RULE_START_TIME + timedelta(hours=1),
            ),
        ),
    ]
    for entries in await SpanCostDetailSummaryEntriesByModelAndScopeDataLoader(db)._load_fn(keys):
        assert_details_counted_once(entries)


async def test_experiment_loaders_count_the_wrapped_call_once(
    db: DbSessionFactory,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    data = wrapper_rule_data
    [summary] = await SpanCostSummaryByExperimentDataLoader(db)._load_fn([data.base_experiment.id])
    assert_counted_once(summary)

    costed, uncosted = await SpanCostSummaryByExperimentRunDataLoader(db)._load_fn(
        [data.base_costed_run.id, data.base_uncosted_run.id]
    )
    assert_counted_once(costed)
    assert uncosted == SpanCostSummary()

    costed, uncosted = await SpanCostSummaryByExperimentRepeatedRunGroupDataLoader(db)._load_fn(
        [
            (data.base_experiment.id, data.costed_example.id),
            (data.base_experiment.id, data.uncosted_example.id),
        ]
    )
    assert_counted_once(costed)
    assert uncosted == SpanCostSummary()


async def test_cumulative_span_details_skip_wrappers_in_the_subtree_and_at_its_root(
    db: DbSessionFactory,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    trace = wrapper_rule_data.base
    keys = [
        trace.root.id,
        trace.wrapper.id,
        trace.leaf.id,
        trace.llm_over_decision.id,
        trace.llm_over_uncosted_llm.id,
        trace.uncosted_llm.id,
    ]
    (
        root,
        wrapper,
        leaf,
        llm_over_decision,
        llm_over_uncosted_llm,
        uncosted_llm,
    ) = await SpanCostDetailSummaryEntriesBySpanCumulativeDataLoader(db)._load_fn(keys)
    assert_details_counted_once(root)
    # The wrapper's subtree is the wrapper and the leaf: the leaf's row alone is counted.
    assert_details_counted_once(wrapper, *LEAF_TOKENS)
    assert_details_counted_once(leaf, *LEAF_TOKENS)
    assert_details_counted_once(
        llm_over_decision,
        LLM_OVER_DECISION_TOKENS[0] + DECISION_TOKENS[0],
        LLM_OVER_DECISION_TOKENS[1] + DECISION_TOKENS[1],
    )
    assert_details_counted_once(llm_over_uncosted_llm, *LLM_OVER_UNCOSTED_LLM_TOKENS)
    assert uncosted_llm == []


async def test_project_time_series_and_top_models_count_the_wrapped_call_once(
    gql_client: AsyncGraphQLClient,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    query = """
      query ($id: ID!, $timeRange: TimeRange!) {
        node(id: $id) {
          ... on Project {
            traceTokenCountTimeSeries(timeRange: $timeRange) {
              data {
                promptTokenCount
                completionTokenCount
                totalTokenCount
                promptTokenCountDetails { tokenType tokenCount }
                completionTokenCountDetails { tokenType tokenCount }
              }
            }
            traceTokenCostTimeSeries(timeRange: $timeRange) {
              data { promptCost completionCost totalCost }
            }
            topModelsByCost(timeRange: $timeRange) { ...modelCost }
            topModelsByTokenCount(timeRange: $timeRange) { ...modelCost }
          }
        }
      }
      fragment modelCost on GenerativeModel {
        name
        costSummary {
          prompt { tokens cost }
          completion { tokens cost }
          total { tokens cost }
        }
      }
    """
    response = await gql_client.execute(
        query=query,
        variables={
            "id": str(GlobalID("Project", str(wrapper_rule_data.project.id))),
            "timeRange": {
                "start": (WRAPPER_RULE_START_TIME - timedelta(hours=1)).isoformat(),
                "end": (WRAPPER_RULE_START_TIME + timedelta(hours=1)).isoformat(),
            },
        },
    )
    assert not response.errors
    assert response.data is not None
    project = response.data["node"]

    [token_counts] = [
        point
        for point in project["traceTokenCountTimeSeries"]["data"]
        if point["totalTokenCount"] is not None
    ]
    assert token_counts == {
        "promptTokenCount": EXPECTED_PROMPT_TOKENS,
        "completionTokenCount": EXPECTED_COMPLETION_TOKENS,
        "totalTokenCount": EXPECTED_TOTAL_TOKENS,
        "promptTokenCountDetails": [{"tokenType": "input", "tokenCount": EXPECTED_PROMPT_TOKENS}],
        "completionTokenCountDetails": [
            {"tokenType": "output", "tokenCount": EXPECTED_COMPLETION_TOKENS}
        ],
    }

    [costs] = [
        point
        for point in project["traceTokenCostTimeSeries"]["data"]
        if point["totalCost"] is not None
    ]
    assert costs == {
        "promptCost": pytest.approx(EXPECTED_PROMPT_COST),
        "completionCost": pytest.approx(EXPECTED_COMPLETION_COST),
        "totalCost": pytest.approx(EXPECTED_TOTAL_COST),
    }

    for field in ("topModelsByCost", "topModelsByTokenCount"):
        [model] = project[field]
        assert model == {
            "name": "wrapper-rule-model",
            "costSummary": {
                "prompt": {
                    "tokens": EXPECTED_PROMPT_TOKENS,
                    "cost": pytest.approx(EXPECTED_PROMPT_COST),
                },
                "completion": {
                    "tokens": EXPECTED_COMPLETION_TOKENS,
                    "cost": pytest.approx(EXPECTED_COMPLETION_COST),
                },
                "total": {
                    "tokens": EXPECTED_TOTAL_TOKENS,
                    "cost": pytest.approx(EXPECTED_TOTAL_COST),
                },
            },
        }, field


async def test_experiment_cost_detail_entries_count_the_wrapped_call_once(
    gql_client: AsyncGraphQLClient,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    query = """
      query ($experimentId: ID!, $runId: ID!, $exampleId: ID!) {
        experiment: node(id: $experimentId) {
          ... on Experiment {
            costDetailSummaryEntries { ...entry }
          }
        }
        example: node(id: $exampleId) {
          ... on DatasetExample {
            experimentRepeatedRunGroups(experimentIds: [$experimentId]) {
              costDetailSummaryEntries { ...entry }
            }
          }
        }
        run: node(id: $runId) {
          ... on ExperimentRun {
            costDetailSummaryEntries { ...entry }
          }
        }
      }
      fragment entry on SpanCostDetailSummaryEntry {
        tokenType
        isPrompt
        value { tokens cost }
      }
    """
    data = wrapper_rule_data
    response = await gql_client.execute(
        query=query,
        variables={
            "experimentId": str(GlobalID("Experiment", str(data.base_experiment.id))),
            "runId": str(GlobalID("ExperimentRun", str(data.base_costed_run.id))),
            "exampleId": str(GlobalID("DatasetExample", str(data.costed_example.id))),
        },
    )
    assert not response.errors
    assert response.data is not None
    _assert_gql_details_counted_once(response.data["experiment"]["costDetailSummaryEntries"])
    _assert_gql_details_counted_once(response.data["run"]["costDetailSummaryEntries"])
    [group] = response.data["example"]["experimentRepeatedRunGroups"]
    _assert_gql_details_counted_once(group["costDetailSummaryEntries"])


async def test_compare_experiments_counts_the_wrapped_call_once_and_keeps_runs_without_costs(
    gql_client: AsyncGraphQLClient,
    wrapper_rule_data: WrapperRuleData,
) -> None:
    query = """
      query ($baseExperimentId: ID!, $compareExperimentIds: [ID!]!) {
        experimentRunMetricComparisons(
          baseExperimentId: $baseExperimentId
          compareExperimentIds: $compareExperimentIds
        ) {
          latency { ...counts }
          totalTokenCount { ...counts }
          promptTokenCount { ...counts }
          completionTokenCount { ...counts }
        }
      }
      fragment counts on ExperimentRunMetricComparison {
        numRunsImproved
        numRunsRegressed
        numRunsEqual
        numRunsWithoutComparison
      }
    """
    data = wrapper_rule_data
    response = await gql_client.execute(
        query=query,
        variables={
            "baseExperimentId": str(GlobalID("Experiment", str(data.base_experiment.id))),
            "compareExperimentIds": [str(GlobalID("Experiment", str(data.compare_experiment.id)))],
        },
    )
    assert not response.errors
    assert response.data is not None
    comparisons = response.data["experimentRunMetricComparisons"]
    # Both base runs are still there, the one without `span_costs` rows included.
    assert comparisons["latency"] == {
        "numRunsImproved": 0,
        "numRunsRegressed": 0,
        "numRunsEqual": 2,
        "numRunsWithoutComparison": 0,
    }
    # The costed run equals its compare run, which holds the counted totals in one span. The
    # run without costs has nothing to compare.
    for metric in ("totalTokenCount", "promptTokenCount", "completionTokenCount"):
        assert comparisons[metric] == {
            "numRunsImproved": 0,
            "numRunsRegressed": 0,
            "numRunsEqual": 1,
            "numRunsWithoutComparison": 1,
        }, metric
