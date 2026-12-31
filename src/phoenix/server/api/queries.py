import asyncio
import json
import logging
import os
import re
from collections import defaultdict
from datetime import datetime
from typing import Annotated, Any, Iterable, Iterator, Literal, Optional
from typing import cast as type_cast

import strawberry
from sqlalchemy import ColumnElement, String, and_, case, cast, exists, func, or_, select, text
from sqlalchemy.orm import joinedload, load_only, with_polymorphic
from sqlalchemy.sql.expression import tuple_
from sqlalchemy.sql.selectable import NamedFromClause
from starlette.authentication import UnauthenticatedUser
from strawberry import UNSET
from strawberry.relay import Connection, GlobalID, Node
from strawberry.scalars import JSON
from strawberry.types import Info
from typing_extensions import TypeAlias, assert_never

from phoenix.__generated__.classification_evaluator_configs import (
    ClassificationEvaluatorConfig as PydanticClassificationEvaluatorConfig,
)
from phoenix.config import (
    get_env_database_allocated_storage_capacity_gibibytes,
)
from phoenix.db import models
from phoenix.db.constants import DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID
from phoenix.db.helpers import (
    SupportedSQLDialect,
    pg_table_sizes_stmt,
    project_kind_expression,
)
from phoenix.db.lifecycle import DEFAULT_LISTED_PROJECT_KINDS
from phoenix.db.models import LatencyMs
from phoenix.db.types.annotation_configs import OptimizationDirection
from phoenix.db.types.model_provider import MODEL_TYPES
from phoenix.db.types.prompts import PromptMessageRole
from phoenix.server.agents.config import AgentsEnvConfig
from phoenix.server.agents.github import GITHUB_PAT_SECRET_KEY, decrypt_workspace_secret
from phoenix.server.api.agent_helpers import get_agent_session_owner_filter
from phoenix.server.api.auth import MSG_ADMIN_ONLY, IsAdmin, IsNotViewer
from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import BadRequest, NotFound, Unauthorized
from phoenix.server.api.extensions import RequireForwardPaginationExtension
from phoenix.server.api.helpers.chat_clients import (
    initialize_chat_clients,
)
from phoenix.server.api.helpers.client_registry import CLIENT_REGISTRY
from phoenix.server.api.helpers.experiment_run_filters import (
    ExperimentRunFilterConditionSyntaxError,
    compile_sqlalchemy_filter_condition,
    update_examples_query_with_filter_condition,
)
from phoenix.server.api.input_types.DatasetEvaluatorFilter import DatasetEvaluatorFilter
from phoenix.server.api.input_types.DatasetEvaluatorSort import DatasetEvaluatorSort
from phoenix.server.api.input_types.DatasetFilter import DatasetFilter
from phoenix.server.api.input_types.DatasetSort import DatasetSort
from phoenix.server.api.input_types.DecisionFilter import DecisionFilter
from phoenix.server.api.input_types.EvaluatorFilter import EvaluatorFilter
from phoenix.server.api.input_types.EvaluatorSort import EvaluatorSort
from phoenix.server.api.input_types.ModelClientOptionsInput import OpenAIApiType
from phoenix.server.api.input_types.PlaygroundEvaluatorInput import EvaluatorInputMappingInput
from phoenix.server.api.input_types.ProjectEvaluatorFilter import ProjectEvaluatorFilter
from phoenix.server.api.input_types.ProjectFilter import ProjectFilter
from phoenix.server.api.input_types.ProjectSort import ProjectColumn, ProjectSort
from phoenix.server.api.input_types.PromptFilter import PromptFilter
from phoenix.server.api.input_types.PromptTemplateOptions import PromptTemplateOptions
from phoenix.server.api.input_types.PromptVersionInput import PromptChatTemplateInput
from phoenix.server.api.input_types.TimeBinConfig import TimeBinConfig
from phoenix.server.api.input_types.TimeRange import TimeRange
from phoenix.server.api.types.AccessPolicy import AccessPolicy, to_gql_access_policy
from phoenix.server.api.types.AgentsConfig import AgentsConfig
from phoenix.server.api.types.AgentSession import AgentSession, to_gql_agent_session
from phoenix.server.api.types.AgentSkill import AgentSkill
from phoenix.server.api.types.AnnotationConfig import AnnotationConfig, to_gql_annotation_config
from phoenix.server.api.types.ClassificationEvaluatorConfig import (
    ClassificationEvaluatorConfig,
    EvaluatorCategory,
    EvaluatorInputDescriptor,
    EvaluatorScope,
)
from phoenix.server.api.types.Dataset import Dataset, dataset_evaluator_connection
from phoenix.server.api.types.DatasetExample import DatasetExample
from phoenix.server.api.types.DatasetLabel import DatasetLabel
from phoenix.server.api.types.DatasetSplit import DatasetSplit
from phoenix.server.api.types.Decision import (
    Decision,
    DecisionLabel,
    DecisionVersion,
    DecisionVersionTag,
)
from phoenix.server.api.types.EvaluationActivity import (
    EVALUATION_ACTIVITY_RETENTION_NOTE,
    EvaluationActivity,
    EvaluationActivityGrouping,
    resolve_evaluation_activity,
)
from phoenix.server.api.types.EvaluationQueue import EvaluationQueue
from phoenix.server.api.types.Evaluator import (
    BuiltInEvaluator,
    CodeEvaluator,
    DatasetEvaluator,
    DecisionEvaluator,
    Evaluator,
    EvaluatorKind,
    LLMEvaluator,
    ProjectEvaluator,
    to_gql_evaluator,
)
from phoenix.server.api.types.Experiment import Experiment
from phoenix.server.api.types.ExperimentComparison import (
    ExperimentComparison,
)
from phoenix.server.api.types.ExperimentJob import ExperimentJob
from phoenix.server.api.types.ExperimentRepeatedRunGroup import (
    ExperimentRepeatedRunGroup,
    parse_experiment_repeated_run_group_node_id,
)
from phoenix.server.api.types.ExperimentRun import ExperimentRun
from phoenix.server.api.types.ExperimentTag import ExperimentTag
from phoenix.server.api.types.GenerativeModel import GenerativeModel
from phoenix.server.api.types.GenerativeModelCustomProvider import (
    GenerativeModelCustomProvider,
)
from phoenix.server.api.types.GenerativeProvider import GenerativeProvider, GenerativeProviderKey
from phoenix.server.api.types.ModelCostManifest import (
    ModelCostManifest,
    to_gql_model_cost_manifest,
)
from phoenix.server.api.types.ModelType import ModelType
from phoenix.server.api.types.node import (
    from_global_id_with_expected_type,
    is_composite_global_id,
)
from phoenix.server.api.types.OAuth2Grant import OAuth2Grant
from phoenix.server.api.types.pagination import (
    ConnectionArgs,
    Cursor,
    CursorSortColumn,
    CursorSortColumnDataType,
    CursorString,
    connection_from_cursors_and_nodes,
    connection_from_list,
)
from phoenix.server.api.types.PermissionSet import PermissionSet, to_gql_permission_set
from phoenix.server.api.types.PlaygroundModel import PlaygroundModel
from phoenix.server.api.types.Project import Project, project_evaluator_connection
from phoenix.server.api.types.ProjectEvaluatorEvaluation import (
    ProjectEvaluatorEvaluation,
    load_project_evaluator_evaluation,
)
from phoenix.server.api.types.ProjectKind import ProjectKind
from phoenix.server.api.types.ProjectSession import ProjectSession
from phoenix.server.api.types.ProjectTraceRetentionPolicy import ProjectTraceRetentionPolicy
from phoenix.server.api.types.Prompt import Prompt
from phoenix.server.api.types.PromptLabel import PromptLabel
from phoenix.server.api.types.PromptVersion import PromptVersion, to_gql_prompt_version
from phoenix.server.api.types.PromptVersionTag import PromptVersionTag
from phoenix.server.api.types.PromptVersionTemplate import (
    ContentPart,
    PromptChatTemplate,
    PromptMessage,
    TextContentPart,
    TextContentValue,
    ToolCallContentPart,
    ToolCallContentValue,
    ToolCallFunction,
    ToolResultContentPart,
    ToolResultContentValue,
)
from phoenix.server.api.types.SandboxConfig import (
    SandboxBackendInfo,
    SandboxConfig,
    SandboxProvider,
    get_sandbox_backend_info,
)
from phoenix.server.api.types.SearchResult import SearchResult
from phoenix.server.api.types.Secret import Secret
from phoenix.server.api.types.ServerStatus import ServerStatus
from phoenix.server.api.types.SortDir import SortDir
from phoenix.server.api.types.Span import Span
from phoenix.server.api.types.SpanAnnotation import SpanAnnotation
from phoenix.server.api.types.SystemApiKey import SystemApiKey
from phoenix.server.api.types.Trace import Trace
from phoenix.server.api.types.TraceAnnotation import TraceAnnotation
from phoenix.server.api.types.User import User
from phoenix.server.api.types.UserApiKey import UserApiKey
from phoenix.server.api.types.UserGroup import UserGroup, to_gql_user_group
from phoenix.server.api.types.UserRole import UserRole
from phoenix.server.api.types.ValidationResult import ValidationResult
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.cost_tracking.apply_manifest import get_applied_manifest_version
from phoenix.server.evaluators.catalog import (
    get_classification_evaluator_configs,
)
from phoenix.server.evaluators.input_mapping import (
    apply_input_mapping,
    cast_template_variable_types,
    validate_template_variables,
)
from phoenix.server.evaluators.schemas import infer_input_schema_from_template
from phoenix.server.sandbox.types import SANDBOX_BACKEND_TYPES
from phoenix.utilities.template_formatters import TemplateFormatterError, get_template_formatter

logger = logging.getLogger(__name__)

initialize_chat_clients()


def _to_gql_classification_evaluator_config(
    config: PydanticClassificationEvaluatorConfig,
) -> ClassificationEvaluatorConfig:
    """Convert a generated config to the GraphQL shape shared by both config queries."""
    if config.optimization_direction == "maximize":
        optimization_direction = OptimizationDirection.MAXIMIZE
    elif config.optimization_direction == "minimize":
        optimization_direction = OptimizationDirection.MINIMIZE
    else:
        optimization_direction = OptimizationDirection.NONE

    gql_messages: list[PromptMessage] = []
    for message in config.messages:
        role_value = message.role.lower()
        if role_value == "user":
            role = PromptMessageRole.USER
        elif role_value == "system":
            role = PromptMessageRole.SYSTEM
        elif role_value in ("ai", "assistant"):
            role = PromptMessageRole.AI
        elif role_value == "tool":
            role = PromptMessageRole.TOOL
        else:
            role = PromptMessageRole.USER

        content = type_cast(
            list[ContentPart],
            [TextContentPart(text=TextContentValue(text=message.content))],
        )
        gql_messages.append(PromptMessage(role=role, content=content))

    inputs = (
        [
            EvaluatorInputDescriptor(
                name=input_name,
                description=input_descriptor.description,
            )
            for input_name, input_descriptor in config.inputs.items()
        ]
        if config.inputs is not None
        else None
    )
    return ClassificationEvaluatorConfig(
        name=config.name,
        description=config.description,
        optimization_direction=optimization_direction,
        messages=gql_messages,
        choices=JSON(config.choices),
        labels=config.labels,
        scope=EvaluatorScope(config.scope.value) if config.scope else None,
        recommended=config.recommended,
        category=EvaluatorCategory(config.category.value) if config.category else None,
        details=config.details,
        inputs=inputs,
        default_filter_condition=config.default_filter_condition,
        default_path_mapping=(
            JSON(config.default_path_mapping) if config.default_path_mapping is not None else None
        ),
    )


@strawberry.input
class ModelsInput:
    provider_key: Optional[GenerativeProviderKey] = None
    model_name: Optional[str] = None
    openai_api_type: Optional[OpenAIApiType] = None
    model_type: ModelType = ModelType.CHAT


@strawberry.type
class DbTableStats:
    table_name: str
    num_bytes: float


@strawberry.type
class ExperimentRunMetricComparison:
    num_runs_improved: int = strawberry.field(
        description=(
            "The number of runs in which the base experiment improved "
            "on the best run in any compare experiment."
        )
    )
    num_runs_regressed: int = strawberry.field(
        description=(
            "The number of runs in which the base experiment regressed "
            "on the best run in any compare experiment."
        )
    )
    num_runs_equal: int = strawberry.field(
        description=(
            "The number of runs in which the base experiment is equal to the best run "
            "in any compare experiment."
        )
    )
    num_total_runs: strawberry.Private[int]

    @strawberry.field(
        description=(
            "The number of runs in the base experiment that could not be compared, either because "
            "the base experiment run was missing a value or because all compare experiment runs "
            "were missing values."
        )
    )  # type: ignore[untyped-decorator]
    def num_runs_without_comparison(self) -> int:
        return (
            self.num_total_runs
            - self.num_runs_improved
            - self.num_runs_regressed
            - self.num_runs_equal
        )


@strawberry.type
class ExperimentRunMetricComparisons:
    latency: ExperimentRunMetricComparison
    total_token_count: ExperimentRunMetricComparison
    prompt_token_count: ExperimentRunMetricComparison
    completion_token_count: ExperimentRunMetricComparison
    total_cost: ExperimentRunMetricComparison
    prompt_cost: ExperimentRunMetricComparison
    completion_cost: ExperimentRunMetricComparison


@strawberry.type
class Query:
    @strawberry.field
    async def model_providers(self, info: Info[Context, None]) -> list[GenerativeProvider]:
        available_providers: list[GenerativeProviderKey] = []
        for model_type in MODEL_TYPES:
            for provider_key in CLIENT_REGISTRY.list_allowed_providers(
                info.context.allowed_provider_names, model_type=model_type
            ):
                if provider_key not in available_providers:
                    available_providers.append(provider_key)
        return [
            GenerativeProvider(
                name=provider_key.value,
                key=provider_key,
            )
            for provider_key in available_providers
        ]

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def generative_model_custom_providers(
        self,
        info: Info[Context, None],
        first: int,
        after: CursorString | None = UNSET,
    ) -> Connection[GenerativeModelCustomProvider]:
        page_size = first

        # Parse cursor for forward pagination
        after_cursor = Cursor.from_string(after) if after else None

        # Build query with ordering (descending by id)
        stmt = select(models.GenerativeModelCustomProvider).order_by(
            models.GenerativeModelCustomProvider.id.desc()
        )

        # Apply cursor filtering for forward pagination
        if after_cursor:
            # Get items with id < cursor.rowid (next items in desc order)
            stmt = stmt.where(models.GenerativeModelCustomProvider.id < after_cursor.rowid)

        # Fetch one extra item to check for next page
        stmt = stmt.limit(page_size + 1)

        async with info.context.db.read() as session:
            providers = (await session.scalars(stmt)).all()

        # Check for next page
        has_next_page = len(providers) > page_size
        if has_next_page:
            providers = providers[:page_size]

        # has_previous_page is True if we have an after cursor (we're not at the start)
        has_previous_page = after_cursor is not None

        # Convert ORM models to GraphQL types and create cursors
        cursors_and_nodes: list[tuple[Cursor, GenerativeModelCustomProvider]] = []

        for provider in providers:
            gql_provider = GenerativeModelCustomProvider(id=provider.id, db_record=provider)
            cursors_and_nodes.append((Cursor(rowid=provider.id), gql_provider))

        return connection_from_cursors_and_nodes(
            cursors_and_nodes=cursors_and_nodes,
            has_previous_page=has_previous_page,
            has_next_page=has_next_page,
        )

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def secrets(
        self,
        info: Info[Context, None],
        first: int,
        keys: list[str] | None = None,
        after: CursorString | None = UNSET,
    ) -> Connection[Secret]:
        page_size = first

        stmt = select(models.Secret).order_by(models.Secret.key)
        if keys:
            keys = list({k.strip() for k in keys if k.strip()})
            if keys:
                stmt = stmt.where(models.Secret.key.in_(keys))
        if after:
            stmt = stmt.where(models.Secret.key > after)
        stmt = stmt.limit(page_size + 1)
        async with info.context.db.read() as session:
            secrets = (await session.scalars(stmt)).all()

        has_next_page = len(secrets) > page_size
        if has_next_page:
            secrets = secrets[:page_size]
        has_previous_page = bool(after)
        cursors_and_nodes: list[tuple[str, Secret]] = []
        for secret in secrets:
            cursors_and_nodes.append((secret.key, Secret(id=secret.key, db_record=secret)))
        return connection_from_cursors_and_nodes(
            cursors_and_nodes=cursors_and_nodes,
            has_previous_page=has_previous_page,
            has_next_page=has_next_page,
        )

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def generative_models(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[GenerativeModel]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        async with info.context.db.read() as session:
            result = await session.scalars(
                select(models.GenerativeModel)
                .where(models.GenerativeModel.deleted_at.is_(None))
                .order_by(
                    models.GenerativeModel.is_built_in.asc(),  # display custom models first
                    models.GenerativeModel.provider.nullslast(),
                    models.GenerativeModel.name,
                    models.GenerativeModel.type,
                    models.GenerativeModel.id,
                )
            )
            data = [GenerativeModel(id=model.id, db_record=model) for model in result.unique()]
        return connection_from_list(data=data, args=args)

    @strawberry.field(
        description=(
            "The model cost manifest that the built-in models and token prices were last "
            "synced from, or null if none has been applied."
        ),
    )  # type: ignore
    async def model_cost_manifest(self, info: Info[Context, None]) -> Optional[ModelCostManifest]:
        async with info.context.db.read() as session:
            marker = await get_applied_manifest_version(session)
        if marker is None:
            return None
        return to_gql_model_cost_manifest(marker)

    @strawberry.field
    async def playground_models(
        self, info: Info[Context, None], input: Optional[ModelsInput] = None
    ) -> list[PlaygroundModel]:
        if input is not None and input.model_type is ModelType.DECISION:
            return [
                PlaygroundModel(
                    name_value=model_name,
                    provider_key_value=provider_key,
                    model_type=ModelType.DECISION,
                )
                for provider_key in CLIENT_REGISTRY.list_allowed_providers(
                    info.context.allowed_provider_names, model_type="DECISION"
                )
                if input.provider_key is None or input.provider_key is provider_key
                for model_name in CLIENT_REGISTRY.list_models(provider_key, model_type="DECISION")
            ]
        if input is not None and input.provider_key is not None:
            supported_model_names = CLIENT_REGISTRY.list_models(
                input.provider_key, model_type="CHAT"
            )
            supported_models = [
                PlaygroundModel(name_value=model_name, provider_key_value=input.provider_key)
                for model_name in supported_model_names
            ]
            return supported_models

        registered_models = CLIENT_REGISTRY.list_all_models(model_type="CHAT")
        all_models: list[PlaygroundModel] = []
        for provider_key, model_name in registered_models:
            if model_name is not None and provider_key is not None:
                all_models.append(
                    PlaygroundModel(name_value=model_name, provider_key_value=provider_key)
                )
        return all_models

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()], permission_classes=[IsAdmin]
    )  # type: ignore
    async def users(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[User]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = (
            select(models.User)
            .join(models.UserRole)
            .where(models.UserRole.name != "SYSTEM")
            .order_by(models.User.email)
            .options(joinedload(models.User.role))
        )
        async with info.context.db.read() as session:
            users = await session.stream_scalars(stmt)
            data = [User(id=user.id, db_record=user) async for user in users]
        return connection_from_list(data=data, args=args)

    @strawberry.field
    async def user_roles(
        self,
        info: Info[Context, None],
    ) -> list[UserRole]:
        async with info.context.db.read() as session:
            roles = await session.scalars(
                select(models.UserRole).where(models.UserRole.name != "SYSTEM")
            )
        return [
            UserRole(
                id_attr=role.id,
                name=role.name,
            )
            for role in roles
        ]

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()], permission_classes=[IsAdmin]
    )  # type: ignore
    async def access_policies(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[AccessPolicy]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.AccessPolicy).order_by(models.AccessPolicy.id)
        async with info.context.db.read() as session:
            access_policies = await session.stream_scalars(stmt)
            data = [to_gql_access_policy(access_policy) async for access_policy in access_policies]
        return connection_from_list(data=data, args=args)

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()], permission_classes=[IsAdmin]
    )  # type: ignore
    async def permission_sets(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[PermissionSet]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.PermissionSet).order_by(models.PermissionSet.id)
        async with info.context.db.read() as session:
            permission_sets = await session.stream_scalars(stmt)
            data = [
                to_gql_permission_set(permission_set) async for permission_set in permission_sets
            ]
        return connection_from_list(data=data, args=args)

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()], permission_classes=[IsAdmin]
    )  # type: ignore
    async def user_groups(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[UserGroup]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.UserGroup).order_by(models.UserGroup.id)
        async with info.context.db.read() as session:
            user_groups = await session.stream_scalars(stmt)
            data = [to_gql_user_group(user_group) async for user_group in user_groups]
        return connection_from_list(data=data, args=args)

    @strawberry.field(permission_classes=[IsAdmin])  # type: ignore
    async def user_api_keys(self, info: Info[Context, None]) -> list[UserApiKey]:
        stmt = (
            select(models.ApiKey)
            .join(models.User)
            .join(models.UserRole)
            .where(models.UserRole.name != "SYSTEM")
        )
        async with info.context.db.read() as session:
            api_keys = await session.scalars(stmt)
        return [UserApiKey(id=api_key.id, db_record=api_key) for api_key in api_keys]

    @strawberry.field(permission_classes=[IsAdmin])  # type: ignore
    async def oauth2_grants(self, info: Info[Context, None]) -> list[OAuth2Grant]:
        async with info.context.db.read() as session:
            grants = await session.scalars(
                select(models.OAuth2Grant)
                .where(models.OAuth2Grant.revoked_at.is_(None))
                .options(joinedload(models.OAuth2Grant.client))
                .order_by(models.OAuth2Grant.last_used_at.desc().nullslast())
            )
        return [OAuth2Grant(id=grant.id, db_record=grant) for grant in grants]

    @strawberry.field(permission_classes=[IsAdmin])  # type: ignore
    async def system_api_keys(self, info: Info[Context, None]) -> list[SystemApiKey]:
        stmt = (
            select(models.ApiKey)
            .join(models.User)
            .join(models.UserRole)
            .where(models.UserRole.name == "SYSTEM")
        )
        async with info.context.db.read() as session:
            api_keys = await session.scalars(stmt)
        return [SystemApiKey(id=api_key.id, db_record=api_key) for api_key in api_keys]

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def projects(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        sort: Optional[ProjectSort] = UNSET,
        filter: Optional[ProjectFilter] = UNSET,
    ) -> Connection[Project]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        projects_query = select(models.Project)

        if sort and sort.col is ProjectColumn.endTime:
            # For end time sorting, we need to use a correlated subquery
            # The end_time comes from the Trace model, and we need to get the max end_time for
            # each project
            end_time_subq = (
                select(func.max(models.Trace.start_time))
                .where(models.Trace.project_rowid == models.Project.id)
                .scalar_subquery()
            )
            projects_query = projects_query.order_by(
                end_time_subq.desc().nullslast()
                if sort.dir is SortDir.desc
                else end_time_subq.asc().nullslast(),
                models.Project.id.desc(),
            )
        elif sort:
            sort_col = getattr(models.Project, sort.col.value)
            projects_query = projects_query.order_by(
                sort_col.desc() if sort.dir is SortDir.desc else sort_col.asc()
            )
        if filter and filter.col and filter.value:
            projects_query = projects_query.where(
                getattr(models.Project, filter.col.value).ilike(f"%{filter.value}%")
            )
        kinds = [ProjectKind.STANDARD, ProjectKind.PLAYGROUND]
        if filter and isinstance(filter.kinds, list):
            kinds = filter.kinds
        projects_query = projects_query.where(
            models.Project.deleted_at.is_(None),
            project_kind_expression().in_([kind.value for kind in kinds]),
        )
        async with info.context.db.read() as session:
            projects = await session.stream_scalars(projects_query)
            data = [Project(id=project.id, db_record=project) async for project in projects]
        return connection_from_list(data=data, args=args)

    @strawberry.field
    def projects_last_updated_at(self, info: Info[Context, None]) -> Optional[datetime]:
        return info.context.last_updated_at.get(models.Project)

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def datasets(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        sort: Optional[DatasetSort] = UNSET,
        filter: Optional[DatasetFilter] = UNSET,
    ) -> Connection[Dataset]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.Dataset)
        if sort:
            sort_col = getattr(models.Dataset, sort.col.value)
            stmt = stmt.order_by(sort_col.desc() if sort.dir is SortDir.desc else sort_col.asc())
        if filter:
            # Apply name filter
            if filter.col and filter.value:
                stmt = stmt.where(
                    getattr(models.Dataset, filter.col.value).ilike(f"%{filter.value}%")
                )

            # Apply label filter
            if filter.filter_labels and filter.filter_labels is not UNSET:
                label_rowids = []
                for label_id in filter.filter_labels:
                    try:
                        label_rowid = from_global_id_with_expected_type(
                            global_id=GlobalID.from_id(label_id),
                            expected_type_name="DatasetLabel",
                        )
                        label_rowids.append(label_rowid)
                    except ValueError:
                        continue  # Skip invalid label IDs

                if label_rowids:
                    # Join with the junction table to filter by labels
                    stmt = (
                        stmt.join(
                            models.DatasetsDatasetLabel,
                            models.Dataset.id == models.DatasetsDatasetLabel.dataset_id,
                        )
                        .where(models.DatasetsDatasetLabel.dataset_label_id.in_(label_rowids))
                        .distinct()
                    )
        async with info.context.db.read() as session:
            datasets = await session.scalars(stmt)
        return connection_from_list(
            data=[Dataset(id=dataset.id, db_record=dataset) for dataset in datasets], args=args
        )

    @strawberry.field
    def datasets_last_updated_at(self, info: Info[Context, None]) -> Optional[datetime]:
        return info.context.last_updated_at.get(models.Dataset)

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def compare_experiments(
        self,
        info: Info[Context, None],
        base_experiment_id: GlobalID,
        compare_experiment_ids: list[GlobalID],
        first: int,
        after: Optional[CursorString] = UNSET,
        filter_condition: Optional[str] = UNSET,
    ) -> Connection[ExperimentComparison]:
        if base_experiment_id in compare_experiment_ids:
            raise BadRequest("Compare experiment IDs cannot contain the base experiment ID")
        if len(set(compare_experiment_ids)) < len(compare_experiment_ids):
            raise BadRequest("Compare experiment IDs must be unique")

        try:
            base_experiment_rowid = from_global_id_with_expected_type(
                base_experiment_id, models.Experiment.__name__
            )
        except ValueError:
            raise BadRequest(f"Invalid base experiment ID: {base_experiment_id}")

        compare_experiment_rowids = []
        for compare_experiment_id in compare_experiment_ids:
            try:
                compare_experiment_rowids.append(
                    from_global_id_with_expected_type(
                        compare_experiment_id, models.Experiment.__name__
                    )
                )
            except ValueError:
                raise BadRequest(f"Invalid compare experiment ID: {compare_experiment_id}")

        experiment_rowids = [base_experiment_rowid, *compare_experiment_rowids]

        cursor = Cursor.from_string(after) if after else None
        page_size = first

        async with info.context.db.read() as session:
            experiments = (
                await session.scalars(
                    select(
                        models.Experiment,
                    )
                    .where(models.Experiment.id.in_(experiment_rowids))
                    .options(
                        load_only(
                            models.Experiment.dataset_id, models.Experiment.dataset_version_id
                        )
                    )
                )
            ).all()

            if not experiments or len(experiments) < len(experiment_rowids):
                raise NotFound("Unable to resolve one or more experiment IDs.")
            num_datasets = len(set(experiment.dataset_id for experiment in experiments))
            if num_datasets > 1:
                raise BadRequest("Experiments must belong to the same dataset.")
            base_experiment = next(
                experiment for experiment in experiments if experiment.id == base_experiment_rowid
            )

            # Use ExperimentDatasetExample to pull down examples.
            # Splits are mutable and should not be used for comparison.
            # The comparison should only occur against examples which were assigned to the same
            # splits at the time of execution of the ExperimentRun.
            examples_query = (
                select(models.DatasetExample)
                .join(models.ExperimentDatasetExample)
                .where(models.ExperimentDatasetExample.experiment_id == base_experiment_rowid)
                .order_by(models.DatasetExample.id.asc())
                .limit(page_size + 1)
            )

            if cursor is not None:
                examples_query = examples_query.where(models.DatasetExample.id > cursor.rowid)

            if filter_condition:
                examples_query = update_examples_query_with_filter_condition(
                    query=examples_query,
                    filter_condition=filter_condition,
                    experiment_ids=experiment_rowids,
                )

            examples = (await session.scalars(examples_query)).all()
            has_next_page = len(examples) > page_size
            examples = examples[:page_size]

            ExampleID: TypeAlias = int
            ExperimentID: TypeAlias = int
            runs: defaultdict[ExampleID, defaultdict[ExperimentID, list[models.ExperimentRun]]] = (
                defaultdict(lambda: defaultdict(list))
            )
            async for run in await session.stream_scalars(
                select(models.ExperimentRun)
                .where(
                    and_(
                        models.ExperimentRun.dataset_example_id.in_(
                            example.id for example in examples
                        ),
                        models.ExperimentRun.experiment_id.in_(experiment_rowids),
                    )
                )
                .options(joinedload(models.ExperimentRun.trace).load_only(models.Trace.trace_id))
                .order_by(
                    models.ExperimentRun.repetition_number.asc()
                )  # repetitions are not currently implemented, but this ensures that the repetitions will be properly ordered once implemented # noqa: E501
            ):
                runs[run.dataset_example_id][run.experiment_id].append(run)

        cursors_and_nodes = []
        for example in examples:
            repeated_run_groups = []
            for experiment_id in experiment_rowids:
                repeated_run_groups.append(
                    ExperimentRepeatedRunGroup(
                        experiment_rowid=experiment_id,
                        dataset_example_rowid=example.id,
                        cached_runs=[
                            ExperimentRun(id=run.id, db_record=run)
                            for run in sorted(
                                runs[example.id][experiment_id],
                                key=lambda run: run.repetition_number,
                            )
                        ],
                    )
                )
            experiment_comparison = ExperimentComparison(
                id_attr=example.id,
                example=DatasetExample(
                    id=example.id,
                    db_record=example,
                    version_id=base_experiment.dataset_version_id,
                ),
                repeated_run_groups=repeated_run_groups,
            )
            cursors_and_nodes.append((Cursor(rowid=example.id), experiment_comparison))

        return connection_from_cursors_and_nodes(
            cursors_and_nodes=cursors_and_nodes,
            has_previous_page=False,  # set to false since we are only doing forward pagination (https://relay.dev/graphql/connections.htm#sec-undefined.PageInfo.Fields) # noqa: E501
            has_next_page=has_next_page,
        )

    @strawberry.field
    async def experiment_run_metric_comparisons(
        self,
        info: Info[Context, None],
        base_experiment_id: GlobalID,
        compare_experiment_ids: list[GlobalID],
    ) -> ExperimentRunMetricComparisons:
        if base_experiment_id in compare_experiment_ids:
            raise BadRequest("Compare experiment IDs cannot contain the base experiment ID")
        if not compare_experiment_ids:
            raise BadRequest("At least one compare experiment ID must be provided")
        if len(set(compare_experiment_ids)) < len(compare_experiment_ids):
            raise BadRequest("Compare experiment IDs must be unique")

        try:
            base_experiment_rowid = from_global_id_with_expected_type(
                base_experiment_id, models.Experiment.__name__
            )
        except ValueError:
            raise BadRequest(f"Invalid base experiment ID: {base_experiment_id}")

        compare_experiment_rowids = []
        for compare_experiment_id in compare_experiment_ids:
            try:
                compare_experiment_rowids.append(
                    from_global_id_with_expected_type(
                        compare_experiment_id, models.Experiment.__name__
                    )
                )
            except ValueError:
                raise BadRequest(f"Invalid compare experiment ID: {compare_experiment_id}")

        # Each run's tokens and cost are the sum over the spans of its trace. Both sides are then
        # reduced to their best run per example in the same way, so identical experiments compare
        # as equal however many spans a trace has and however many repetitions were run.
        run_metrics = (
            select(
                models.ExperimentRun.id.label("run_id"),
                models.ExperimentRun.experiment_id.label("experiment_id"),
                models.ExperimentRun.dataset_example_id.label("dataset_example_id"),
                LatencyMs(models.ExperimentRun.start_time, models.ExperimentRun.end_time).label(
                    "latency_ms"
                ),
                func.sum(models.SpanCost.total_tokens).label("total_tokens"),
                func.sum(models.SpanCost.prompt_tokens).label("prompt_tokens"),
                func.sum(models.SpanCost.completion_tokens).label("completion_tokens"),
                func.sum(models.SpanCost.total_cost).label("total_cost"),
                func.sum(models.SpanCost.prompt_cost).label("prompt_cost"),
                func.sum(models.SpanCost.completion_cost).label("completion_cost"),
            )
            .select_from(models.ExperimentRun)
            .join(
                models.Trace,
                onclause=models.ExperimentRun.trace_id == models.Trace.trace_id,
                isouter=True,
            )
            .join(
                models.SpanCost,
                onclause=models.Trace.id == models.SpanCost.trace_rowid,
                isouter=True,
            )
            .where(
                models.ExperimentRun.experiment_id.in_(
                    [base_experiment_rowid, *compare_experiment_rowids]
                )
            )
            .group_by(models.ExperimentRun.id)
            .subquery()
            .alias("run_metrics")
        )

        def best_run_per_example(*, compare: bool, alias: str) -> NamedFromClause:
            experiment_filter = (
                run_metrics.c.experiment_id.in_(compare_experiment_rowids)
                if compare
                else run_metrics.c.experiment_id == base_experiment_rowid
            )
            return (
                select(
                    run_metrics.c.dataset_example_id,
                    func.min(run_metrics.c.latency_ms).label("min_latency_ms"),
                    func.min(run_metrics.c.total_tokens).label("min_total_tokens"),
                    func.min(run_metrics.c.prompt_tokens).label("min_prompt_tokens"),
                    func.min(run_metrics.c.completion_tokens).label("min_completion_tokens"),
                    func.min(run_metrics.c.total_cost).label("min_total_cost"),
                    func.min(run_metrics.c.prompt_cost).label("min_prompt_cost"),
                    func.min(run_metrics.c.completion_cost).label("min_completion_cost"),
                )
                .where(experiment_filter)
                .group_by(run_metrics.c.dataset_example_id)
                .subquery()
                .alias(alias)
            )

        base_experiment_runs = best_run_per_example(compare=False, alias="base_experiment_runs")
        compare_experiment_runs = best_run_per_example(compare=True, alias="comp_exp_run_mins")
        base_experiment_run_latency = base_experiment_runs.c.min_latency_ms

        comparisons_query = (
            select(
                func.count().label("num_base_experiment_runs"),
                _comparison_count_expression(
                    base_column=base_experiment_run_latency,
                    compare_column=compare_experiment_runs.c.min_latency_ms,
                    optimization_direction="minimize",
                    comparison_type="improvement",
                ).label("num_latency_improved"),
                _comparison_count_expression(
                    base_column=base_experiment_run_latency,
                    compare_column=compare_experiment_runs.c.min_latency_ms,
                    optimization_direction="minimize",
                    comparison_type="regression",
                ).label("num_latency_regressed"),
                _comparison_count_expression(
                    base_column=base_experiment_run_latency,
                    compare_column=compare_experiment_runs.c.min_latency_ms,
                    optimization_direction="minimize",
                    comparison_type="equality",
                ).label("num_latency_is_equal"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_total_tokens,
                    compare_column=compare_experiment_runs.c.min_total_tokens,
                    optimization_direction="minimize",
                    comparison_type="improvement",
                ).label("num_total_token_count_improved"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_total_tokens,
                    compare_column=compare_experiment_runs.c.min_total_tokens,
                    optimization_direction="minimize",
                    comparison_type="regression",
                ).label("num_total_token_count_regressed"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_total_tokens,
                    compare_column=compare_experiment_runs.c.min_total_tokens,
                    optimization_direction="minimize",
                    comparison_type="equality",
                ).label("num_total_token_count_is_equal"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_prompt_tokens,
                    compare_column=compare_experiment_runs.c.min_prompt_tokens,
                    optimization_direction="minimize",
                    comparison_type="improvement",
                ).label("num_prompt_token_count_improved"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_prompt_tokens,
                    compare_column=compare_experiment_runs.c.min_prompt_tokens,
                    optimization_direction="minimize",
                    comparison_type="regression",
                ).label("num_prompt_token_count_regressed"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_prompt_tokens,
                    compare_column=compare_experiment_runs.c.min_prompt_tokens,
                    optimization_direction="minimize",
                    comparison_type="equality",
                ).label("num_prompt_token_count_is_equal"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_completion_tokens,
                    compare_column=compare_experiment_runs.c.min_completion_tokens,
                    optimization_direction="minimize",
                    comparison_type="improvement",
                ).label("num_completion_token_count_improved"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_completion_tokens,
                    compare_column=compare_experiment_runs.c.min_completion_tokens,
                    optimization_direction="minimize",
                    comparison_type="regression",
                ).label("num_completion_token_count_regressed"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_completion_tokens,
                    compare_column=compare_experiment_runs.c.min_completion_tokens,
                    optimization_direction="minimize",
                    comparison_type="equality",
                ).label("num_completion_token_count_is_equal"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_total_cost,
                    compare_column=compare_experiment_runs.c.min_total_cost,
                    optimization_direction="minimize",
                    comparison_type="improvement",
                ).label("num_total_cost_improved"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_total_cost,
                    compare_column=compare_experiment_runs.c.min_total_cost,
                    optimization_direction="minimize",
                    comparison_type="regression",
                ).label("num_total_cost_regressed"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_total_cost,
                    compare_column=compare_experiment_runs.c.min_total_cost,
                    optimization_direction="minimize",
                    comparison_type="equality",
                ).label("num_total_cost_is_equal"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_prompt_cost,
                    compare_column=compare_experiment_runs.c.min_prompt_cost,
                    optimization_direction="minimize",
                    comparison_type="improvement",
                ).label("num_prompt_cost_improved"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_prompt_cost,
                    compare_column=compare_experiment_runs.c.min_prompt_cost,
                    optimization_direction="minimize",
                    comparison_type="regression",
                ).label("num_prompt_cost_regressed"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_prompt_cost,
                    compare_column=compare_experiment_runs.c.min_prompt_cost,
                    optimization_direction="minimize",
                    comparison_type="equality",
                ).label("num_prompt_cost_is_equal"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_completion_cost,
                    compare_column=compare_experiment_runs.c.min_completion_cost,
                    optimization_direction="minimize",
                    comparison_type="improvement",
                ).label("num_completion_cost_improved"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_completion_cost,
                    compare_column=compare_experiment_runs.c.min_completion_cost,
                    optimization_direction="minimize",
                    comparison_type="regression",
                ).label("num_completion_cost_regressed"),
                _comparison_count_expression(
                    base_column=base_experiment_runs.c.min_completion_cost,
                    compare_column=compare_experiment_runs.c.min_completion_cost,
                    optimization_direction="minimize",
                    comparison_type="equality",
                ).label("num_completion_cost_is_equal"),
            )
            .select_from(base_experiment_runs)
            .join(
                compare_experiment_runs,
                onclause=base_experiment_runs.c.dataset_example_id
                == compare_experiment_runs.c.dataset_example_id,
                isouter=True,
            )
        )

        async with info.context.db.read() as session:
            result = (await session.execute(comparisons_query)).first()
        assert result is not None

        return ExperimentRunMetricComparisons(
            latency=ExperimentRunMetricComparison(
                num_runs_improved=result.num_latency_improved,
                num_runs_regressed=result.num_latency_regressed,
                num_runs_equal=result.num_latency_is_equal,
                num_total_runs=result.num_base_experiment_runs,
            ),
            total_token_count=ExperimentRunMetricComparison(
                num_runs_improved=result.num_total_token_count_improved,
                num_runs_regressed=result.num_total_token_count_regressed,
                num_runs_equal=result.num_total_token_count_is_equal,
                num_total_runs=result.num_base_experiment_runs,
            ),
            prompt_token_count=ExperimentRunMetricComparison(
                num_runs_improved=result.num_prompt_token_count_improved,
                num_runs_regressed=result.num_prompt_token_count_regressed,
                num_runs_equal=result.num_prompt_token_count_is_equal,
                num_total_runs=result.num_base_experiment_runs,
            ),
            completion_token_count=ExperimentRunMetricComparison(
                num_runs_improved=result.num_completion_token_count_improved,
                num_runs_regressed=result.num_completion_token_count_regressed,
                num_runs_equal=result.num_completion_token_count_is_equal,
                num_total_runs=result.num_base_experiment_runs,
            ),
            total_cost=ExperimentRunMetricComparison(
                num_runs_improved=result.num_total_cost_improved,
                num_runs_regressed=result.num_total_cost_regressed,
                num_runs_equal=result.num_total_cost_is_equal,
                num_total_runs=result.num_base_experiment_runs,
            ),
            prompt_cost=ExperimentRunMetricComparison(
                num_runs_improved=result.num_prompt_cost_improved,
                num_runs_regressed=result.num_prompt_cost_regressed,
                num_runs_equal=result.num_prompt_cost_is_equal,
                num_total_runs=result.num_base_experiment_runs,
            ),
            completion_cost=ExperimentRunMetricComparison(
                num_runs_improved=result.num_completion_cost_improved,
                num_runs_regressed=result.num_completion_cost_regressed,
                num_runs_equal=result.num_completion_cost_is_equal,
                num_total_runs=result.num_base_experiment_runs,
            ),
        )

    @strawberry.field
    async def validate_experiment_run_filter_condition(
        self,
        condition: str,
        experiment_ids: list[GlobalID],
    ) -> ValidationResult:
        try:
            compile_sqlalchemy_filter_condition(
                filter_condition=condition,
                experiment_ids=[
                    from_global_id_with_expected_type(experiment_id, models.Experiment.__name__)
                    for experiment_id in experiment_ids
                ],
            )
            return ValidationResult(
                is_valid=True,
                error_message=None,
            )
        except ExperimentRunFilterConditionSyntaxError as error:
            return ValidationResult(
                is_valid=False,
                error_message=str(error),
            )

    @strawberry.field
    async def node(self, id: strawberry.ID, info: Info[Context, None]) -> Node:
        if is_composite_global_id(id):
            try:
                experiment_rowid, dataset_example_rowid = (
                    parse_experiment_repeated_run_group_node_id(id)
                )
            except Exception:
                raise NotFound(f"Unknown node: {id}")
            return ExperimentRepeatedRunGroup(
                experiment_rowid=experiment_rowid,
                dataset_example_rowid=dataset_example_rowid,
            )

        try:
            global_id = GlobalID.from_id(id)
        except ValueError:
            raise NotFound(f"Unknown node: {id}") from None
        type_name = global_id.type_name
        if type_name == Secret.__name__:
            secret = await info.context.data_loaders.secrets.load(global_id.node_id)
            if secret is None:
                raise NotFound(f"Unknown node: {id}")
            return Secret(id=secret.key, db_record=secret)
        if type_name == SandboxProvider.__name__:
            backend_type = global_id.node_id
            if backend_type not in SANDBOX_BACKEND_TYPES:
                raise NotFound(f"Unknown sandbox backend type: {backend_type}")
            return SandboxProvider(id=backend_type)
        if type_name == ProjectEvaluatorEvaluation.__name__:
            return await load_project_evaluator_evaluation(info, global_id.node_id)
        try:
            node_id = int(global_id.node_id)
        except ValueError:
            raise BadRequest(
                f"Invalid node id: {id}. The id of a {type_name} node must be an integer, "
                f"but got: {global_id.node_id}"
            ) from None
        if type_name == "Dimension" or type_name == "EmbeddingDimension":
            raise NotFound(f"Unknown node type: {type_name}")
        if type_name == Project.__name__:
            async with info.context.db.read() as session:
                if project_record := await session.scalar(
                    select(models.Project).where(
                        models.Project.id == node_id,
                        models.Project.deleted_at.is_(None),
                    )
                ):
                    return Project(id=node_id, db_record=project_record)
                raise NotFound(f"Unknown node: {id}")
        elif type_name == Trace.__name__:
            await _raise_if_in_deleted_project(info, type_name, node_id, id)
            return Trace(id=node_id)
        elif type_name == Span.__name__:
            await _raise_if_in_deleted_project(info, type_name, node_id, id)
            return Span(id=node_id)
        elif type_name == Dataset.__name__:
            return Dataset(id=node_id)
        elif type_name == DatasetExample.__name__:
            return DatasetExample(id=node_id)
        elif type_name == DatasetSplit.__name__:
            return DatasetSplit(id=node_id)
        elif type_name == Experiment.__name__:
            return Experiment(id=node_id)
        elif type_name == ExperimentRun.__name__:
            return ExperimentRun(id=node_id)
        elif type_name == ExperimentJob.__name__:
            return ExperimentJob(id=node_id)
        elif type_name == ExperimentTag.__name__:
            return ExperimentTag(id=node_id)
        elif type_name == User.__name__:
            if int((user := info.context.user).identity) != node_id and not user.is_admin:
                raise Unauthorized(MSG_ADMIN_ONLY)
            return User(id=node_id)
        elif type_name in (
            AccessPolicy.__name__,
            PermissionSet.__name__,
            UserGroup.__name__,
        ):
            if not IsAdmin().has_permission(None, info):
                raise Unauthorized(MSG_ADMIN_ONLY)
            table: type[models.HasId] = {
                AccessPolicy.__name__: models.AccessPolicy,
                PermissionSet.__name__: models.PermissionSet,
                UserGroup.__name__: models.UserGroup,
            }[type_name]
            async with info.context.db.read() as session:
                if await session.get(table, node_id) is None:
                    raise NotFound(f"Unknown node: {id}")
            if type_name == AccessPolicy.__name__:
                return AccessPolicy(id=node_id)
            if type_name == PermissionSet.__name__:
                return PermissionSet(id=node_id)
            return UserGroup(id=node_id)
        elif type_name == ProjectSession.__name__:
            await _raise_if_in_deleted_project(info, type_name, node_id, id)
            return ProjectSession(id=node_id)
        elif type_name == OAuth2Grant.__name__:
            return OAuth2Grant(id=node_id)
        elif type_name == AgentSession.__name__:
            return AgentSession(id=node_id)
        elif type_name == Prompt.__name__:
            return Prompt(id=node_id)
        elif type_name == PromptVersion.__name__:
            async with info.context.db.read() as session:
                if orm_prompt_version := await session.scalar(
                    select(models.PromptVersion).where(models.PromptVersion.id == node_id)
                ):
                    return to_gql_prompt_version(orm_prompt_version)
                else:
                    raise NotFound(f"Unknown prompt version: {id}")
        elif type_name == DecisionLabel.__name__:
            return DecisionLabel(id=node_id)
        elif type_name == PromptLabel.__name__:
            return PromptLabel(id=node_id)
        elif type_name == PromptVersionTag.__name__:
            return PromptVersionTag(id=node_id)
        elif type_name == Decision.__name__:
            return Decision(id=node_id)
        elif type_name == DecisionVersionTag.__name__:
            return DecisionVersionTag(id=node_id)
        elif type_name == DecisionVersion.__name__:
            return await _decision_node(info, type_name, node_id, id)
        elif type_name == ProjectTraceRetentionPolicy.__name__:
            return ProjectTraceRetentionPolicy(id=node_id)
        elif type_name == SpanAnnotation.__name__:
            await _raise_if_in_deleted_project(info, type_name, node_id, id)
            return SpanAnnotation(id=node_id)
        elif type_name == TraceAnnotation.__name__:
            await _raise_if_in_deleted_project(info, type_name, node_id, id)
            return TraceAnnotation(id=node_id)
        elif type_name == GenerativeModel.__name__:
            return GenerativeModel(id=node_id)
        elif type_name == DecisionEvaluator.__name__:
            return DecisionEvaluator(id=node_id)
        elif type_name == LLMEvaluator.__name__:
            return LLMEvaluator(id=node_id)
        elif type_name == CodeEvaluator.__name__:
            return CodeEvaluator(id=node_id)
        elif type_name == BuiltInEvaluator.__name__:
            return BuiltInEvaluator(id=node_id)
        elif type_name == DatasetEvaluator.__name__:
            async with info.context.db.read() as session:
                if dataset_evaluator_record := await session.scalar(
                    select(models.DatasetEvaluators).where(
                        models.DatasetEvaluators.id == node_id,
                        models.DatasetEvaluators.deleted_at.is_(None),
                    )
                ):
                    return DatasetEvaluator(id=node_id, db_record=dataset_evaluator_record)
                raise NotFound(f"Unknown dataset evaluator: {id}")
        elif type_name == ProjectEvaluator.__name__:
            async with info.context.db.read() as session:
                if project_evaluator_record := await session.scalar(
                    select(models.ProjectEvaluator).where(
                        models.ProjectEvaluator.id == node_id,
                        models.ProjectEvaluator.deleted_at.is_(None),
                    )
                ):
                    return ProjectEvaluator(id=node_id, db_record=project_evaluator_record)
                else:
                    raise NotFound(f"Unknown project evaluator: {id}")
        elif type_name == SandboxConfig.__name__:
            return SandboxConfig(id=node_id)
        if type_name == GenerativeModelCustomProvider.__name__:
            return GenerativeModelCustomProvider(id=node_id)
        raise NotFound(f"Unknown node type: {type_name}")

    @strawberry.field
    async def viewer(self, info: Info[Context, None]) -> Optional[User]:
        request = info.context.get_request()
        try:
            user = request.user
        except AssertionError:
            return None
        if isinstance(user, UnauthenticatedUser):
            return None
        return User(id=int(user.identity))

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()],
        description="Saved decisions, newest first.",
    )  # type: ignore
    async def decisions(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        filter: Optional[DecisionFilter] = UNSET,
        label_ids: Optional[list[GlobalID]] = UNSET,
    ) -> Connection[Decision]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.Decision).order_by(
            models.Decision.created_at.desc(), models.Decision.id.desc()
        )
        if filter:
            # Cast the Identifier column to String for ilike, as prompts do
            stmt = stmt.where(cast(models.Decision.name, String).ilike(f"%{filter.value}%"))
        if label_ids:
            try:
                ids = [
                    from_global_id_with_expected_type(label_id, "DecisionLabel")
                    for label_id in label_ids
                ]
            except ValueError as error:
                raise BadRequest(str(error)) from error
            stmt = stmt.where(
                models.Decision.id.in_(
                    select(models.DecisionDecisionLabel.decision_id).where(
                        models.DecisionDecisionLabel.decision_label_id.in_(ids)
                    )
                )
            )
        async with info.context.db.read() as session:
            decisions = (await session.scalars(stmt)).all()
        return connection_from_list(
            data=[Decision(id=decision.id, db_record=decision) for decision in decisions],
            args=args,
        )

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def decision_labels(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[DecisionLabel]:
        async with info.context.db.read() as session:
            labels = (
                await session.scalars(
                    select(models.DecisionLabel).order_by(models.DecisionLabel.name)
                )
            ).all()
        return connection_from_list(
            data=[DecisionLabel(id=label.id, db_record=label) for label in labels],
            args=ConnectionArgs(
                first=first, after=after if isinstance(after, CursorString) else None
            ),
        )

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def prompts(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        filter: Optional[PromptFilter] = UNSET,
        labelIds: Optional[list[GlobalID]] = UNSET,
    ) -> Connection[Prompt]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.Prompt).order_by(
            models.Prompt.created_at.desc(),
            models.Prompt.id.desc(),
        )
        if filter:
            column = getattr(models.Prompt, filter.col.value)
            # Cast Identifier columns to String for ilike operations
            if filter.col.value == "name":
                column = cast(column, String)
            stmt = stmt.where(column.ilike(f"%{filter.value}%"))
        if labelIds:
            stmt = stmt.join(models.PromptPromptLabel).where(
                models.PromptPromptLabel.prompt_label_id.in_(
                    from_global_id_with_expected_type(
                        global_id=label_id, expected_type_name="PromptLabel"
                    )
                    for label_id in labelIds
                )
            )
            stmt = stmt.distinct()
        async with info.context.db.read() as session:
            orm_prompts = await session.stream_scalars(stmt)
            data = [
                Prompt(id=orm_prompt.id, db_record=orm_prompt) async for orm_prompt in orm_prompts
            ]
            return connection_from_list(
                data=data,
                args=args,
            )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Search top-level resources (projects, datasets, experiments, and prompts) "
            "by name or description."
        )
    )
    async def search_resources(
        self,
        info: Info[Context, None],
        query: str,
        limit_per_type: int = 5,
    ) -> list[SearchResult]:
        search_term = query.strip()
        if not search_term:
            return []
        if limit_per_type < 1:
            raise BadRequest("limitPerType must be a positive integer")
        limit_per_type = min(limit_per_type, 25)

        # icontains(autoescape=True) matches a case-insensitive substring while
        # escaping LIKE metacharacters (% and _) so they match literally rather
        # than acting as wildcards.
        projects_stmt = (
            select(models.Project)
            .where(
                models.Project.deleted_at.is_(None),
                project_kind_expression().in_(DEFAULT_LISTED_PROJECT_KINDS),
                or_(
                    models.Project.name.icontains(search_term, autoescape=True),
                    models.Project.description.icontains(search_term, autoescape=True),
                ),
            )
            .order_by(
                case((models.Project.name.icontains(search_term, autoescape=True), 0), else_=1),
                models.Project.updated_at.desc(),
            )
            .limit(limit_per_type)
        )
        datasets_stmt = (
            select(models.Dataset)
            .where(
                or_(
                    models.Dataset.name.icontains(search_term, autoescape=True),
                    models.Dataset.description.icontains(search_term, autoescape=True),
                )
            )
            .order_by(
                case((models.Dataset.name.icontains(search_term, autoescape=True), 0), else_=1),
                models.Dataset.updated_at.desc(),
            )
            .limit(limit_per_type)
        )
        experiments_stmt = (
            select(models.Experiment)
            .where(models.Experiment.is_ephemeral.is_(False))
            .where(
                or_(
                    models.Experiment.name.icontains(search_term, autoescape=True),
                    models.Experiment.description.icontains(search_term, autoescape=True),
                )
            )
            .order_by(
                case(
                    (models.Experiment.name.icontains(search_term, autoescape=True), 0),
                    else_=1,
                ),
                models.Experiment.updated_at.desc(),
            )
            .limit(limit_per_type)
        )
        # Prompt.name is an Identifier column and must be cast to String for matching
        prompt_name = cast(models.Prompt.name, String)
        prompts_stmt = (
            select(models.Prompt)
            .where(
                or_(
                    prompt_name.icontains(search_term, autoescape=True),
                    models.Prompt.description.icontains(search_term, autoescape=True),
                )
            )
            .order_by(
                case((prompt_name.icontains(search_term, autoescape=True), 0), else_=1),
                models.Prompt.updated_at.desc(),
            )
            .limit(limit_per_type)
        )

        results: list[SearchResult] = []
        async with info.context.db.read() as session:
            projects = await session.scalars(projects_stmt)
            results.extend(Project(id=project.id, db_record=project) for project in projects)
            datasets = await session.scalars(datasets_stmt)
            results.extend(Dataset(id=dataset.id, db_record=dataset) for dataset in datasets)
            experiments = await session.scalars(experiments_stmt)
            results.extend(
                Experiment(id=experiment.id, db_record=experiment) for experiment in experiments
            )
            prompts = await session.scalars(prompts_stmt)
            results.extend(Prompt(id=prompt.id, db_record=prompt) for prompt in prompts)
        return results

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def prompt_labels(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[PromptLabel]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        async with info.context.db.read() as session:
            prompt_labels = await session.stream_scalars(select(models.PromptLabel))
            data = [
                PromptLabel(id=prompt_label.id, db_record=prompt_label)
                async for prompt_label in prompt_labels
            ]
            return connection_from_list(
                data=data,
                args=args,
            )

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def dataset_labels(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        names: Annotated[
            Optional[list[str]],
            strawberry.argument(
                description="When provided, return only labels whose name exactly "
                "matches one of the given names — a lookup that avoids paging "
                "through the entire instance-wide vocabulary."
            ),
        ] = UNSET,
    ) -> Connection[DatasetLabel]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.DatasetLabel).order_by(models.DatasetLabel.name.asc())
        if names:
            # Exact-match lookup so callers can resolve names to ids without
            # paging through the entire instance-wide vocabulary.
            stmt = stmt.where(models.DatasetLabel.name.in_(names))
        async with info.context.db.read() as session:
            dataset_labels = await session.scalars(stmt)
        data = [
            DatasetLabel(id=dataset_label.id, db_record=dataset_label)
            for dataset_label in dataset_labels
        ]
        return connection_from_list(data=data, args=args)

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def dataset_splits(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        names: Annotated[
            Optional[list[str]],
            strawberry.argument(
                description="When provided, return only splits whose name exactly "
                "matches one of the given names — a lookup that avoids paging "
                "through the entire instance-wide vocabulary."
            ),
        ] = UNSET,
    ) -> Connection[DatasetSplit]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.DatasetSplit)
        if names:
            # Exact-match lookup so callers can resolve names to ids without
            # paging through the entire instance-wide vocabulary.
            stmt = stmt.where(models.DatasetSplit.name.in_(names))
        async with info.context.db.read() as session:
            splits = await session.stream_scalars(stmt)
            data = [DatasetSplit(id=split.id, db_record=split) async for split in splits]
            return connection_from_list(
                data=data,
                args=args,
            )

    @strawberry.field
    async def built_in_evaluators(self, info: Info[Context, None]) -> list[BuiltInEvaluator]:
        async with info.context.db.read() as session:
            result = await session.execute(select(models.BuiltinEvaluator))
            return [BuiltInEvaluator(id=row.id) for row in result.scalars()]

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def evaluators(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        sort: Optional[EvaluatorSort] = UNSET,
        filter: Optional[EvaluatorFilter] = UNSET,
        exclude_project_id: Optional[GlobalID] = UNSET,
        kinds: Optional[list[EvaluatorKind]] = UNSET,
    ) -> Connection[Evaluator]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        # The resolvers on the various evaluator GraphQL types read from the ORM, so we need to
        # ensure that all fields of the polymorphic ORMs are loaded, not just the fields of the
        # base `evaluators` table.
        PolymorphicEvaluator = with_polymorphic(
            models.Evaluator,
            [
                models.LLMEvaluator,
                models.CodeEvaluator,
                models.BuiltinEvaluator,
                models.DecisionEvaluator,
            ],
        )  # eagerly join sub-classed evaluator tables

        has_dataset_association = exists(
            select(models.DatasetEvaluators.id).where(
                models.DatasetEvaluators.evaluator_id == PolymorphicEvaluator.id,
                models.DatasetEvaluators.deleted_at.is_(None),
            )
        )
        query = select(PolymorphicEvaluator).where(
            or_(
                # non-builtin evaluators are always included
                PolymorphicEvaluator.kind != "BUILTIN",
                # builtin evaluators are only included if associated with at least one dataset
                has_dataset_association,
            )
        )

        if isinstance(exclude_project_id, GlobalID):
            project_rowid = from_global_id_with_expected_type(exclude_project_id, Project.__name__)
            has_project_association = exists(
                select(models.ProjectEvaluator.id).where(
                    models.ProjectEvaluator.evaluator_id == PolymorphicEvaluator.id,
                    models.ProjectEvaluator.project_id == project_rowid,
                    models.ProjectEvaluator.deleted_at.is_(None),
                )
            )
            query = query.where(~has_project_association)

        if isinstance(kinds, list):
            query = query.where(PolymorphicEvaluator.kind.in_([kind.value for kind in kinds]))

        if filter:
            if filter.col.value == "name":
                parent_name_col = cast(PolymorphicEvaluator.name, String)
                # Match parent name OR any child (datasetEvaluator) name
                child_name_exists = exists(
                    select(models.DatasetEvaluators.id)
                    .where(
                        models.DatasetEvaluators.evaluator_id == PolymorphicEvaluator.id,
                        models.DatasetEvaluators.deleted_at.is_(None),
                    )
                    .where(cast(models.DatasetEvaluators.name, String).ilike(f"%{filter.value}%"))
                )
                query = query.where(
                    or_(
                        parent_name_col.ilike(f"%{filter.value}%"),
                        child_name_exists,
                    )
                )
            else:
                column = getattr(PolymorphicEvaluator, filter.col.value)
                query = query.where(column.ilike(f"%{filter.value}%"))

        if sort:
            if sort.col.value == "updated_at":
                # updated_at exists in sub-tables, not base table
                # Use case to pick the value based on kind
                # this special case can be removed if we add updated_at to the base table
                sort_col = case(
                    (PolymorphicEvaluator.kind == "LLM", models.LLMEvaluator.updated_at),
                    (PolymorphicEvaluator.kind == "DECISION", models.DecisionEvaluator.updated_at),
                    (PolymorphicEvaluator.kind == "CODE", models.CodeEvaluator.updated_at),
                    (PolymorphicEvaluator.kind == "BUILTIN", models.BuiltinEvaluator.synced_at),
                    else_=None,
                )
            else:
                sort_col = getattr(PolymorphicEvaluator, sort.col.value)
            query = query.order_by(sort_col.desc() if sort.dir is SortDir.desc else sort_col.asc())
        else:
            query = query.order_by(PolymorphicEvaluator.name.asc())

        async with info.context.db.read() as session:
            evaluators = await session.scalars(query)
        data = [to_gql_evaluator(evaluator) for evaluator in evaluators]

        return connection_from_list(data=data, args=args)

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()],
        description=(
            "Every dataset evaluator on the server, across datasets, ordered by name unless "
            "sorted. The name filter matches the dataset evaluator's name or its dataset's name."
        ),
    )  # type: ignore
    async def dataset_evaluators(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        sort: Optional[DatasetEvaluatorSort] = UNSET,
        filter: Optional[DatasetEvaluatorFilter] = UNSET,
    ) -> Connection[DatasetEvaluator]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        return await dataset_evaluator_connection(
            info,
            dataset_id=None,
            sort=sort if isinstance(sort, DatasetEvaluatorSort) else None,
            filter=filter if isinstance(filter, DatasetEvaluatorFilter) else None,
            args=args,
        )

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()],
        description=(
            "Every project evaluator on the server, across projects, newest first. "
            "projectId narrows to one project."
        ),
    )  # type: ignore
    async def project_evaluators(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        filter: Optional[ProjectEvaluatorFilter] = UNSET,
        project_id: Optional[GlobalID] = UNSET,
    ) -> Connection[ProjectEvaluator]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = (
            select(models.ProjectEvaluator)
            .where(models.ProjectEvaluator.deleted_at.is_(None))
            .order_by(
                models.ProjectEvaluator.created_at.desc(),
                models.ProjectEvaluator.id.desc(),
            )
        )
        if isinstance(project_id, GlobalID):
            project_rowid = from_global_id_with_expected_type(project_id, Project.__name__)
            stmt = stmt.where(models.ProjectEvaluator.project_id == project_rowid)
        return await project_evaluator_connection(info, stmt, filter, args)

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def annotation_configs(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[str] = None,
    ) -> Connection[AnnotationConfig]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        async with info.context.db.read() as session:
            configs = await session.stream_scalars(
                select(models.AnnotationConfig).order_by(models.AnnotationConfig.name)
            )
            data = [to_gql_annotation_config(config) async for config in configs]
            return connection_from_list(data=data, args=args)

    @strawberry.field
    async def classification_evaluator_configs(
        self,
        info: Info[Context, None],
        labels: Optional[list[str]] = UNSET,
    ) -> list[ClassificationEvaluatorConfig]:
        configs = get_classification_evaluator_configs(
            labels=labels if labels is not UNSET else None
        )
        return [_to_gql_classification_evaluator_config(config) for config in configs]

    @strawberry.field
    async def evaluator_gallery_configs(
        self,
        info: Info[Context, None],
    ) -> list[ClassificationEvaluatorConfig]:
        configs = get_classification_evaluator_configs(gallery_ready=True)
        return [_to_gql_classification_evaluator_config(config) for config in configs]

    @strawberry.field
    async def default_project_trace_retention_policy(
        self,
        info: Info[Context, None],
    ) -> ProjectTraceRetentionPolicy:
        stmt = select(models.ProjectTraceRetentionPolicy).filter_by(
            id=DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID
        )
        async with info.context.db.read() as session:
            db_policy = await session.scalar(stmt)
        assert db_policy
        return ProjectTraceRetentionPolicy(id=db_policy.id, db_policy=db_policy)

    @strawberry.field(extensions=[RequireForwardPaginationExtension()])  # type: ignore[untyped-decorator]
    async def project_trace_retention_policies(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[ProjectTraceRetentionPolicy]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        stmt = select(models.ProjectTraceRetentionPolicy).order_by(
            models.ProjectTraceRetentionPolicy.id
        )
        async with info.context.db.read() as session:
            result = await session.stream_scalars(stmt)
            data = [
                ProjectTraceRetentionPolicy(id=db_policy.id, db_policy=db_policy)
                async for db_policy in result
            ]
        return connection_from_list(data=data, args=args)

    @strawberry.field(
        description="The allocated storage capacity of the database in bytes. "
        "Return None if this information is unavailable.",
    )  # type: ignore
    async def db_storage_capacity_bytes(self) -> Optional[float]:
        if gibibytes := get_env_database_allocated_storage_capacity_gibibytes():
            return gibibytes * 2**30
        return None

    @strawberry.field
    async def db_table_stats(
        self,
        info: Info[Context, None],
    ) -> list[DbTableStats]:
        if info.context.db.dialect is SupportedSQLDialect.SQLITE:
            # TODO: temporary workaround until we can figure out why
            # the dbstat query takes longer than expected
            async with info.context.db.read() as session:
                page_count = await session.scalar(text("PRAGMA page_count;"))
                free_pages = await session.scalar(text("PRAGMA freelist_count;"))
                page_size = await session.scalar(text("PRAGMA page_size;"))
            num_bytes = (page_count - free_pages) * page_size
            return [DbTableStats(table_name="SQLite", num_bytes=num_bytes)]
            # stmt = text("SELECT name, sum(pgsize) FROM dbstat group by name;")
            # async with info.context.db.read() as session:
            #     stats = cast(Iterable[tuple[str, int]], await session.execute(stmt))
            # stats = _consolidate_sqlite_db_table_stats(stats)
        elif info.context.db.dialect is SupportedSQLDialect.POSTGRESQL:
            try:
                async with info.context.db.read() as session:
                    stats = type_cast(
                        Iterable[tuple[str, int]],
                        await session.execute(pg_table_sizes_stmt()),
                    )
            except Exception:
                # TODO: temporary workaround until we can reproduce the error
                logger.exception("Failed to query PostgreSQL table sizes for db table stats")
                return []
        else:
            assert_never(info.context.db.dialect)
        return [
            DbTableStats(table_name=table_name, num_bytes=num_bytes)
            for table_name, num_bytes in stats
        ]

    @strawberry.field
    async def server_status(
        self,
        info: Info[Context, None],
    ) -> ServerStatus:
        if info.context.auth_enabled and not (
            isinstance((user := info.context.user), PhoenixUser) and user.is_admin
        ):
            database_encryption_key_is_public = None
        else:
            database_encryption_key_is_public = not info.context.secret
        return ServerStatus(
            insufficient_storage=info.context.db.should_not_insert_or_update,
            database_encryption_key_is_public=database_encryption_key_is_public,
        )

    @strawberry.field(
        description=(
            "The online evaluation queue, shared by every project on the server and by span, "
            "trace, and session evaluations."
        ),
    )  # type: ignore
    async def evaluation_queue(self, info: Info[Context, None]) -> EvaluationQueue:
        return EvaluationQueue(queue=await info.context.data_loaders.evaluation_queue.load(None))

    @strawberry.field(
        description=(
            "Evaluation activity of every project evaluator on the server, grouped by project "
            "or by project evaluator. " + EVALUATION_ACTIVITY_RETENTION_NOTE
        ),
    )  # type: ignore
    async def evaluation_activity(
        self,
        info: Info[Context, None],
        time_range: TimeRange,
        time_bin_config: Optional[TimeBinConfig] = UNSET,
        group_by: EvaluationActivityGrouping = EvaluationActivityGrouping.PROJECT,
    ) -> EvaluationActivity:
        return await resolve_evaluation_activity(
            info,
            project_id=None,
            time_range=time_range,
            time_bin_config=time_bin_config or None,
            by_evaluator=group_by is EvaluationActivityGrouping.PROJECT_EVALUATOR,
        )

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()],
        description=(
            "Persisted assistant chat sessions, most recently active first. By default, "
            "users see their own sessions. Admins can pass viewerOnly: false to see all "
            "sessions. When authentication is disabled, all sessions are returned."
        ),
    )  # type: ignore
    async def agent_sessions(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
        viewer_only: bool = True,
    ) -> Connection[AgentSession]:
        page_size = first
        stmt = select(models.AgentSession).where(models.AgentSession.is_ephemeral.is_(False))
        owner_filter = get_agent_session_owner_filter(info.context, viewer_only=viewer_only)
        if owner_filter is not None:
            stmt = stmt.where(owner_filter)
        after_cursor = Cursor.from_string(after) if isinstance(after, CursorString) else None
        if after_cursor is not None and after_cursor.sort_column is not None:
            stmt = stmt.where(
                tuple_(models.AgentSession.updated_at, models.AgentSession.id)
                < (after_cursor.sort_column.value, after_cursor.rowid)
            )
        stmt = stmt.order_by(
            models.AgentSession.updated_at.desc(),
            models.AgentSession.id.desc(),
        ).limit(page_size + 1)
        async with info.context.db.read() as session:
            agent_sessions = list((await session.scalars(stmt)).all())
        has_next_page = len(agent_sessions) > page_size
        if has_next_page:
            agent_sessions = agent_sessions[:page_size]
        cursors_and_nodes = [
            (
                Cursor(
                    rowid=agent_session.id,
                    sort_column=CursorSortColumn(
                        type=CursorSortColumnDataType.DATETIME,
                        value=agent_session.updated_at,
                    ),
                ),
                to_gql_agent_session(agent_session),
            )
            for agent_session in agent_sessions
        ]
        return connection_from_cursors_and_nodes(
            cursors_and_nodes,
            has_previous_page=after_cursor is not None,
            has_next_page=has_next_page,
        )

    @strawberry.field
    async def agents_config(self, info: Info[Context, None]) -> AgentsConfig:
        agent_assistant_enabled = info.context.settings.agent_assistant_enabled
        trace_recording = info.context.settings.agent_trace_recording
        env = AgentsEnvConfig.from_env()
        session_retention = info.context.settings.agent_session_retention
        github_enabled = env.allows_github(info.context.settings.agent_github)
        github_workspace_token_configured = False
        # Computed under the env ceiling (not the admin toggle) so the value is
        # already correct when an admin flips the runtime setting on without a
        # reload. Existence only — the token value is never exposed — and a
        # stored secret counts only when it is actually usable
        # (`decrypt_workspace_secret` mirrors `resolve_github_token`).
        if env.github_enabled:
            github_workspace_token_configured = bool(os.getenv(GITHUB_PAT_SECRET_KEY))
            if not github_workspace_token_configured:
                secret = await info.context.data_loaders.secrets.load(GITHUB_PAT_SECRET_KEY)
                github_workspace_token_configured = (
                    secret is not None
                    and decrypt_workspace_secret(secret.value, info.context.decrypt) is not None
                )
        return AgentsConfig(
            collector_endpoint=env.collector_endpoint,
            assistant_project_name=env.assistant_project_name,
            force_tracing=env.force_tracing,
            web_access_enabled=env.web_access_enabled,
            assistant_enabled=agent_assistant_enabled.enabled,
            github_server_enabled=env.github_enabled,
            github_enabled=github_enabled,
            github_workspace_token_configured=github_workspace_token_configured,
            allow_local_traces=env.allows_local_traces(trace_recording),
            allow_remote_export=env.allows_remote_export(trace_recording),
            session_retention_max_idle_days=session_retention.max_idle_days or None,
            session_retention_max_count_per_user=session_retention.max_count_per_user or None,
        )

    @strawberry.field
    def available_agent_skills(
        self,
        info: Info[Context, None],
    ) -> list[AgentSkill]:
        skills = info.context.get_request().app.state.agent_skills
        return [
            AgentSkill(
                name=skill.name,
                description=skill.description,
                summary=skill.summary,
            )
            for skill in skills
        ]

    @strawberry.field
    def validate_regular_expression(self, regex: str) -> ValidationResult:
        try:
            re.compile(regex)
            return ValidationResult(is_valid=True, error_message=None)
        except re.error as error:
            return ValidationResult(is_valid=False, error_message=str(error))

    @strawberry.field
    async def get_span_by_otel_id(
        self,
        info: Info[Context, None],
        span_id: str,
    ) -> Optional[Span]:
        stmt = (
            select(models.Span.id)
            .join(models.Trace, models.Span.trace_rowid == models.Trace.id)
            .join(models.Project, models.Trace.project_rowid == models.Project.id)
            .where(
                models.Span.span_id == span_id,
                models.Project.deleted_at.is_(None),
            )
        )
        async with info.context.db.read() as session:
            span_rowid = await session.scalar(stmt)
        if span_rowid is not None:
            return Span(id=span_rowid)
        return None

    @strawberry.field
    async def get_trace_by_otel_id(
        self,
        info: Info[Context, None],
        trace_id: str,
    ) -> Optional[Trace]:
        stmt = (
            select(models.Trace.id)
            .join(models.Project, models.Trace.project_rowid == models.Project.id)
            .where(
                models.Trace.trace_id == trace_id,
                models.Project.deleted_at.is_(None),
            )
        )
        async with info.context.db.read() as session:
            trace_rowid = await session.scalar(stmt)
        if trace_rowid is not None:
            return Trace(id=trace_rowid)
        return None

    @strawberry.field
    async def get_project_by_name(
        self,
        info: Info[Context, None],
        name: str,
    ) -> Optional[Project]:
        stmt = select(models.Project).where(
            models.Project.name == name,
            models.Project.deleted_at.is_(None),
        )
        async with info.context.db.read() as session:
            project_row = await session.scalar(stmt)
        if project_row:
            return Project(id=project_row.id, db_record=project_row)
        return None

    @strawberry.field
    async def get_project_session_by_id(
        self,
        info: Info[Context, None],
        session_id: str,
    ) -> Optional[ProjectSession]:
        stmt = (
            select(models.ProjectSession)
            .join(models.Project, models.ProjectSession.project_id == models.Project.id)
            .where(
                models.ProjectSession.session_id == session_id,
                models.Project.deleted_at.is_(None),
            )
        )
        async with info.context.db.read() as session:
            session_row = await session.scalar(stmt)
        if session_row:
            return ProjectSession(id=session_row.id, db_record=session_row)
        return None

    @strawberry.field
    async def get_dataset_example_by_external_id(
        self,
        info: Info[Context, None],
        dataset_id: GlobalID,
        external_id: str,
    ) -> Optional[DatasetExample]:
        dataset_rowid = from_global_id_with_expected_type(
            global_id=dataset_id, expected_type_name="Dataset"
        )
        stmt = select(models.DatasetExample).where(
            models.DatasetExample.dataset_id == dataset_rowid,
            models.DatasetExample.external_id == external_id,
        )
        async with info.context.db() as session:
            example = await session.scalar(stmt)
        if example:
            return DatasetExample(id=example.id, db_record=example)
        return None

    @strawberry.field(permission_classes=[IsNotViewer])  # type: ignore
    async def apply_chat_template(
        self,
        template: PromptChatTemplateInput,
        template_options: PromptTemplateOptions,
        input_mapping: Optional[EvaluatorInputMappingInput] = None,
    ) -> PromptChatTemplate:
        """
        Applies template formatting to a prompt chat template.

        Takes a template with messages containing template placeholders and template options
        (format and variables), and returns the messages with placeholders replaced.
        Viewers can't render templates.
        """
        formatter = get_template_formatter(template_options.format)
        # Ensure variables is a dict - JSON scalar can be any JSON type
        raw_variables = template_options.variables
        variables: dict[str, Any]
        if isinstance(raw_variables, dict):
            variables = raw_variables
        elif isinstance(raw_variables, str):
            parsed = json.loads(raw_variables)
            if not isinstance(parsed, dict):
                raise BadRequest("Variables JSON string must parse to a dictionary")
            variables = parsed
        else:
            raise BadRequest("Variables must be a dictionary or a string")

        if input_mapping:
            try:
                input_schema = infer_input_schema_from_template(
                    template=template,
                    template_format=template_options.format,
                )
            except TemplateFormatterError as error:
                raise BadRequest(str(error))

            try:
                variables = apply_input_mapping(
                    input_schema=input_schema,
                    input_mapping=input_mapping.to_orm(),
                    context=variables,
                )
            except ValueError as error:
                raise BadRequest(str(error))

            variables = cast_template_variable_types(
                template_variables=variables,
                input_schema=input_schema,
            )

            try:
                validate_template_variables(
                    template_variables=variables,
                    input_schema=input_schema,
                )
            except ValueError as error:
                raise BadRequest(str(error))

        messages: list[PromptMessage] = []
        for msg in template.messages:
            content_parts: list[ContentPart] = []
            for part in msg.content:
                if part.text is not UNSET:
                    assert part.text is not None
                    try:
                        # A worker thread keeps a large render from blocking other requests.
                        formatted_text = await asyncio.to_thread(
                            formatter.format, part.text.text, **variables
                        )
                    except TemplateFormatterError as error:
                        raise BadRequest(str(error))
                    content_parts.append(
                        TextContentPart(text=TextContentValue(text=formatted_text))
                    )
                elif part.tool_call is not UNSET:
                    assert part.tool_call is not None
                    tc = part.tool_call
                    content_parts.append(
                        ToolCallContentPart(
                            tool_call=ToolCallContentValue(
                                tool_call_id=tc.tool_call_id,
                                tool_call=ToolCallFunction(
                                    name=tc.tool_call.name,
                                    arguments=tc.tool_call.arguments,
                                ),
                            )
                        )
                    )
                elif part.tool_result is not UNSET:
                    assert part.tool_result is not None
                    tr = part.tool_result
                    content_parts.append(
                        ToolResultContentPart(
                            tool_result=ToolResultContentValue(
                                tool_call_id=tr.tool_call_id,
                                result=tr.result,
                            )
                        )
                    )
            messages.append(PromptMessage(role=PromptMessageRole(msg.role), content=content_parts))

        return PromptChatTemplate(messages=messages)

    @strawberry.field
    async def project_count(self, info: Info[Context, None]) -> int:
        stmt = select(func.count(models.Project.id)).where(
            models.Project.deleted_at.is_(None),
            project_kind_expression().in_(DEFAULT_LISTED_PROJECT_KINDS),
        )
        async with info.context.db.read() as session:
            return await session.scalar(stmt) or 0

    @strawberry.field
    async def dataset_count(self, info: Info[Context, None]) -> int:
        async with info.context.db.read() as session:
            return await session.scalar(select(func.count(models.Dataset.id))) or 0

    @strawberry.field
    async def decision_count(self, info: Info[Context, None]) -> int:
        async with info.context.db.read() as session:
            return await session.scalar(select(func.count(models.Decision.id))) or 0

    @strawberry.field
    async def prompt_count(self, info: Info[Context, None]) -> int:
        async with info.context.db.read() as session:
            return await session.scalar(select(func.count(models.Prompt.id))) or 0

    @strawberry.field(
        description=(
            "Number of library evaluators. Built-in evaluators count only once attached to a "
            "dataset. Project and dataset evaluators are counted separately."
        )
    )  # type: ignore
    async def evaluator_count(self, info: Info[Context, None]) -> int:
        has_dataset_association = exists(
            select(models.DatasetEvaluators.id).where(
                models.DatasetEvaluators.evaluator_id == models.Evaluator.id,
                models.DatasetEvaluators.deleted_at.is_(None),
            )
        )
        stmt = select(func.count(models.Evaluator.id)).where(
            or_(
                models.Evaluator.kind != "BUILTIN",
                has_dataset_association,
            )
        )
        async with info.context.db.read() as session:
            return await session.scalar(stmt) or 0

    @strawberry.field(description="Number of project evaluators across all projects.")  # type: ignore
    async def project_evaluator_count(self, info: Info[Context, None]) -> int:
        async with info.context.db.read() as session:
            return (
                await session.scalar(
                    select(func.count(models.ProjectEvaluator.id)).where(
                        models.ProjectEvaluator.deleted_at.is_(None)
                    )
                )
                or 0
            )

    @strawberry.field(description="Number of dataset evaluators across all datasets.")  # type: ignore
    async def dataset_evaluator_count(self, info: Info[Context, None]) -> int:
        async with info.context.db.read() as session:
            return (
                await session.scalar(
                    select(func.count(models.DatasetEvaluators.id)).where(
                        models.DatasetEvaluators.deleted_at.is_(None)
                    )
                )
                or 0
            )

    @strawberry.field
    async def sandbox_backends(self, info: Info[Context, None]) -> list[SandboxBackendInfo]:
        """Return static + runtime info for all known sandbox backends."""
        from phoenix.server.sandbox import SecretsContext

        async with info.context.db.read() as session:
            return await get_sandbox_backend_info(
                secrets=SecretsContext(session=session, decrypt=info.context.decrypt),
                runtime=info.context.sandbox_runtime,
            )

    @strawberry.field
    async def sandbox_providers(self, info: Info[Context, None]) -> list[SandboxProvider]:
        """Return all persisted sandbox providers with their nested configs."""
        stmt = select(models.SandboxProvider).order_by(models.SandboxProvider.backend_type.asc())
        async with info.context.db.read() as session:
            rows = (await session.scalars(stmt)).all()
        return [SandboxProvider(id=row.backend_type, db_record=row) for row in rows]


def _consolidate_sqlite_db_table_stats(
    stats: Iterable[tuple[str, int]],
) -> Iterator[tuple[str, int]]:
    """
    Consolidate SQLite database stats by combining indexes with their respective tables.
    """
    aggregate: dict[str, int] = {}
    for name, num_bytes in stats:
        # Skip internal SQLite tables and indexes.
        if name.startswith("ix_") or name.startswith("sqlite_"):
            continue
        aggregate[name] = num_bytes
    for name, num_bytes in stats:
        # Combine indexes with their respective tables.
        for flag in ["sqlite_autoindex_", "ix_"]:
            if not name.startswith(flag):
                continue
            if parent := _longest_matching_prefix(name[len(flag) :], aggregate.keys()):
                aggregate[parent] += num_bytes
            break
    yield from aggregate.items()


def _longest_matching_prefix(s: str, prefixes: Iterable[str]) -> str:
    """
    Return the longest prefix of s that matches any of the given prefixes.
    """
    longest = ""
    for prefix in prefixes:
        if s.startswith(prefix) and len(prefix) > len(longest):
            longest = prefix
    return longest


def _comparison_count_expression(
    *,
    base_column: ColumnElement[Any],
    compare_column: ColumnElement[Any],
    optimization_direction: Literal["maximize", "minimize"],
    comparison_type: Literal["improvement", "regression", "equality"],
) -> ColumnElement[int]:
    """
    Given a base and compare column, returns an expression counting the number of
    improvements, regressions, or equalities given the optimization direction.
    """
    if optimization_direction == "maximize":
        raise NotImplementedError

    if comparison_type == "improvement":
        condition = compare_column > base_column
    elif comparison_type == "regression":
        condition = compare_column < base_column
    elif comparison_type == "equality":
        condition = compare_column == base_column
    else:
        assert_never(comparison_type)

    return func.coalesce(
        func.sum(
            case(
                (
                    condition,
                    1,
                ),
                else_=0,
            )
        ),
        0,
    )


async def _raise_if_in_deleted_project(
    info: Info[Context, None], type_name: str, node_id: int, global_id: strawberry.ID
) -> None:
    """Treat a trace, span, session, or annotation owned by a tombstoned project as not found."""
    if type_name == Trace.__name__:
        project_rowid = select(models.Trace.project_rowid).where(models.Trace.id == node_id)
    elif type_name == Span.__name__:
        project_rowid = (
            select(models.Trace.project_rowid)
            .join(models.Span, models.Span.trace_rowid == models.Trace.id)
            .where(models.Span.id == node_id)
        )
    elif type_name == SpanAnnotation.__name__:
        project_rowid = (
            select(models.Trace.project_rowid)
            .join(models.Span, models.Span.trace_rowid == models.Trace.id)
            .join(models.SpanAnnotation, models.SpanAnnotation.span_rowid == models.Span.id)
            .where(models.SpanAnnotation.id == node_id)
        )
    elif type_name == TraceAnnotation.__name__:
        project_rowid = (
            select(models.Trace.project_rowid)
            .join(models.TraceAnnotation, models.TraceAnnotation.trace_rowid == models.Trace.id)
            .where(models.TraceAnnotation.id == node_id)
        )
    else:
        project_rowid = select(models.ProjectSession.project_id).where(
            models.ProjectSession.id == node_id
        )
    async with info.context.db.read() as session:
        if await session.scalar(
            select(
                exists().where(
                    models.Project.id == project_rowid.scalar_subquery(),
                    models.Project.deleted_at.is_not(None),
                )
            )
        ):
            raise NotFound(f"Unknown {type_name}: {global_id}")


async def _decision_node(
    info: Info[Context, None], type_name: str, node_id: int, global_id: strawberry.ID
) -> Node:
    """A saved decision, version, or tag by its row ID."""
    async with info.context.db.read() as session:
        if type_name == Decision.__name__:
            if decision := await session.get(models.Decision, node_id):
                return Decision(id=decision.id, db_record=decision)
        elif type_name == DecisionVersion.__name__:
            if version := await session.get(models.DecisionVersion, node_id):
                return DecisionVersion(id=version.id, db_record=version)
        elif tag := await session.get(models.DecisionVersionTag, node_id):
            return DecisionVersionTag(id=tag.id, db_record=tag)
    raise NotFound(f"Unknown {type_name}: {global_id}")
