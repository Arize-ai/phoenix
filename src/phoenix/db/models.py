import re
from datetime import datetime, timezone
from typing import Any, Iterable, Literal, Optional, Sequence, TypedDict, TypeVar, cast, get_args

import orjson
import sqlalchemy as sa
import sqlalchemy.sql as sql
from openinference.semconv.trace import RerankerAttributes, SpanAttributes
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import (
    JSON,
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    ColumnElement,
    Dialect,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Null,
    PrimaryKeyConstraint,
    String,
    TypeDecorator,
    UniqueConstraint,
    case,
    event,
    func,
    insert,
    select,
    text,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.sqlite.base import SQLiteCompiler, SQLiteDialect
from sqlalchemy.engine.default import DefaultExecutionContext
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    WriteOnlyMapped,
    foreign,
    mapped_column,
    relationship,
)
from sqlalchemy.sql import Values, column, compiler, expression, literal, roles, union_all
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.elements import Case
from sqlalchemy.sql.functions import coalesce
from typing_extensions import Self, TypeAlias, TypeAliasType

from phoenix.config import get_env_database_schema
from phoenix.datetime_utils import normalize_datetime
from phoenix.db.eval_work import (
    done_index_predicate,
    eval_work_status_check,
    failed_index_predicate,
    queued_index_predicate,
    terminal_index_predicate,
)
from phoenix.db.lifecycle import live_row_predicate, tombstoned_row_predicate
from phoenix.db.types.annotation_configs import (
    AnnotationConfig as AnnotationConfigModel,
)
from phoenix.db.types.annotation_configs import (
    AnnotationConfigType,
    CategoricalOutputConfig,
    OutputConfigType,
)
from phoenix.db.types.annotation_configs import (
    OutputConfig as OutputConfigModel,
)
from phoenix.db.types.data_stream_protocol import (
    PhoenixUIMessage,
    PhoenixUIMessageAdapter,
)
from phoenix.db.types.decision_evaluators import DecisionScoringConfig
from phoenix.db.types.decisions import (
    DecisionQuestion,
    DecisionState,
    DecisionTaskConfig,
)
from phoenix.db.types.evaluator_definition import (
    EvaluatorDefinition,
    EvaluatorDefinitionRootModel,
)
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.experiment_config import ConnectionConfig, PlaygroundConfig
from phoenix.db.types.experiment_log import ExperimentLogDetail
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import (
    MODEL_TYPES,
    ModelProvider,
    ModelsOfType,
    ModelTypeKey,
    ProviderModels,
    default_provider_models,
)
from phoenix.db.types.prompts import (
    PromptInvocationParameters,
    PromptInvocationParametersRootModel,
    PromptResponseFormat,
    PromptResponseFormatRootModel,
    PromptTemplate,
    PromptTemplateFormat,
    PromptTemplateRootModel,
    PromptTemplateType,
    PromptTools,
    is_prompt_invocation_parameters,
    is_prompt_template,
)
from phoenix.db.types.token_price_customization import (
    TokenPriceCustomization,
    TokenPriceCustomizationParser,
)
from phoenix.db.types.trace_retention import TraceRetentionCronExpression, TraceRetentionRule
from phoenix.server.encryption import is_encrypted
from phoenix.trace.attributes import get_attribute_value

INPUT_MIME_TYPE = SpanAttributes.INPUT_MIME_TYPE.split(".")
INPUT_VALUE = SpanAttributes.INPUT_VALUE.split(".")
LLM_MODEL_NAME = SpanAttributes.LLM_MODEL_NAME.split(".")
LLM_TOKEN_COUNT_TOTAL = SpanAttributes.LLM_TOKEN_COUNT_TOTAL.split(".")
LLM_TOKEN_COUNT_PROMPT = SpanAttributes.LLM_TOKEN_COUNT_PROMPT.split(".")
LLM_TOKEN_COUNT_COMPLETION = SpanAttributes.LLM_TOKEN_COUNT_COMPLETION.split(".")
METADATA = SpanAttributes.METADATA.split(".")
OUTPUT_MIME_TYPE = SpanAttributes.OUTPUT_MIME_TYPE.split(".")
OUTPUT_VALUE = SpanAttributes.OUTPUT_VALUE.split(".")
RERANKER_OUTPUT_DOCUMENTS = RerankerAttributes.RERANKER_OUTPUT_DOCUMENTS.split(".")
RETRIEVAL_DOCUMENTS = SpanAttributes.RETRIEVAL_DOCUMENTS.split(".")
USER_ID = SpanAttributes.USER_ID.split(".")


class SubValues(Values, roles.CompoundElementRole):
    """
    Adapted from the following recipe:
    https://github.com/sqlalchemy/sqlalchemy/issues/7228#issuecomment-1746837960

    This is part of a workaround to make it more convenient to construct the VALUES clause in
    SQLite. The VALUES clause is useful for creating a temporary table in the database with a set
    of user inputs in the form of multi-value tuples, which can then be joined with other tables.
    """

    inherit_cache = True

    @property
    def _all_selected_columns(self) -> Iterable[ColumnElement[Any]]:
        return self.columns


@compiles(SubValues, "sqlite")
def render_subvalues_w_union(elem: SubValues, compiler: compiler.SQLCompiler, **kw: Any) -> str:
    """
    Adapted from the following recipe:
    https://github.com/sqlalchemy/sqlalchemy/issues/7228#issuecomment-1746837960

    This is part of a workaround to make it more convenient to construct the VALUES clause in
    SQLite. The VALUES clause is useful for creating a temporary table in the database with a set
    of user inputs in the form of multi-value tuples, which can then be joined with other tables.
    """
    # omit rendering parenthesis, columns, "AS name", etc.
    kw.pop("asfrom", None)
    return cast(str, compiler.visit_values(elem, **kw))  # type: ignore[no-untyped-call]


@compiles(Values, "sqlite")
def render_values_w_union(
    elem: Values,
    compiler: compiler.SQLCompiler,
    from_linter: Optional[compiler.FromLinter] = None,
    **kw: Any,
) -> str:
    """
    Adapted from the following recipe:
    https://github.com/sqlalchemy/sqlalchemy/issues/7228#issuecomment-1746837960

    This is part of a workaround to make it more convenient to construct the VALUES clause in
    SQLite. The VALUES clause is useful for creating a temporary table in the database with a set
    of user inputs in the form of multi-value tuples, which can then be joined with other tables.
    """
    first: tuple[Any, ...]
    rest: list[tuple[Any, ...]]
    first, *rest = [e for chunk in elem._data for e in chunk]
    stmt = select(*(literal(val).label(col.key) for col, val in zip(elem.columns, first)))
    if rest:
        cols = [column(c.key, c.type) for c in elem.columns]
        stmt = union_all(stmt, SubValues(*cols).data(rest))  # type: ignore[assignment]
    subquery = stmt.subquery(elem.name)
    if from_linter:
        # replace all occurrences of elem with subquery so the from linter
        # can eliminate the values object from its cartesian product check.
        edges = set(from_linter.edges)
        from_linter.edges.clear()
        from_linter.edges.update(
            tuple(subquery if node == elem else node for node in edge) for edge in edges
        )
    return compiler.process(subquery, from_linter=from_linter, **kw)


UserRoleName: TypeAlias = Literal["SYSTEM", "ADMIN", "MEMBER", "VIEWER"]
AuthMethod: TypeAlias = Literal["LOCAL", "OAUTH2", "LDAP"]
EvaluatorKind: TypeAlias = Literal["LLM", "CODE", "BUILTIN", "DECISION"]
SandboxBackendType: TypeAlias = Literal[
    "WASM", "E2B", "DAYTONA", "VERCEL", "DENO", "MODAL", "MONTY", "DOCKER"
]
LanguageName = TypeAliasType("LanguageName", Literal["PYTHON", "TYPESCRIPT"])
# The kind of span a generative model prices, named after the OpenInference span kinds.
GenerativeModelType: TypeAlias = Literal["LLM", "DECISION", "EMBEDDING"]
_GENERATIVE_MODEL_TYPES_SQL = ", ".join(f"'{t}'" for t in get_args(GenerativeModelType))
GenerativeModelSDK: TypeAlias = Literal[
    "openai",
    "azure_openai",
    "anthropic",
    "google_genai",
    "aws_bedrock",
    "typesafe",
]
ExperimentStatus: TypeAlias = Literal["RUNNING", "COMPLETED", "STOPPED", "ERROR"]
EvalWorkStatus: TypeAlias = Literal[
    "PENDING",
    "RUNNING",
    "DONE",
    "ERROR",
    "FAILED",
    "EXPIRED",
    "DROPPED",
    "CONTENT_LOST",
    "FILTERED_OUT",
    "SAMPLED_OUT",
]
EvaluationTarget = TypeAliasType("EvaluationTarget", Literal["SPAN", "TRACE", "SESSION"])
CleanupTargetKind: TypeAlias = Literal["PROJECT", "PROJECT_EVALUATOR", "DATASET_EVALUATOR"]

# Quiet period before a trace or session is evaluated. Spans are evaluated as they arrive
# and store 0; the check constraint on project_evaluators enforces both rules.
DEFAULT_EVALUATION_DELAY_SECONDS = 300
MINIMUM_EVALUATION_DELAY_SECONDS = 10
ExperimentLogCategory: TypeAlias = Literal["TASK", "EVAL", "EXPERIMENT"]
ExperimentLogLevel: TypeAlias = Literal["ERROR", "WARN", "INFO"]
AccessResourceType: TypeAlias = Literal["projects"]
AccessPermission: TypeAlias = Literal["read", "write", "manage_access"]
AccessPolicySubjectType: TypeAlias = Literal["user", "group"]
AccessPolicyOperator: TypeAlias = Literal["equals", "intersects"]
AccessPolicyScope: TypeAlias = Literal["all", "resource", "conditions"]
BuiltInPermissionSetName: TypeAlias = Literal["Resource Viewer", "Resource Editor"]
SystemSettingKey: TypeAlias = Literal[
    "agent.assistant.trace_recording",
    "agent.assistant.enabled",
    "agent.assistant.session_retention",
    "agent.assistant.github",
]


class JSONB(JSON):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    __visit_name__ = "JSONB"


@compiles(JSONB, "sqlite")
def _(*args: Any, **kwargs: Any) -> str:
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    return "JSONB"


# Without this, reflection maps "JSONB" to NUMERIC, and Alembic batch_alter_table
# rebuilds SQLite tables from reflection -- silently redeclaring JSON columns.
SQLiteDialect.ischema_names["JSONB"] = JSONB


JSON_ = (
    JSON()
    .with_variant(
        postgresql.JSONB(),
        "postgresql",
    )
    .with_variant(
        JSONB(),
        "sqlite",
    )
)

# JSON on every dialect, for columns whose object keys must keep their order: PostgreSQL's
# JSONB reorders them.
_OrderedJSON = JSON().with_variant(JSON(), "postgresql")

# Stores Python None as SQL NULL instead of the JSON value null.
_NullableJSON = (
    JSON(none_as_null=True)
    .with_variant(
        postgresql.JSONB(none_as_null=True),
        "postgresql",
    )
    .with_variant(
        JSONB(none_as_null=True),
        "sqlite",
    )
)

_Integer = Integer().with_variant(
    sa.BigInteger(),
    "postgresql",
)


class JsonDict(TypeDecorator[dict[str, Any]]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(self, value: Optional[dict[str, Any]], _: Dialect) -> dict[str, Any]:
        return value if isinstance(value, dict) else {}

    def process_result_value(self, value: Optional[Any], _: Dialect) -> Optional[dict[str, Any]]:
        return orjson.loads(orjson.dumps(value)) if isinstance(value, dict) and value else value


class JsonList(TypeDecorator[list[Any]]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(self, value: Optional[list[Any]], _: Dialect) -> list[Any]:
        return value if isinstance(value, list) else []

    def process_result_value(self, value: Optional[Any], _: Dialect) -> Optional[list[Any]]:
        return orjson.loads(orjson.dumps(value)) if isinstance(value, list) and value else value


class _PhoenixUIMessage(TypeDecorator[PhoenixUIMessage]):
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[PhoenixUIMessage], _: Dialect
    ) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        # exclude_unset preserves the wire shape: explicit nulls survive,
        # absent keys stay absent.
        dumped = value.model_dump(mode="json", by_alias=True, exclude_unset=True)
        # Refuse messages that don't round-trip; storing one would break every
        # subsequent transcript read.
        error = (
            f"UI message {value.id!r} does not round-trip through its JSON "
            "representation and cannot be persisted"
        )
        try:
            revalidated = PhoenixUIMessageAdapter.validate_python(dumped)
        except ValidationError as exc:
            raise ValueError(error) from exc
        if revalidated != value:
            raise ValueError(error)
        return dumped

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[PhoenixUIMessage]:
        return PhoenixUIMessageAdapter.validate_python(value) if value is not None else None


class UtcTimeStamp(TypeDecorator[datetime]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = TIMESTAMP(timezone=True)

    def process_bind_param(self, value: Optional[datetime], _: Dialect) -> Optional[datetime]:
        return normalize_datetime(value)

    def process_result_value(self, value: Optional[Any], _: Dialect) -> Optional[datetime]:
        return normalize_datetime(value, timezone.utc)


class _Identifier(TypeDecorator[Identifier]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = String

    def process_bind_param(self, value: Optional[Identifier], _: Dialect) -> Optional[str]:
        assert isinstance(value, Identifier) or value is None
        return None if value is None else value.root

    def process_result_value(self, value: Optional[str], _: Dialect) -> Optional[Identifier]:
        return None if value is None else Identifier.model_validate(value)


class _ModelProvider(TypeDecorator[ModelProvider]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = String

    def process_bind_param(self, value: Optional[ModelProvider], _: Dialect) -> Optional[str]:
        if isinstance(value, str):
            return ModelProvider(value).value
        return None if value is None else value.value

    def process_result_value(self, value: Optional[str], _: Dialect) -> Optional[ModelProvider]:
        return None if value is None else ModelProvider(value)


class _InvocationParameters(TypeDecorator[PromptInvocationParameters]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[PromptInvocationParameters], _: Dialect
    ) -> Optional[dict[str, Any]]:
        assert is_prompt_invocation_parameters(value)
        invocation_parameters = value.model_dump()
        assert isinstance(invocation_parameters, dict)
        return invocation_parameters

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[PromptInvocationParameters]:
        if value is None:
            return None
        assert isinstance(value, dict)
        return PromptInvocationParametersRootModel.model_validate(value).root


class _PromptTemplate(TypeDecorator[PromptTemplate]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[PromptTemplate], _: Dialect
    ) -> Optional[dict[str, Any]]:
        assert is_prompt_template(value)
        return value.model_dump() if value is not None else None

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[PromptTemplate]:
        if value is None:
            return None
        assert isinstance(value, dict)
        return PromptTemplateRootModel.model_validate(value).root


class _Tools(TypeDecorator[PromptTools]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON

    def process_bind_param(
        self, value: Optional[PromptTools], _: Dialect
    ) -> Optional[dict[str, Any]]:
        return value.model_dump() if value is not None else None

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[PromptTools]:
        return PromptTools.model_validate(value) if value is not None else None


class _PromptResponseFormat(TypeDecorator[PromptResponseFormat]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON

    def process_bind_param(
        self, value: Optional[PromptResponseFormat], _: Dialect
    ) -> Optional[dict[str, Any]]:
        return value.model_dump() if value is not None else None

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[PromptResponseFormat]:
        return (
            PromptResponseFormatRootModel.model_validate(value).root if value is not None else None
        )


class _PromptTemplateType(TypeDecorator[PromptTemplateType]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = String

    def process_bind_param(self, value: Optional[PromptTemplateType], _: Dialect) -> Optional[str]:
        if isinstance(value, str):
            return PromptTemplateType(value).value
        return None if value is None else value.value

    def process_result_value(
        self, value: Optional[str], _: Dialect
    ) -> Optional[PromptTemplateType]:
        return None if value is None else PromptTemplateType(value)


class _TemplateFormat(TypeDecorator[PromptTemplateFormat]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = String

    def process_bind_param(
        self, value: Optional[PromptTemplateFormat], _: Dialect
    ) -> Optional[str]:
        if isinstance(value, str):
            return PromptTemplateFormat(value).value
        return None if value is None else value.value

    def process_result_value(
        self, value: Optional[str], _: Dialect
    ) -> Optional[PromptTemplateFormat]:
        return None if value is None else PromptTemplateFormat(value)


class _TraceRetentionCronExpression(TypeDecorator[TraceRetentionCronExpression]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = String

    def process_bind_param(
        self, value: Optional[TraceRetentionCronExpression], _: Dialect
    ) -> Optional[str]:
        assert isinstance(value, TraceRetentionCronExpression)
        assert isinstance(ans := value.model_dump(), str)
        return ans

    def process_result_value(
        self, value: Optional[str], _: Dialect
    ) -> Optional[TraceRetentionCronExpression]:
        assert value and isinstance(value, str)
        return TraceRetentionCronExpression.model_validate(value)


class _TraceRetentionRule(TypeDecorator[TraceRetentionRule]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[TraceRetentionRule], _: Dialect
    ) -> Optional[dict[str, Any]]:
        assert isinstance(value, TraceRetentionRule)
        assert isinstance(ans := value.model_dump(), dict)
        return ans

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[TraceRetentionRule]:
        assert value and isinstance(value, dict)
        return TraceRetentionRule.model_validate(value)


class _AnnotationConfig(TypeDecorator[AnnotationConfigType]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[AnnotationConfigType], _: Dialect
    ) -> Optional[dict[str, Any]]:
        return AnnotationConfigModel(root=value).model_dump() if value is not None else None

    def process_result_value(
        self, value: Optional[str], _: Dialect
    ) -> Optional[AnnotationConfigType]:
        return AnnotationConfigModel.model_validate(value).root if value is not None else None


class _AnnotationConfigList(TypeDecorator[list[AnnotationConfigType]]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[list[AnnotationConfigType]], _: Dialect
    ) -> Optional[list[dict[str, Any]]]:
        if value is None:
            return None
        return [AnnotationConfigModel(root=config).model_dump() for config in value]

    def process_result_value(
        self, value: Optional[list[dict[str, Any]]], _: Dialect
    ) -> Optional[list[AnnotationConfigType]]:
        if value is None:
            return None
        return [AnnotationConfigModel.model_validate(config).root for config in value]


class _OutputConfigList(TypeDecorator[list[OutputConfigType]]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[list[OutputConfigType]], _: Dialect
    ) -> Optional[list[dict[str, Any]]]:
        if value is None:
            return None
        seen = set()
        for config in value:
            if config.name in seen:
                raise ValueError(f"Duplicate name: {config.name}")
            seen.add(config.name)
        return [OutputConfigModel(root=config).model_dump() for config in value]

    def process_result_value(
        self, value: Optional[list[dict[str, Any]]], _: Dialect
    ) -> Optional[list[OutputConfigType]]:
        if value is None:
            return None
        return [OutputConfigModel.model_validate(config).root for config in value]


class _OutputConfigOverrideList(_OutputConfigList):
    # SQL NULL marks a dataset evaluator that inherits its evaluator's output configs.
    cache_ok = True
    impl = _NullableJSON


class _CategoricalOutputConfigList(TypeDecorator[list[CategoricalOutputConfig]]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[list[CategoricalOutputConfig]], _: Dialect
    ) -> Optional[list[dict[str, Any]]]:
        if value is None:
            return None
        seen = set()
        for config in value:
            if config.name in seen:
                raise ValueError(f"Duplicate name: {config.name}")
            seen.add(config.name)
        return [config.model_dump() for config in value]

    def process_result_value(
        self, value: Optional[list[dict[str, Any]]], _: Dialect
    ) -> Optional[list[CategoricalOutputConfig]]:
        if value is None:
            return None
        return [CategoricalOutputConfig.model_validate(config) for config in value]


class _TokenCustomization(TypeDecorator[TokenPriceCustomization]):
    # See # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON

    def process_bind_param(
        self, value: Optional[TokenPriceCustomization], _: Dialect
    ) -> Optional[dict[str, Any]]:
        return value.model_dump() if value is not None else None

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[TokenPriceCustomization]:
        return TokenPriceCustomizationParser.parse(value)


class _RegexStr(TypeDecorator[re.Pattern[str]]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = String

    def process_bind_param(self, value: Optional[re.Pattern[str]], _: Dialect) -> Optional[str]:
        if value is None:
            return None
        if not isinstance(value, re.Pattern):
            raise TypeError(f"Expected a regex pattern, got {type(value)}")
        pattern = value.pattern
        if not isinstance(pattern, str):
            raise ValueError(f"Expected a string, got {type(pattern)}")
        return pattern

    def process_result_value(self, value: Optional[str], _: Dialect) -> Optional[re.Pattern[str]]:
        if value is None:
            return None
        return re.compile(value)


# Regex for a lowercase six-digit hex color (e.g. '#00cc88'). Shared with API
# request validation (see `HexColor` in `phoenix.server.api.routers.v1.utils`)
# so invalid colors are rejected before reaching the database.
HEX_COLOR_REGEX = r"^#([0-9a-f]{6})$"
_HEX_COLOR_PATTERN = re.compile(HEX_COLOR_REGEX)


class _HexColor(TypeDecorator[str]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = String

    def process_bind_param(self, value: Optional[str], _: Dialect) -> Optional[str]:
        if value is None:
            return None
        if not _HEX_COLOR_PATTERN.match(value):
            raise ValueError(f"Expected a hex color, got {value}")
        return value

    def process_result_value(self, value: Optional[str], _: Dialect) -> Optional[str]:
        if value is None:
            return None
        return value


_PydanticJSONT = TypeVar("_PydanticJSONT")


class _PydanticJSON(TypeDecorator[_PydanticJSONT]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_
    _adapter: TypeAdapter[Any]
    _label: str

    def process_bind_param(self, value: Optional[_PydanticJSONT], _: Dialect) -> Any:
        if value is None:
            raise ValueError(f"{self._label} cannot be None")
        return self._adapter.dump_python(value, mode="json", exclude_unset=True, by_alias=True)

    def process_result_value(self, value: Any, _: Dialect) -> Optional[_PydanticJSONT]:
        return self._adapter.validate_python(value) if value is not None else None


class _DecisionState(_PydanticJSON[DecisionState]):
    # JSON, not JSONB: a JSON template's object keys keep the order they were written in.
    impl = _OrderedJSON
    _adapter = TypeAdapter(DecisionState)
    _label = "Decision state"


class _DecisionQuestions(_PydanticJSON[list[DecisionQuestion]]):
    _adapter = TypeAdapter(list[DecisionQuestion])
    _label = "Decision questions"


class _DecisionTaskConfig(_PydanticJSON[DecisionTaskConfig]):
    # JSON, not JSONB: the copied state template keeps its key order.
    impl = _OrderedJSON
    _adapter = TypeAdapter(DecisionTaskConfig)
    _label = "Decision task config"


class _DecisionScoringConfig(_PydanticJSON[DecisionScoringConfig]):
    _adapter = TypeAdapter(DecisionScoringConfig)
    _label = "Decision scoring config"


class _InputMapping(TypeDecorator[InputMapping]):
    # See https://docs.sqlalchemy.org/en/20/core/custom_types.html
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[InputMapping], _: Dialect
    ) -> Optional[dict[str, Any]]:
        if value is None:
            raise ValueError("Input mapping cannot be None")
        return value.model_dump()

    def process_result_value(self, value: Optional[dict[str, Any]], _: Dialect) -> InputMapping:
        if value is None:
            return InputMapping(literal_mapping={}, path_mapping={})
        return InputMapping.model_validate(value)


class _OptionalInputMapping(TypeDecorator[Optional[InputMapping]]):
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[InputMapping], _: Dialect
    ) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        return value.model_dump()

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[InputMapping]:
        if value is None:
            return None
        return InputMapping.model_validate(value)


class _PlaygroundConfig(TypeDecorator[PlaygroundConfig]):
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[PlaygroundConfig], _: Dialect
    ) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        return value.model_dump()

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[PlaygroundConfig]:
        if value is None:
            return None
        return PlaygroundConfig.model_validate(value)


class _ConnectionConfig(TypeDecorator[ConnectionConfig]):
    cache_ok = True
    impl = JSON_
    _adapter: TypeAdapter[ConnectionConfig] = TypeAdapter(ConnectionConfig)

    def process_bind_param(
        self, value: Optional[ConnectionConfig], _: Dialect
    ) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        return value.model_dump()

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[ConnectionConfig]:
        if value is None:
            return None
        return self._adapter.validate_python(value)


class _EvaluatorDefinition(TypeDecorator[EvaluatorDefinition]):
    cache_ok = True
    impl = JSON_

    def process_bind_param(
        self, value: Optional[EvaluatorDefinition], _: Dialect
    ) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        # JSON mode so the enum members (model provider, template format) store as values.
        return value.model_dump(mode="json")

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[EvaluatorDefinition]:
        if value is None:
            return None
        return EvaluatorDefinitionRootModel.model_validate(value).root


class _ExperimentLogDetail(TypeDecorator[ExperimentLogDetail]):
    cache_ok = True
    impl = JSON_
    _adapter: TypeAdapter[ExperimentLogDetail] = TypeAdapter(ExperimentLogDetail)

    def process_bind_param(
        self, value: Optional[ExperimentLogDetail], _: Dialect
    ) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        return value.model_dump()

    def process_result_value(
        self, value: Optional[dict[str, Any]], _: Dialect
    ) -> Optional[ExperimentLogDetail]:
        if value is None:
            return None
        return self._adapter.validate_python(value)


class ExperimentRunOutput(TypedDict, total=False):
    task_output: Any


class Base(DeclarativeBase):
    # Enforce best practices for naming constraints
    # https://alembic.sqlalchemy.org/en/latest/naming.html#integration-of-naming-conventions-into-operations-autogenerate
    metadata = MetaData(
        schema=get_env_database_schema(),
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_`%(constraint_name)s`",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        },
    )
    type_annotation_map = {
        dict[str, Any]: JsonDict,
        list[dict[str, Any]]: JsonList,
        ExperimentRunOutput: JsonDict,
    }


class HasId(Base):
    __abstract__ = True
    id: Mapped[int] = mapped_column(primary_key=True)


class ProjectTraceRetentionPolicy(HasId):
    __tablename__ = "project_trace_retention_policies"
    name: Mapped[str] = mapped_column(String, nullable=False)
    cron_expression: Mapped[TraceRetentionCronExpression] = mapped_column(
        _TraceRetentionCronExpression, nullable=False
    )
    rule: Mapped[TraceRetentionRule] = mapped_column(_TraceRetentionRule, nullable=False)
    projects: Mapped[list["Project"]] = relationship(
        "Project", back_populates="trace_retention_policy", uselist=True
    )


class Project(HasId):
    __tablename__ = "projects"
    name: Mapped[str]
    description: Mapped[Optional[str]]
    gradient_start_color: Mapped[str] = mapped_column(
        String,
        server_default=text("'#5bdbff'"),
    )

    gradient_end_color: Mapped[str] = mapped_column(
        String,
        server_default=text("'#1c76fc'"),
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    trace_retention_policy_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("project_trace_retention_policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    cleanup_retry_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    trace_retention_policy: Mapped[Optional[ProjectTraceRetentionPolicy]] = relationship(
        "ProjectTraceRetentionPolicy",
        back_populates="projects",
    )
    traces: WriteOnlyMapped[list["Trace"]] = relationship(
        "Trace",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=True,
    )

    __table_args__ = (
        Index(
            "ix_projects_live_name",
            "name",
            unique=True,
            postgresql_where=text(live_row_predicate()),
            sqlite_where=text(live_row_predicate()),
        ),
        Index(
            "ix_projects_tombstoned",
            "deleted_at",
            "id",
            postgresql_where=text(tombstoned_row_predicate()),
            sqlite_where=text(tombstoned_row_predicate()),
        ),
        dict(sqlite_autoincrement=True),
    )


class ProjectSession(HasId):
    __tablename__ = "project_sessions"
    session_id: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    start_time: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False)
    end_time: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False)
    last_span_ingested_at: Mapped[Optional[datetime]] = mapped_column(
        UtcTimeStamp,
        nullable=True,
    )
    # Deleting a session deletes its traces (ON DELETE CASCADE) rather than detaching them.
    traces: Mapped[list["Trace"]] = relationship(
        "Trace",
        back_populates="project_session",
        uselist=True,
        passive_deletes="all",
    )
    __table_args__ = (
        Index(
            "ix_project_sessions_project_id_start_time",
            "project_id",
            text("start_time DESC"),
        ),
        Index(
            "ix_project_sessions_project_id_end_time",
            "project_id",
            text("end_time DESC"),
        ),
        Index(
            "ix_project_sessions_project_id_last_span_ingested_at",
            "project_id",
            "last_span_ingested_at",
            postgresql_where=column("last_span_ingested_at").is_not(None),
            sqlite_where=column("last_span_ingested_at").is_not(None),
        ),
    )


class Trace(HasId):
    __tablename__ = "traces"
    project_rowid: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    trace_id: Mapped[str]
    project_session_rowid: Mapped[Optional[int]] = mapped_column(
        ForeignKey("project_sessions.id", ondelete="CASCADE"),
        index=True,
    )
    start_time: Mapped[datetime] = mapped_column(UtcTimeStamp)
    end_time: Mapped[datetime] = mapped_column(UtcTimeStamp)
    last_span_ingested_at: Mapped[Optional[datetime]] = mapped_column(
        UtcTimeStamp,
        nullable=True,
    )

    @hybrid_property
    def latency_ms(self) -> float:
        return (self.end_time - self.start_time).total_seconds() * 1000

    @latency_ms.inplace.expression
    @classmethod
    def _latency_ms_expression(cls) -> ColumnElement[float]:
        return LatencyMs(cls.start_time, cls.end_time)

    project: Mapped["Project"] = relationship(
        "Project",
        back_populates="traces",
    )
    spans: Mapped[list["Span"]] = relationship(
        "Span",
        back_populates="trace",
        cascade="all, delete-orphan",
        uselist=True,
    )
    project_session: Mapped[ProjectSession] = relationship(
        "ProjectSession",
        back_populates="traces",
    )
    experiment_runs: Mapped[list["ExperimentRun"]] = relationship(
        primaryjoin="foreign(ExperimentRun.trace_id) == Trace.trace_id",
        back_populates="trace",
    )
    span_costs: Mapped[list["SpanCost"]] = relationship(
        "SpanCost",
        back_populates="trace",
        cascade="all, delete-orphan",
        uselist=True,
    )
    __table_args__ = (
        UniqueConstraint(
            "trace_id",
        ),
        Index(
            "ix_traces_project_rowid_start_time",
            "project_rowid",
            text("start_time DESC"),
        ),
        Index(
            "ix_traces_project_rowid_last_span_ingested_at",
            "project_rowid",
            "last_span_ingested_at",
            postgresql_where=column("last_span_ingested_at").is_not(None),
            sqlite_where=column("last_span_ingested_at").is_not(None),
        ),
    )


class Span(HasId):
    __tablename__ = "spans"
    trace_rowid: Mapped[int] = mapped_column(
        ForeignKey("traces.id", ondelete="CASCADE"),
        index=True,
    )
    span_id: Mapped[str]
    parent_id: Mapped[Optional[str]] = mapped_column(index=True)
    name: Mapped[str]
    span_kind: Mapped[str]
    start_time: Mapped[datetime] = mapped_column(UtcTimeStamp, index=True)
    end_time: Mapped[datetime] = mapped_column(UtcTimeStamp)
    attributes: Mapped[dict[str, Any]]
    events: Mapped[list[dict[str, Any]]]
    status_code: Mapped[str] = mapped_column(
        CheckConstraint("status_code IN ('OK', 'ERROR', 'UNSET')", name="valid_status")
    )
    status_message: Mapped[str]

    # TODO(mikeldking): is computed columns possible here
    cumulative_error_count: Mapped[int]
    cumulative_llm_token_count_prompt: Mapped[int]
    cumulative_llm_token_count_completion: Mapped[int]
    llm_token_count_prompt: Mapped[Optional[int]]
    llm_token_count_completion: Mapped[Optional[int]]

    @hybrid_property
    def latency_ms(self) -> float:
        return (self.end_time - self.start_time).total_seconds() * 1000

    @latency_ms.inplace.expression
    @classmethod
    def _latency_ms_expression(cls) -> ColumnElement[float]:
        return LatencyMs(cls.start_time, cls.end_time)

    @hybrid_property
    def input_value(self) -> Any:
        return get_attribute_value(self.attributes, INPUT_VALUE)

    @input_value.inplace.expression
    @classmethod
    def _input_value_expression(cls) -> ColumnElement[Any]:
        return cls.attributes[INPUT_VALUE]

    @hybrid_property
    def input_value_first_101_chars(self) -> str | None:
        if (v := get_attribute_value(self.attributes, INPUT_VALUE)) is None:
            return None
        return str(v)[:101]

    @input_value_first_101_chars.inplace.expression
    @classmethod
    def _input_value_first_101_chars_expression(cls) -> ColumnElement[str | None]:
        return case(
            (
                cls.attributes[INPUT_VALUE] != sql.null(),
                func.substr(cls.attributes[INPUT_VALUE].as_string(), 1, 101),
            ),
        )

    @hybrid_property
    def input_mime_type(self) -> Any:
        return get_attribute_value(self.attributes, INPUT_MIME_TYPE)

    @input_mime_type.inplace.expression
    @classmethod
    def _input_mime_type_expression(cls) -> ColumnElement[Any]:
        return cls.attributes[INPUT_MIME_TYPE]

    @hybrid_property
    def output_value(self) -> Any:
        return get_attribute_value(self.attributes, OUTPUT_VALUE)

    @output_value.inplace.expression
    @classmethod
    def _output_value_expression(cls) -> ColumnElement[Any]:
        return cls.attributes[OUTPUT_VALUE]

    @hybrid_property
    def output_value_first_101_chars(self) -> str | None:
        if (v := get_attribute_value(self.attributes, OUTPUT_VALUE)) is None:
            return None
        return str(v)[:101]

    @output_value_first_101_chars.inplace.expression
    @classmethod
    def _output_value_first_101_chars_expression(cls) -> ColumnElement[str | None]:
        return case(
            (
                cls.attributes[OUTPUT_VALUE] != sql.null(),
                func.substr(cls.attributes[OUTPUT_VALUE].as_string(), 1, 101),
            ),
        )

    @hybrid_property
    def output_mime_type(self) -> Any:
        return get_attribute_value(self.attributes, OUTPUT_MIME_TYPE)

    @output_mime_type.inplace.expression
    @classmethod
    def _output_mime_type_expression(cls) -> ColumnElement[Any]:
        return cls.attributes[OUTPUT_MIME_TYPE]

    @hybrid_property
    def user_id(self) -> Any:
        return get_attribute_value(self.attributes, USER_ID)

    @user_id.inplace.expression
    @classmethod
    def _user_id_expression(cls) -> ColumnElement[Any]:
        return cls.attributes[USER_ID]

    @hybrid_property
    def llm_model_name(self) -> Any:
        return get_attribute_value(self.attributes, LLM_MODEL_NAME)

    @llm_model_name.inplace.expression
    @classmethod
    def _llm_model_name_expression(cls) -> ColumnElement[Any]:
        return cls.attributes[LLM_MODEL_NAME]

    @hybrid_property
    def metadata_(self) -> Any:
        return get_attribute_value(self.attributes, METADATA)

    @metadata_.inplace.expression
    @classmethod
    def _metadata_expression(cls) -> ColumnElement[Any]:
        return cls.attributes[METADATA]

    @hybrid_property
    def num_documents(self) -> int:
        if self.span_kind.upper() == "RERANKER":
            reranker_documents = get_attribute_value(self.attributes, RERANKER_OUTPUT_DOCUMENTS)
            return len(reranker_documents) if isinstance(reranker_documents, Sequence) else 0
        retrieval_documents = get_attribute_value(self.attributes, RETRIEVAL_DOCUMENTS)
        return len(retrieval_documents) if isinstance(retrieval_documents, Sequence) else 0

    @num_documents.inplace.expression
    @classmethod
    def _num_documents_expression(cls) -> ColumnElement[int]:
        return NumDocuments(cls.attributes, cls.span_kind)

    @hybrid_property
    def cumulative_llm_token_count_total(self) -> int:
        return self.cumulative_llm_token_count_prompt + self.cumulative_llm_token_count_completion

    @cumulative_llm_token_count_total.inplace.expression
    @classmethod
    def _cumulative_llm_token_count_total_expression(cls) -> ColumnElement[int]:
        return cls.cumulative_llm_token_count_prompt + cls.cumulative_llm_token_count_completion

    @hybrid_property
    def llm_token_count_total(self) -> int:
        return (self.llm_token_count_prompt or 0) + (self.llm_token_count_completion or 0)

    @llm_token_count_total.inplace.expression
    @classmethod
    def _llm_token_count_total_expression(cls) -> ColumnElement[int]:
        return coalesce(
            coalesce(cls.llm_token_count_prompt, 0) + coalesce(cls.llm_token_count_completion, 0),
            0,
        )

    trace: Mapped["Trace"] = relationship("Trace", back_populates="spans")
    span_annotations: Mapped[list["SpanAnnotation"]] = relationship(
        back_populates="span", passive_deletes="all"
    )
    document_annotations: Mapped[list["DocumentAnnotation"]] = relationship(
        back_populates="span", passive_deletes="all"
    )
    dataset_examples: Mapped[list["DatasetExample"]] = relationship(back_populates="span")
    span_cost: Mapped[Optional["SpanCost"]] = relationship(
        back_populates="span", passive_deletes="all"
    )

    __table_args__ = (
        UniqueConstraint(
            "span_id",
            sqlite_on_conflict="IGNORE",
        ),
        Index(
            "ix_spans_session_id",
            column("attributes", JSON_)[["session", "id"]].as_string(),
            postgresql_where=column("attributes", JSON_)[["session", "id"]]
            .as_string()
            .is_not(None),
            sqlite_where=column("attributes", JSON_)[["session", "id"]].as_string().is_not(None),
        ),
        Index(
            "ix_spans_user_id",
            column("attributes", JSON_)[["user", "id"]].as_string(),
            postgresql_where=column("attributes", JSON_)[["user", "id"]].as_string().is_not(None),
            sqlite_where=column("attributes", JSON_)[["user", "id"]].as_string().is_not(None),
        ),
    )


class LatencyMs(expression.FunctionElement[float]):
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    inherit_cache = True
    type = Float()
    name = "latency_ms"


@compiles(LatencyMs)
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    start_time, end_time = list(element.clauses)
    return compiler.process(
        (func.extract("EPOCH", end_time) - func.extract("EPOCH", start_time)) * 1000,
        **kw,
    )


@compiles(LatencyMs, "sqlite")
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    start_time, end_time = list(element.clauses)
    # time_sub (sqlean's time extension) returns exact integer nanoseconds,
    # unlike unixepoch(..., 'subsec') which keeps only milliseconds.
    nanoseconds = func.time_sub(func.time_parse(end_time), func.time_parse(start_time))
    # .op("/") rather than "/": SQLAlchemy renders "/" as "x / (y + 0.0)" on SQLite.
    return compiler.process(nanoseconds.op("/")(1e6), **kw)


class NumDocuments(expression.FunctionElement[int]):
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    inherit_cache = True
    type = Integer()
    name = "num_documents"


@compiles(NumDocuments)
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    attributes, span_kind = list(element.clauses)
    retrieval_docs = attributes[RETRIEVAL_DOCUMENTS]
    num_retrieval_docs: Case[Any] | coalesce[Any]
    reranker_docs = attributes[RERANKER_OUTPUT_DOCUMENTS]
    num_reranker_docs: Case[Any] | coalesce[Any]
    if isinstance(compiler, SQLiteCompiler):
        # SQLite's json_array_length returns 0 for non-array values
        num_retrieval_docs = coalesce(func.json_array_length(retrieval_docs), 0)
        num_reranker_docs = coalesce(func.json_array_length(reranker_docs), 0)
    else:
        # PostgreSQL's jsonb_array_length throws "cannot get array length of a scalar"
        # for non-array values, so check the type first
        num_retrieval_docs = sql.case(
            (func.jsonb_typeof(retrieval_docs) == "array", func.jsonb_array_length(retrieval_docs)),
            else_=0,
        )
        num_reranker_docs = sql.case(
            (func.jsonb_typeof(reranker_docs) == "array", func.jsonb_array_length(reranker_docs)),
            else_=0,
        )

    return compiler.process(
        sql.case(
            (func.upper(span_kind) == "RERANKER", num_reranker_docs),
            else_=num_retrieval_docs,
        ),
        **kw,
    )


class SafeJsonFloat(expression.FunctionElement[float]):
    """A JSON value as a number, or NULL when it is not one.

    `CAST(jsonb AS FLOAT)` succeeds only while every row holds a number: a
    single string value aborts the whole statement with `cannot cast jsonb
    string to type double precision`. JSON columns are schemaless, so whether a
    filter works becomes a property of the data rather than of the expression.

    Shared by the span and experiment filter DSLs -- both compare against
    schemaless JSON, and a partial conversion is a per-row failure in either.
    """

    type = Float()
    inherit_cache = True


class SafeJsonBoolean(expression.FunctionElement[bool]):
    """A JSON value as a boolean, or NULL when it is not one.

    As `SafeJsonFloat`, and additionally normalizing the three encodings a JSON
    boolean arrives in: a real boolean, the strings `"true"`/`"false"`, and
    `1`/`0`.
    """

    type = Boolean()
    inherit_cache = True


@compiles(SafeJsonFloat)
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    value = compiler.process(list(element.clauses)[0], **kw)
    scalar = f"json_extract({value}, '$')"
    return (
        f"CASE WHEN json_type({value}) IN ('integer', 'real') THEN CAST({value} AS FLOAT) "
        f"WHEN json_type({value}) = 'text' THEN CASE WHEN json_valid({scalar}) "
        f"AND json_type({scalar}) IN ('integer', 'real') THEN CAST({scalar} AS FLOAT) END END"
    )


@compiles(SafeJsonFloat, "postgresql")
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    value = compiler.process(list(element.clauses)[0], **kw)
    # `strict` matters: in lax mode a jsonpath auto-unwraps arrays, so
    # `$.double()` applied to `[1, 2]` returns 1 and the row matches a
    # comparison against a number it does not hold. SQLite yields NULL for the
    # same value, so lax mode is also a cross-dialect divergence.
    converted = f"jsonb_path_query_first({value}, 'strict $.double()', '{{}}'::jsonb, true)"
    return f"CAST({converted} AS NUMERIC)"


@compiles(SafeJsonBoolean)
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    value = compiler.process(list(element.clauses)[0], **kw)
    scalar = f"lower(json_extract({value}, '$'))"
    # SQLite's JSON functions return booleans as integers (JSON_QUOTE of an
    # extracted true is '1', whose json_type is 'integer'), so real JSON
    # booleans arrive here as 1/0 rather than 'true'/'false'.
    return (
        f"CASE json_type({value}) WHEN 'true' THEN 1 WHEN 'false' THEN 0 "
        f"WHEN 'integer' THEN CASE json_extract({value}, '$') WHEN 1 THEN 1 WHEN 0 THEN 0 END "
        f"WHEN 'text' THEN CASE {scalar} WHEN 'true' THEN 1 WHEN 'false' THEN 0 END END"
    )


@compiles(SafeJsonBoolean, "postgresql")
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    value = compiler.process(list(element.clauses)[0], **kw)
    # The jsonpath `.boolean()` method requires PostgreSQL 17; this CASE works
    # on every supported version.
    scalar = f"({value} #>> '{{}}')"
    return (
        f"CASE jsonb_typeof({value}) WHEN 'boolean' THEN CAST({scalar} AS BOOLEAN) "
        f"WHEN 'string' THEN CASE lower{scalar} WHEN 'true' THEN true WHEN 'false' THEN false END "
        f"WHEN 'number' THEN CASE {scalar} WHEN '1' THEN true WHEN '0' THEN false END END"
    )


class TextContains(expression.FunctionElement[str]):
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    inherit_cache = True
    type = String()
    name = "text_contains"


@compiles(TextContains)
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    string, substring = list(element.clauses)
    return compiler.process(string.contains(substring), **kw)


@compiles(TextContains, "postgresql")
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    string, substring = list(element.clauses)
    return compiler.process(func.strpos(string, substring) > 0, **kw)


@compiles(TextContains, "sqlite")
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    string, substring = list(element.clauses)
    return compiler.process(func.text_contains(string, substring) > 0, **kw)


class CaseInsensitiveContains(expression.FunctionElement[bool]):
    # See https://docs.sqlalchemy.org/en/20/core/compiler.html
    inherit_cache = True
    type = Boolean()
    name = "case_insensitive_contains"


@compiles(CaseInsensitiveContains)
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    string, substring = list(element.clauses)
    result = compiler.process(func.lower(string).contains(func.lower(substring)), **kw)
    return result


@compiles(CaseInsensitiveContains, "postgresql")
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    string, substring = list(element.clauses)
    escaped = func.replace(
        func.replace(func.replace(substring, "\\", "\\\\"), "%", "\\%"), "_", "\\_"
    )
    pattern = func.concat("%", escaped, "%")
    result = compiler.process(string.ilike(pattern), **kw)
    return result


@compiles(CaseInsensitiveContains, "sqlite")
def _(element: Any, compiler: SQLCompiler, **kw: Any) -> str:
    # sqlean's `text_casefold`, not `text_lower`: case folding is the operation
    # Unicode defines for caseless matching.
    string, substring = list(element.clauses)
    result = compiler.process(
        func.text_contains(func.text_casefold(string), func.text_casefold(substring)), **kw
    )
    return result


async def init_models(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(
            insert(Project).values(
                name="default",
                description="default project",
            )
        )


class SpanAnnotation(HasId):
    __tablename__ = "span_annotations"
    id: Mapped[int] = mapped_column(_Integer, primary_key=True)
    span_rowid: Mapped[int] = mapped_column(
        ForeignKey("spans.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str]
    label: Mapped[Optional[str]]
    score: Mapped[Optional[float]]
    explanation: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    annotator_kind: Mapped[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = mapped_column(
        CheckConstraint(
            "annotator_kind IN ('LLM', 'CODE', 'HUMAN', 'DECISION', 'AGENT')",
            name="valid_annotator_kind",
        ),
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    identifier: Mapped[str] = mapped_column(
        String,
        server_default="",
        nullable=False,
    )
    source: Mapped[Literal["API", "APP"]] = mapped_column(
        CheckConstraint("source IN ('API', 'APP')", name="valid_source"),
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    span: Mapped["Span"] = relationship(back_populates="span_annotations")
    user: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (
        UniqueConstraint(
            "name",
            "span_rowid",
            "identifier",
        ),
        dict(sqlite_autoincrement=True),
    )


class TraceAnnotation(HasId):
    __tablename__ = "trace_annotations"
    id: Mapped[int] = mapped_column(_Integer, primary_key=True)
    trace_rowid: Mapped[int] = mapped_column(
        ForeignKey("traces.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str]
    label: Mapped[Optional[str]]
    score: Mapped[Optional[float]]
    explanation: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    annotator_kind: Mapped[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = mapped_column(
        CheckConstraint(
            "annotator_kind IN ('LLM', 'CODE', 'HUMAN', 'DECISION', 'AGENT')",
            name="valid_annotator_kind",
        ),
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    identifier: Mapped[str] = mapped_column(
        String,
        server_default="",
        nullable=False,
    )
    source: Mapped[Literal["API", "APP"]] = mapped_column(
        CheckConstraint("source IN ('API', 'APP')", name="valid_source"),
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    __table_args__ = (
        UniqueConstraint(
            "name",
            "trace_rowid",
            "identifier",
        ),
        dict(sqlite_autoincrement=True),
    )


class DocumentAnnotation(HasId):
    __tablename__ = "document_annotations"
    id: Mapped[int] = mapped_column(_Integer, primary_key=True)
    span_rowid: Mapped[int] = mapped_column(
        ForeignKey("spans.id", ondelete="CASCADE"),
        index=True,
    )
    document_position: Mapped[int]
    name: Mapped[str]
    label: Mapped[Optional[str]]
    score: Mapped[Optional[float]]
    explanation: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    annotator_kind: Mapped[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = mapped_column(
        CheckConstraint(
            "annotator_kind IN ('LLM', 'CODE', 'HUMAN', 'DECISION', 'AGENT')",
            name="valid_annotator_kind",
        ),
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    identifier: Mapped[str] = mapped_column(
        String,
        server_default="",
        nullable=False,
    )
    source: Mapped[Literal["API", "APP"]] = mapped_column(
        CheckConstraint("source IN ('API', 'APP')", name="valid_source"),
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    span: Mapped["Span"] = relationship(back_populates="document_annotations")

    __table_args__ = (
        UniqueConstraint(
            "name",
            "span_rowid",
            "document_position",
            "identifier",
            name="uq_document_annotations_name_span_rowid_document_pos_identifier",
        ),
        dict(sqlite_autoincrement=True),
    )


class ProjectSessionAnnotation(HasId):
    __tablename__ = "project_session_annotations"
    project_session_id: Mapped[int] = mapped_column(
        ForeignKey("project_sessions.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str]
    label: Mapped[Optional[str]]
    score: Mapped[Optional[float]]
    explanation: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    annotator_kind: Mapped[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = mapped_column(
        CheckConstraint(
            "annotator_kind IN ('LLM', 'CODE', 'HUMAN', 'DECISION', 'AGENT')",
            name="valid_annotator_kind",
        ),
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    identifier: Mapped[str] = mapped_column(
        String,
        server_default="",
        nullable=False,
    )
    source: Mapped[Literal["API", "APP"]] = mapped_column(
        CheckConstraint("source IN ('API', 'APP')", name="valid_source"),
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    __table_args__ = (
        UniqueConstraint(
            "name",
            "project_session_id",
            "identifier",
        ),
        dict(sqlite_autoincrement=True),
    )


class Dataset(HasId):
    __tablename__ = "datasets"
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    user: Mapped[Optional["User"]] = relationship("User")
    experiment_tags: Mapped[list["ExperimentTag"]] = relationship(
        "ExperimentTag", back_populates="dataset", passive_deletes="all"
    )
    datasets_dataset_labels: Mapped[list["DatasetsDatasetLabel"]] = relationship(
        "DatasetsDatasetLabel", back_populates="dataset", passive_deletes="all"
    )
    dataset_evaluators: Mapped[list["DatasetEvaluators"]] = relationship(
        "DatasetEvaluators", back_populates="dataset", passive_deletes="all", uselist=True
    )

    @hybrid_property
    def example_count(self) -> Optional[int]:
        if hasattr(self, "_example_count_value"):
            assert isinstance(self._example_count_value, int)
            return self._example_count_value
        return None

    @example_count.inplace.expression
    def _example_count(cls) -> ColumnElement[int]:
        return (
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (DatasetExampleRevision.revision_kind == "CREATE", 1),
                            (DatasetExampleRevision.revision_kind == "DELETE", -1),
                            else_=0,
                        )
                    ),
                    0,
                )
            )
            .select_from(DatasetExampleRevision)
            .join(
                DatasetExample,
                onclause=DatasetExample.id == DatasetExampleRevision.dataset_example_id,
            )
            .filter(DatasetExample.dataset_id == cls.id)
            .label("example_count")
        )

    async def load_example_count(self, session: AsyncSession) -> None:
        if not hasattr(self, "_example_count_value"):
            self._example_count_value = await session.scalar(
                select(
                    func.coalesce(
                        func.sum(
                            case(
                                (DatasetExampleRevision.revision_kind == "CREATE", 1),
                                (DatasetExampleRevision.revision_kind == "DELETE", -1),
                                else_=0,
                            )
                        ),
                        0,
                    )
                )
                .select_from(DatasetExampleRevision)
                .join(
                    DatasetExample,
                    onclause=DatasetExample.id == DatasetExampleRevision.dataset_example_id,
                )
                .filter(DatasetExample.dataset_id == self.id)
            )


class DatasetLabel(HasId):
    __tablename__ = "dataset_labels"
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[Optional[str]]
    color: Mapped[str] = mapped_column(_HexColor, nullable=False)
    datasets_dataset_labels: Mapped[list["DatasetsDatasetLabel"]] = relationship(
        "DatasetsDatasetLabel", back_populates="dataset_label", passive_deletes="all"
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user: Mapped[Optional["User"]] = relationship("User")


class DatasetsDatasetLabel(Base):
    __tablename__ = "datasets_dataset_labels"
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"),
    )
    dataset_label_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_labels.id", ondelete="CASCADE"),
        # index on the second element of the composite primary key
        index=True,
    )
    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="datasets_dataset_labels")
    dataset_label: Mapped["DatasetLabel"] = relationship(
        "DatasetLabel", back_populates="datasets_dataset_labels"
    )

    __table_args__ = (
        PrimaryKeyConstraint(
            "dataset_id",
            "dataset_label_id",
        ),
    )


class DatasetVersion(HasId):
    __tablename__ = "dataset_versions"
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"),
        index=True,
    )
    description: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    user: Mapped[Optional["User"]] = relationship("User")


class DatasetExample(HasId):
    __tablename__ = "dataset_examples"
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"),
    )
    span_rowid: Mapped[Optional[int]] = mapped_column(
        ForeignKey("spans.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    external_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "dataset_id",
            "external_id",
        ),
    )

    span: Mapped[Optional[Span]] = relationship(back_populates="dataset_examples")
    dataset_splits_dataset_examples: Mapped[list["DatasetSplitDatasetExample"]] = relationship(
        "DatasetSplitDatasetExample",
        back_populates="dataset_example",
        passive_deletes="all",
    )
    experiment_dataset_examples: Mapped[list["ExperimentDatasetExample"]] = relationship(
        "ExperimentDatasetExample",
        back_populates="dataset_example",
        passive_deletes="all",
    )

    __table_args__ = (UniqueConstraint("dataset_id", "external_id"),)


class DatasetExampleRevision(HasId):
    __tablename__ = "dataset_example_revisions"
    dataset_example_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_examples.id", ondelete="CASCADE"),
    )
    dataset_version_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        index=True,
    )
    input: Mapped[dict[str, Any]]
    output: Mapped[dict[str, Any]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    content_hash: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True, index=True)
    revision_kind: Mapped[str] = mapped_column(
        CheckConstraint(
            "revision_kind IN ('CREATE', 'PATCH', 'DELETE')", name="valid_revision_kind"
        ),
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())

    dataset_example: Mapped["DatasetExample"] = relationship("DatasetExample")
    experiment_dataset_examples: Mapped[list["ExperimentDatasetExample"]] = relationship(
        "ExperimentDatasetExample",
        back_populates="dataset_example_revision",
        passive_deletes="all",
    )

    __table_args__ = (
        UniqueConstraint(
            "dataset_example_id",
            "dataset_version_id",
        ),
    )


class DatasetSplit(HasId):
    __tablename__ = "dataset_splits"

    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    description: Mapped[Optional[str]]
    color: Mapped[str] = mapped_column(String, nullable=False)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    dataset_splits_dataset_examples: Mapped[list["DatasetSplitDatasetExample"]] = relationship(
        "DatasetSplitDatasetExample",
        back_populates="dataset_split",
        passive_deletes="all",
    )
    experiment_dataset_splits: Mapped[list["ExperimentDatasetSplit"]] = relationship(
        "ExperimentDatasetSplit",
        back_populates="dataset_split",
        passive_deletes="all",
    )


class DatasetSplitDatasetExample(Base):
    __tablename__ = "dataset_splits_dataset_examples"
    dataset_split_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_splits.id", ondelete="CASCADE"),
    )
    dataset_example_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_examples.id", ondelete="CASCADE"),
        index=True,
    )
    dataset_split: Mapped["DatasetSplit"] = relationship(
        "DatasetSplit", back_populates="dataset_splits_dataset_examples"
    )
    dataset_example: Mapped["DatasetExample"] = relationship(
        "DatasetExample", back_populates="dataset_splits_dataset_examples"
    )
    __table_args__ = (
        PrimaryKeyConstraint(
            "dataset_split_id",
            "dataset_example_id",
        ),
    )


class Experiment(HasId):
    __tablename__ = "experiments"
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"),
        index=True,
    )
    dataset_version_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str]
    description: Mapped[Optional[str]]
    repetitions: Mapped[int]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    is_ephemeral: Mapped[bool] = mapped_column(
        default=False,
        server_default=sa.false(),
    )
    project_name: Mapped[Optional[str]] = mapped_column(index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    user: Mapped[Optional["User"]] = relationship("User")
    experiment_dataset_splits: Mapped[list["ExperimentDatasetSplit"]] = relationship(
        "ExperimentDatasetSplit",
        back_populates="experiment",
        passive_deletes="all",
    )
    experiment_dataset_examples: Mapped[list["ExperimentDatasetExample"]] = relationship(
        "ExperimentDatasetExample",
        back_populates="experiment",
        passive_deletes="all",
    )
    experiment_tags: Mapped[list["ExperimentTag"]] = relationship(
        "ExperimentTag", back_populates="experiment", passive_deletes="all"
    )
    __table_args__ = (
        Index(
            "ix_experiments_ephemeral_updated_at",
            "updated_at",
            postgresql_where=text("is_ephemeral IS TRUE"),
            sqlite_where=text("is_ephemeral IS TRUE"),
        ),
    )


class ExperimentDatasetSplit(Base):
    __tablename__ = "experiments_dataset_splits"
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
    )
    dataset_split_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_splits.id", ondelete="CASCADE"),
        index=True,
    )
    experiment: Mapped["Experiment"] = relationship(
        "Experiment", back_populates="experiment_dataset_splits"
    )
    dataset_split: Mapped["DatasetSplit"] = relationship(
        "DatasetSplit", back_populates="experiment_dataset_splits"
    )
    __table_args__ = (
        PrimaryKeyConstraint(
            "experiment_id",
            "dataset_split_id",
        ),
    )


class ExperimentDatasetExample(Base):
    __tablename__ = "experiments_dataset_examples"
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
    )
    dataset_example_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_examples.id", ondelete="CASCADE"),
        index=True,
    )
    dataset_example_revision_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_example_revisions.id", ondelete="CASCADE"),
        index=True,
    )
    experiment: Mapped["Experiment"] = relationship(
        "Experiment", back_populates="experiment_dataset_examples"
    )
    dataset_example: Mapped["DatasetExample"] = relationship(
        "DatasetExample", back_populates="experiment_dataset_examples"
    )
    dataset_example_revision: Mapped["DatasetExampleRevision"] = relationship(
        "DatasetExampleRevision", back_populates="experiment_dataset_examples"
    )
    __table_args__ = (
        PrimaryKeyConstraint(
            "experiment_id",
            "dataset_example_id",
        ),
    )


class ExperimentRun(HasId):
    __tablename__ = "experiment_runs"
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
    )
    dataset_example_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_examples.id", ondelete="CASCADE"),
        index=True,
    )
    repetition_number: Mapped[int]
    trace_id: Mapped[Optional[str]]
    output: Mapped[ExperimentRunOutput]
    start_time: Mapped[datetime] = mapped_column(UtcTimeStamp)
    end_time: Mapped[datetime] = mapped_column(UtcTimeStamp)
    prompt_token_count: Mapped[Optional[int]]
    completion_token_count: Mapped[Optional[int]]
    error: Mapped[Optional[str]]

    @hybrid_property
    def latency_ms(self) -> float:
        return (self.end_time - self.start_time).total_seconds() * 1000

    @latency_ms.inplace.expression
    @classmethod
    def _latency_expression(cls) -> ColumnElement[float]:
        return LatencyMs(cls.start_time, cls.end_time)

    trace: Mapped["Trace"] = relationship(
        primaryjoin="foreign(ExperimentRun.trace_id) == Trace.trace_id",
        back_populates="experiment_runs",
    )
    annotations: Mapped[list["ExperimentRunAnnotation"]] = relationship(
        back_populates="experiment_run", passive_deletes="all"
    )

    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "dataset_example_id",
            "repetition_number",
        ),
    )


class ExperimentRunAnnotation(HasId):
    __tablename__ = "experiment_run_annotations"
    experiment_run_id: Mapped[int] = mapped_column(
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
    )
    name: Mapped[str]
    annotator_kind: Mapped[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = mapped_column(
        CheckConstraint(
            "annotator_kind IN ('LLM', 'CODE', 'HUMAN', 'DECISION', 'AGENT')",
            name="valid_annotator_kind",
        ),
    )
    label: Mapped[Optional[str]]
    score: Mapped[Optional[float]]
    explanation: Mapped[Optional[str]]
    trace_id: Mapped[Optional[str]]
    error: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    start_time: Mapped[datetime] = mapped_column(UtcTimeStamp)
    end_time: Mapped[datetime] = mapped_column(UtcTimeStamp)

    experiment_run: Mapped["ExperimentRun"] = relationship(
        back_populates="annotations",
    )

    __table_args__ = (
        UniqueConstraint(
            "experiment_run_id",
            "name",
        ),
    )


class ExperimentTag(HasId):
    __tablename__ = "experiment_tags"
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
    )
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"),
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    name: Mapped[str]
    description: Mapped[Optional[str]]
    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="experiment_tags")
    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="experiment_tags")
    user: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (UniqueConstraint("dataset_id", "name"),)


class ExperimentJob(HasId):
    __tablename__ = "experiment_jobs"
    id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        primary_key=True,
    )
    type: Mapped[str] = mapped_column(
        CheckConstraint(
            "type IN ('PROMPT', 'EVAL_ONLY', 'EVALUATOR', 'DECISION')",
            name="valid_type",
        ),
        nullable=False,
    )

    dataset_evaluator_links: Mapped[list["ExperimentDatasetEvaluator"]] = relationship(
        back_populates="execution_config",
        passive_deletes="all",
    )

    # Experiment lifecycle status
    status: Mapped[ExperimentStatus] = mapped_column(
        CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'STOPPED', 'ERROR')",
            name="valid_experiment_status",
        ),
        default="STOPPED",
        server_default="STOPPED",
    )

    # Ownership: claimed_at NOT NULL = running, NULL = not running
    # Updated by heartbeat to maintain claim
    claimed_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)
    claimed_by: Mapped[Optional[str]] = mapped_column(String)

    # Cooldown: earliest time the next stop/resume is allowed
    cooldown_until: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)

    # Per-experiment concurrency limit
    max_concurrency: Mapped[int] = mapped_column(default=10, server_default="10")

    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    experiment: Mapped["Experiment"] = relationship("Experiment")
    logs: WriteOnlyMapped[list["ExperimentLog"]] = relationship(
        back_populates="execution_config",
        passive_deletes="all",
    )

    __mapper_args__ = {
        "polymorphic_on": "type",
        "polymorphic_identity": None,  # Base class is abstract
    }

    __table_args__ = (UniqueConstraint("type", "id"),)


class ExperimentPromptTask(ExperimentJob):
    """Prompt-specific task configuration for an experiment.

    Stores the prompt template, model config, and connection details
    in a dedicated table with proper FKs (e.g., custom_provider_id).
    """

    __tablename__ = "experiment_prompt_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[Literal["PROMPT"]] = mapped_column(
        CheckConstraint("type = 'PROMPT'", name="valid_type"),
        server_default="PROMPT",
        nullable=False,
    )

    # Model identity
    model_provider: Mapped[ModelProvider] = mapped_column(_ModelProvider)
    model_name: Mapped[str] = mapped_column(String)

    # Provider routing (FK)
    custom_provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("generative_model_custom_providers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Prompt definition (complex nested → JSON)
    template_type: Mapped[PromptTemplateType] = mapped_column(_PromptTemplateType)
    template_format: Mapped[PromptTemplateFormat] = mapped_column(String)
    template: Mapped[PromptTemplate] = mapped_column(_PromptTemplate)
    tools: Mapped[Optional[PromptTools]] = mapped_column(_Tools, default=Null(), nullable=True)
    response_format: Mapped[Optional[PromptResponseFormat]] = mapped_column(
        _PromptResponseFormat, default=Null(), nullable=True
    )
    invocation_parameters: Mapped[PromptInvocationParameters] = mapped_column(
        _InvocationParameters, server_default="{}"
    )

    # Connection overrides (SDK-specific)
    connection: Mapped[Optional[ConnectionConfig]] = mapped_column(
        _ConnectionConfig, default=Null(), nullable=True
    )

    # Prompt version (nullable FK)
    prompt_version_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("prompt_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Playground-specific settings (evolving, stored as JSON)
    playground_config: Mapped[Optional[PlaygroundConfig]] = mapped_column(
        _PlaygroundConfig, default=Null(), nullable=True
    )

    # Runtime
    stream_model_output: Mapped[bool] = mapped_column(default=True, server_default="1")

    # Relationships
    custom_provider: Mapped[Optional["GenerativeModelCustomProvider"]] = relationship()

    __mapper_args__ = {
        "polymorphic_identity": "PROMPT",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["type", "id"],
            ["experiment_jobs.type", "experiment_jobs.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "NOT (custom_provider_id IS NOT NULL AND connection IS NOT NULL)",
            name="custom_provider_or_connection",
        ),
    )


class ExperimentEvalOnlyConfig(ExperimentJob):
    """Eval-only execution config — no task, just run evaluators against existing runs.

    Uses single-table inheritance: no extra columns, so no separate table needed.
    Rows live in ``experiment_jobs`` with ``type = 'EVAL_ONLY'``.
    """

    __mapper_args__ = {
        "polymorphic_identity": "EVAL_ONLY",
    }


class ExperimentDecisionTask(ExperimentJob):
    """Decision task configuration for an experiment.

    Each dataset example becomes one decision request, and its answers are the run's
    output. The connection is stored as columns, as a prompt task's is; how examples
    become requests and how answers are scored is frozen in ``config``, so a resumed
    experiment asks and scores exactly as it started.
    """

    __tablename__ = "experiment_decision_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[Literal["DECISION"]] = mapped_column(
        CheckConstraint("type = 'DECISION'", name="valid_type"),
        server_default="DECISION",
        nullable=False,
    )

    # Model identity
    model_provider: Mapped[ModelProvider] = mapped_column(_ModelProvider)
    model_name: Mapped[str] = mapped_column(String)

    # Provider routing: a custom provider, or a built-in one with an optional endpoint
    custom_provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("generative_model_custom_providers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    base_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    config: Mapped[DecisionTaskConfig] = mapped_column(_DecisionTaskConfig, nullable=False)

    # The saved version the definition was copied from, if any; the copy keeps running when
    # the version is deleted.
    decision_version_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("decision_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    __mapper_args__ = {
        "polymorphic_identity": "DECISION",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["type", "id"],
            ["experiment_jobs.type", "experiment_jobs.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "NOT (custom_provider_id IS NOT NULL AND base_url IS NOT NULL)",
            name="custom_provider_or_base_url",
        ),
    )


class ExperimentEvaluatorTask(ExperimentJob):
    """Evaluator task configuration for an experiment.

    The evaluator is the task: each dataset example is judged directly and the verdict is
    the experiment run. ``definition`` freezes the evaluator as it was drafted, or names the
    stored evaluator, so the runner rebuilds the same evaluator on start and on resume.
    """

    __tablename__ = "experiment_evaluator_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[Literal["EVALUATOR"]] = mapped_column(
        CheckConstraint("type = 'EVALUATOR'", name="valid_type"),
        server_default="EVALUATOR",
        nullable=False,
    )

    # The evaluator's name; the run annotations are named after it
    name: Mapped[Identifier] = mapped_column(_Identifier, nullable=False)
    evaluator_kind: Mapped[EvaluatorKind] = mapped_column(
        CheckConstraint(
            "evaluator_kind IN ('LLM', 'CODE', 'BUILTIN', 'DECISION')",
            name="valid_evaluator_kind",
        ),
        nullable=False,
    )
    definition: Mapped[EvaluatorDefinition] = mapped_column(_EvaluatorDefinition, nullable=False)
    input_mapping: Mapped[InputMapping] = mapped_column(_InputMapping, nullable=False)
    output_configs: Mapped[list[OutputConfigType]] = mapped_column(
        _OutputConfigList, nullable=False
    )

    __mapper_args__ = {
        "polymorphic_identity": "EVALUATOR",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["type", "id"],
            ["experiment_jobs.type", "experiment_jobs.id"],
            ondelete="CASCADE",
        ),
    )


class ExperimentDatasetEvaluator(Base):
    """Which dataset evaluators are attached to an experiment execution config."""

    __tablename__ = "experiment_dataset_evaluators"
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiment_jobs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    dataset_evaluator_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_evaluators.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    execution_config: Mapped["ExperimentJob"] = relationship(
        back_populates="dataset_evaluator_links",
    )
    dataset_evaluator: Mapped["DatasetEvaluators"] = relationship()
    __table_args__ = (
        PrimaryKeyConstraint(
            "experiment_id",
            "dataset_evaluator_id",
        ),
    )


class ExperimentLog(HasId):
    """Base row for experiment execution logging.

    Polymorphic on ``category``: TASK and EVAL logs live in subtables
    with proper FK columns; EXPERIMENT logs use single-table inheritance.
    """

    __tablename__ = "experiment_logs"
    # Plain index (alongside the partial ERROR index below): serves the runner's
    # bulk DELETE by experiment_id and the FK cascade when experiments are deleted.
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiment_jobs.id", ondelete="CASCADE"),
        index=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    category: Mapped[ExperimentLogCategory] = mapped_column(
        CheckConstraint(
            "category IN ('TASK', 'EVAL', 'EXPERIMENT')",
            name="valid_event_category",
        ),
    )
    level: Mapped[ExperimentLogLevel] = mapped_column(
        CheckConstraint(
            "level IN ('ERROR', 'WARN', 'INFO')",
            name="valid_event_level",
        ),
    )
    message: Mapped[str] = mapped_column(String)
    detail: Mapped[Optional[ExperimentLogDetail]] = mapped_column(
        _ExperimentLogDetail, nullable=True
    )
    execution_config: Mapped["ExperimentJob"] = relationship(
        back_populates="logs",
    )

    __mapper_args__ = {
        "polymorphic_on": "category",
        "polymorphic_identity": None,
    }
    __table_args__ = (
        UniqueConstraint("category", "id"),
        Index(
            "ix_experiment_logs_experiment_id_occurred_at_errors",
            "experiment_id",
            occurred_at.desc(),
            postgresql_where=text("level = 'ERROR'"),
            sqlite_where=text("level = 'ERROR'"),
        ),
    )


class ExperimentTaskLog(ExperimentLog):
    """Log row tied to a specific task job (dataset_example + repetition)."""

    __tablename__ = "experiment_task_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[Literal["TASK"]] = mapped_column(
        CheckConstraint("category = 'TASK'", name="valid_category"),
        server_default="TASK",
        nullable=False,
    )
    # Indexed for the ON DELETE CASCADE from dataset_examples: without it, each
    # deleted example triggers a full scan of this table.
    dataset_example_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_examples.id", ondelete="CASCADE"),
        index=True,
    )
    repetition_number: Mapped[int] = mapped_column()

    __mapper_args__ = {
        "polymorphic_identity": "TASK",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["category", "id"],
            ["experiment_logs.category", "experiment_logs.id"],
            ondelete="CASCADE",
        ),
    )


class ExperimentEvalLog(ExperimentLog):
    """Log row tied to a specific eval job (experiment_run + evaluator)."""

    __tablename__ = "experiment_eval_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[Literal["EVAL"]] = mapped_column(
        CheckConstraint("category = 'EVAL'", name="valid_category"),
        server_default="EVAL",
        nullable=False,
    )
    # Both FKs indexed for their ON DELETE CASCADEs: experiment deletion cascades
    # here once per experiment_run, and evaluator deletion once per dataset
    # evaluator — unindexed, each cascade delete is a full scan of this table.
    experiment_run_id: Mapped[int] = mapped_column(
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
        index=True,
    )
    dataset_evaluator_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_evaluators.id", ondelete="CASCADE"),
        index=True,
    )

    __mapper_args__ = {
        "polymorphic_identity": "EVAL",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["category", "id"],
            ["experiment_logs.category", "experiment_logs.id"],
            ondelete="CASCADE",
        ),
    )


class ExperimentJobLog(ExperimentLog):
    """Experiment-wide log row (not tied to a single task or eval) — no subtable."""

    __mapper_args__ = {
        "polymorphic_identity": "EXPERIMENT",
    }


class UserRole(HasId):
    __tablename__ = "user_roles"
    name: Mapped[UserRoleName] = mapped_column(unique=True, index=True)
    # Left at the ORM default on purpose: users.user_role_id is ON DELETE CASCADE, so deferring
    # to the database would delete every user in a deleted role.
    users: Mapped[list["User"]] = relationship("User", back_populates="role")


class User(HasId):
    __tablename__ = "users"
    user_role_id: Mapped[int] = mapped_column(
        ForeignKey("user_roles.id", ondelete="CASCADE"),
        index=True,
    )
    role: Mapped["UserRole"] = relationship("UserRole", back_populates="users")
    username: Mapped[str] = mapped_column(nullable=False, unique=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(nullable=True, unique=True, index=True)
    profile_picture_url: Mapped[Optional[str]]
    password_hash: Mapped[Optional[bytes]]
    password_salt: Mapped[Optional[bytes]]
    reset_password: Mapped[bool]
    # OAuth2-specific fields (only used by OAuth2 users)
    oauth2_client_id: Mapped[Optional[str]]
    oauth2_user_id: Mapped[Optional[str]]
    # LDAP-specific field (only used by LDAP users)
    ldap_unique_id: Mapped[Optional[str]]
    auth_method: Mapped[AuthMethod] = mapped_column(
        CheckConstraint("auth_method IN ('LOCAL', 'OAUTH2', 'LDAP')", name="valid_auth_method")
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    password_reset_token: Mapped[Optional["PasswordResetToken"]] = relationship(
        "PasswordResetToken",
        back_populates="user",
        uselist=False,
        passive_deletes="all",
    )
    access_tokens: Mapped[list["AccessToken"]] = relationship(
        "AccessToken", back_populates="user", passive_deletes="all"
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken", back_populates="user", passive_deletes="all"
    )
    api_keys: Mapped[list["ApiKey"]] = relationship(
        "ApiKey", back_populates="user", passive_deletes="all"
    )

    __mapper_args__ = {
        "polymorphic_on": "auth_method",
        "polymorphic_identity": None,  # Base class is abstract
    }

    # Constraint summary (R = Required, N = Must be NULL, O = Optional):
    #
    # | Field            | LOCAL | OAUTH2 | LDAP |
    # |------------------|-------|--------|------|
    # | password         |   R   |   N    |  N   |
    # | email            |   R   |   R    |  *   |
    # | ldap_unique_id   |   N   |   N    |  *   |
    # | oauth2_client_id |   N   |   O    |  N   |
    # | oauth2_user_id   |   N   |   O    |  N   |
    #
    # *: LDAP users must have email OR ldap_unique_id (or both).
    __table_args__ = (
        # LOCAL users: must have password, must NOT have oauth2/ldap fields
        CheckConstraint(
            "auth_method != 'LOCAL' "
            "OR (password_hash IS NOT NULL AND password_salt IS NOT NULL "
            "AND oauth2_client_id IS NULL AND oauth2_user_id IS NULL "
            "AND ldap_unique_id IS NULL)",
            name="local_auth_has_password_no_oauth",
        ),
        # OAUTH2/LDAP users: must NOT have password
        CheckConstraint(
            "auth_method = 'LOCAL' OR (password_hash IS NULL AND password_salt IS NULL)",
            name="non_local_auth_has_no_password",
        ),
        # LDAP users: must NOT have oauth2 fields, must have at least one identifier
        # (email or ldap_unique_id) to prevent orphan accounts that can't be found on login
        CheckConstraint(
            "auth_method != 'LDAP' OR ("
            "oauth2_client_id IS NULL AND oauth2_user_id IS NULL AND "
            "(email IS NOT NULL OR ldap_unique_id IS NOT NULL))",
            name="ldap_auth_valid",
        ),
        # OAUTH2 users: must NOT have ldap_unique_id
        CheckConstraint(
            "auth_method != 'OAUTH2' OR ldap_unique_id IS NULL",
            name="oauth2_auth_no_ldap_fields",
        ),
        # LOCAL and OAUTH2 users: must have email (only LDAP supports null email mode)
        CheckConstraint(
            "auth_method = 'LDAP' OR email IS NOT NULL",
            name="non_ldap_auth_has_email",
        ),
        # Partial unique indexes for external auth providers
        Index(
            "ix_users_oauth2_unique",
            "oauth2_client_id",
            "oauth2_user_id",
            unique=True,
            postgresql_where=text("auth_method = 'OAUTH2'"),
            sqlite_where=text("auth_method = 'OAUTH2'"),
        ),
        Index(
            "ix_users_ldap_unique_id",
            "ldap_unique_id",
            unique=True,
            postgresql_where=text("auth_method = 'LDAP' AND ldap_unique_id IS NOT NULL"),
            sqlite_where=text("auth_method = 'LDAP' AND ldap_unique_id IS NOT NULL"),
        ),
        dict(sqlite_autoincrement=True),
    )


def _is_trimmed_and_non_empty(column_name: str) -> str:
    return f"{column_name} = trim({column_name}) AND {column_name} <> ''"


class UserGroup(HasId):
    """A group of users from one identity provider: local, ldap or oauth2:{idp_name}."""

    __tablename__ = "user_groups"
    provider: Mapped[str]
    group_key: Mapped[str]
    display_name: Mapped[Optional[str]]
    __table_args__ = (
        UniqueConstraint("provider", "group_key"),
        CheckConstraint(
            "provider IN ('local', 'ldap') "
            "OR (substr(provider, 1, 7) = 'oauth2:' AND length(provider) > 7)",
            name="valid_provider",
        ),
        CheckConstraint(_is_trimmed_and_non_empty("provider"), name="trimmed_provider"),
        CheckConstraint(_is_trimmed_and_non_empty("group_key"), name="valid_group_key"),
        CheckConstraint(_is_trimmed_and_non_empty("display_name"), name="valid_display_name"),
        dict(sqlite_autoincrement=True),
    )


class UserGroupMembership(Base):
    __tablename__ = "user_group_memberships"
    user_group_id: Mapped[int] = mapped_column(
        ForeignKey("user_groups.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )


class UserGroupAttribute(Base):
    __tablename__ = "user_group_attributes"
    user_group_id: Mapped[int] = mapped_column(
        ForeignKey("user_groups.id", ondelete="CASCADE"),
        primary_key=True,
    )
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str] = mapped_column(primary_key=True)
    __table_args__ = (
        CheckConstraint(_is_trimmed_and_non_empty("key"), name="valid_key"),
        CheckConstraint(_is_trimmed_and_non_empty("value"), name="valid_value"),
    )


class UserAttribute(Base):
    __tablename__ = "user_attributes"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str] = mapped_column(primary_key=True)
    __table_args__ = (
        CheckConstraint(_is_trimmed_and_non_empty("key"), name="valid_key"),
        CheckConstraint(_is_trimmed_and_non_empty("value"), name="valid_value"),
    )


class PermissionSet(HasId):
    __tablename__ = "permission_sets"
    name: Mapped[str] = mapped_column(unique=True)
    is_built_in: Mapped[bool]
    __table_args__ = (
        CheckConstraint(_is_trimmed_and_non_empty("name"), name="valid_name"),
        CheckConstraint(
            "is_built_in = (name IN ("
            + ", ".join(f"'{name}'" for name in get_args(BuiltInPermissionSetName))
            + "))",
            name="built_in_names",
        ),
        dict(sqlite_autoincrement=True),
    )


class PermissionSetItem(Base):
    __tablename__ = "permission_set_items"
    permission_set_id: Mapped[int] = mapped_column(
        ForeignKey("permission_sets.id", ondelete="CASCADE"),
        primary_key=True,
    )
    permission: Mapped[AccessPermission] = mapped_column(String, primary_key=True)
    __table_args__ = (
        CheckConstraint(
            "permission IN ('read', 'write', 'manage_access')",
            name="valid_permission",
        ),
    )


class ResourceAttribute(HasId):
    """A key/value attribute on one resource, matched by access policy filters.

    Each resource type has its own foreign key column, so attributes are deleted with
    their resource.
    """

    __tablename__ = "resource_attributes"
    resource_type: Mapped[AccessResourceType] = mapped_column(String)
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
    )
    key: Mapped[str]
    value: Mapped[str]
    created_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    __table_args__ = (
        UniqueConstraint("project_id", "key", "value"),
        Index(
            "ix_resource_attributes_resource_type_key_value",
            "resource_type",
            "key",
            "value",
        ),
        CheckConstraint(
            f"resource_type IN ('{Project.__tablename__}')", name="valid_resource_type"
        ),
        CheckConstraint(
            f"(resource_type = '{Project.__tablename__}') = (project_id IS NOT NULL)",
            name="project_id_matches_resource_type",
        ),
        CheckConstraint(_is_trimmed_and_non_empty("key"), name="valid_key"),
        CheckConstraint(_is_trimmed_and_non_empty("value"), name="valid_value"),
        dict(sqlite_autoincrement=True),
    )


class AccessPolicy(HasId):
    """Grants a permission set on resources of one type to a subject.

    The subject is one user, group or role; none means everyone. The scope is every
    resource of the type, one resource, or the resources meeting every one of the
    policy's conditions. Policies are allow-only and additive: a user holds a permission
    on a resource when any one policy grants it.
    """

    __tablename__ = "access_policies"
    user_group_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("user_groups.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    user_role_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("user_roles.id", ondelete="CASCADE"),
        index=True,
    )
    permission_set_id: Mapped[int] = mapped_column(
        ForeignKey("permission_sets.id", ondelete="RESTRICT"),
        index=True,
    )
    resource_type: Mapped[AccessResourceType] = mapped_column(String)
    scope: Mapped[AccessPolicyScope] = mapped_column(String)
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
    )
    conditions: Mapped[list["AccessPolicyCondition"]] = relationship(
        "AccessPolicyCondition",
        back_populates="access_policy",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    __table_args__ = (
        CheckConstraint(
            "(user_group_id IS NULL OR (user_id IS NULL AND user_role_id IS NULL))"
            " AND (user_id IS NULL OR user_role_id IS NULL)",
            name="at_most_one_subject",
        ),
        CheckConstraint(
            f"resource_type IN ('{Project.__tablename__}')", name="valid_resource_type"
        ),
        CheckConstraint(
            f"resource_type = '{Project.__tablename__}' OR project_id IS NULL",
            name="project_id_matches_resource_type",
        ),
        CheckConstraint("scope IN ('all', 'resource', 'conditions')", name="valid_scope"),
        CheckConstraint(
            "(scope = 'resource') = (project_id IS NOT NULL)",
            name="resource_scope_has_resource_id",
        ),
        # Policies scoped by conditions differ only in rows of another table, so they are
        # deduplicated by the application instead.
        Index(
            "ix_access_policies_unique_grant",
            func.coalesce(text("user_group_id"), 0),
            func.coalesce(text("user_id"), 0),
            func.coalesce(text("user_role_id"), 0),
            text("permission_set_id"),
            text("resource_type"),
            func.coalesce(text("project_id"), 0),
            unique=True,
            postgresql_where=text("scope <> 'conditions'"),
            sqlite_where=text("scope <> 'conditions'"),
        ),
        dict(sqlite_autoincrement=True),
    )


class AccessPolicyCondition(HasId):
    """One condition of an access policy; a resource matches when it meets all of them.

    A fixed condition compares a resource attribute to a value. A dynamic condition
    compares it to an attribute of the requesting user or of their groups, requiring
    either a shared value (intersects) or identical value sets (equals).
    """

    __tablename__ = "access_policy_conditions"
    access_policy_id: Mapped[int] = mapped_column(
        ForeignKey("access_policies.id", ondelete="CASCADE"),
        index=True,
    )
    resource_attribute_key: Mapped[str]
    resource_attribute_value: Mapped[Optional[str]]
    subject_type: Mapped[Optional[AccessPolicySubjectType]] = mapped_column(String)
    subject_attribute_key: Mapped[Optional[str]]
    operator: Mapped[Optional[AccessPolicyOperator]] = mapped_column(String)
    access_policy: Mapped[AccessPolicy] = relationship(AccessPolicy, back_populates="conditions")
    __table_args__ = (
        CheckConstraint(
            "(resource_attribute_value IS NOT NULL"
            " AND subject_type IS NULL AND subject_attribute_key IS NULL AND operator IS NULL)"
            " OR (resource_attribute_value IS NULL"
            " AND subject_type IS NOT NULL AND subject_attribute_key IS NOT NULL"
            " AND operator IS NOT NULL)",
            name="fixed_or_dynamic_condition",
        ),
        CheckConstraint("subject_type IN ('user', 'group')", name="valid_subject_type"),
        CheckConstraint("operator IN ('equals', 'intersects')", name="valid_operator"),
        CheckConstraint(
            _is_trimmed_and_non_empty("resource_attribute_key"),
            name="valid_resource_attribute_key",
        ),
        CheckConstraint(
            _is_trimmed_and_non_empty("resource_attribute_value"),
            name="valid_resource_attribute_value",
        ),
        CheckConstraint(
            _is_trimmed_and_non_empty("subject_attribute_key"),
            name="valid_subject_attribute_key",
        ),
        Index(
            "ix_access_policy_conditions_unique_condition",
            text("access_policy_id"),
            text("resource_attribute_key"),
            func.coalesce(text("resource_attribute_value"), ""),
            func.coalesce(text("subject_type"), ""),
            func.coalesce(text("subject_attribute_key"), ""),
            func.coalesce(text("operator"), ""),
            unique=True,
        ),
        dict(sqlite_autoincrement=True),
    )


class DeploymentSecret(HasId):
    """Immutable singleton seed for deployment keys.

    Deleting this row invalidates derived keys. Never expose the seed in logs,
    API responses, or telemetry.
    """

    __tablename__ = "deployment_secret"
    seed: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)


class SystemSetting(Base):
    """Server-wide key/value settings (JSON object per key)."""

    __tablename__ = "system_settings"

    key: Mapped[SystemSettingKey] = mapped_column(primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JsonDict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp,
        server_default=func.now(),
        onupdate=func.now(),
        index=True,
    )
    updated_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class SystemState(Base):
    """Server-wide key/value state (any JSON value per key)."""

    __tablename__ = "system_state"

    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[Any] = mapped_column(JSON_, nullable=False)


class LocalUser(User):
    __mapper_args__ = {
        "polymorphic_identity": "LOCAL",
    }

    def __init__(
        self,
        *,
        email: str,
        username: str,
        password_hash: bytes,
        password_salt: bytes,
        reset_password: bool = True,
        user_role_id: Optional[int] = None,
    ) -> None:
        if not password_hash or not password_salt:
            raise ValueError("password_hash and password_salt are required for LocalUser")
        super().__init__(
            email=email.strip(),
            username=username.strip(),
            user_role_id=user_role_id,
            password_hash=password_hash,
            password_salt=password_salt,
            reset_password=reset_password,
            auth_method="LOCAL",
        )


class OAuth2User(User):
    __mapper_args__ = {
        "polymorphic_identity": "OAUTH2",
    }

    def __init__(
        self,
        *,
        email: str,
        username: str,
        oauth2_client_id: Optional[str] = None,
        oauth2_user_id: Optional[str] = None,
        user_role_id: Optional[int] = None,
    ) -> None:
        super().__init__(
            email=email.strip(),
            username=username.strip(),
            user_role_id=user_role_id,
            reset_password=False,
            auth_method="OAUTH2",
            oauth2_client_id=oauth2_client_id,
            oauth2_user_id=oauth2_user_id,
        )


class LDAPUser(User):
    """User authenticated via LDAP.

    LDAP users are identified by auth_method='LDAP'. They use the dedicated
    ldap_unique_id field (not oauth2_* fields) to store their LDAP unique
    identifier (objectGUID, entryUUID, etc.).
    """

    __mapper_args__ = {
        "polymorphic_identity": "LDAP",
    }

    def __init__(
        self,
        *,
        email: Optional[str],
        username: str,
        ldap_unique_id: Optional[str] = None,
        user_role_id: Optional[int] = None,
    ) -> None:
        """Create an LDAP user.

        Args:
            email: User's email address (can be None if LDAP directory has no email)
            username: User's display name
            ldap_unique_id: User's LDAP unique ID (objectGUID, entryUUID, etc.)
            user_role_id: Phoenix role ID (ADMIN, MEMBER, VIEWER)
        """
        super().__init__(
            email=email.strip() if email else None,
            username=username.strip(),
            user_role_id=user_role_id,
            reset_password=False,
            auth_method="LDAP",
            ldap_unique_id=ldap_unique_id,
        )


class PasswordResetToken(HasId):
    __tablename__ = "password_reset_tokens"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
    )
    user: Mapped["User"] = relationship("User", back_populates="password_reset_token")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False, index=True)
    token_hash: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    __table_args__ = (dict(sqlite_autoincrement=True),)


class OAuth2Client(HasId):
    """Registered OAuth2 client that can request authorization codes and tokens."""

    __tablename__ = "oauth2_clients"
    client_id: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    logo_uri: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    redirect_uris: Mapped[list[str]] = mapped_column(JsonList, nullable=False)
    grant_types: Mapped[list[str]] = mapped_column(JsonList, nullable=False)
    token_endpoint_auth_method: Mapped[str] = mapped_column(String, nullable=False)
    is_first_party: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    metadata_: Mapped[Optional[dict[str, Any]]] = mapped_column("metadata", JSON_, nullable=True)
    # Server-observed peer address at registration. Kept out of metadata_, which holds
    # unvalidated client-supplied fields, so no request body can forge this provenance.
    # NULL for clients that were seeded rather than dynamically registered.
    registration_client_ip: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    grants: Mapped[list["OAuth2Grant"]] = relationship(
        "OAuth2Grant", back_populates="client", cascade="all, delete-orphan"
    )
    authorization_codes: Mapped[list["OAuth2AuthorizationCode"]] = relationship(
        "OAuth2AuthorizationCode", back_populates="client", cascade="all, delete-orphan"
    )
    __table_args__ = (
        # Bounds the per-IP registration rate-limit count to one address's own recent
        # registrations instead of scanning every client registered in the window.
        Index(
            "ix_oauth2_clients_registration_client_ip",
            "registration_client_ip",
            "created_at",
        ),
        dict(sqlite_autoincrement=True),
    )


class OAuth2Grant(HasId):
    """One consented OAuth2 session between a user and a client.

    Each completed authorization creates a grant. Tokens hang off the grant; revoking the
    grant ends the session. Grants are immutable — change access by revoking and re-authorizing.
    """

    __tablename__ = "oauth2_grants"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user: Mapped["User"] = relationship("User")
    oauth2_client_id: Mapped[int] = mapped_column(
        ForeignKey("oauth2_clients.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    client: Mapped["OAuth2Client"] = relationship("OAuth2Client", back_populates="grants")
    scopes: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    audience: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    expires_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    # Deleting a grant deletes its refresh tokens, and through them their access tokens.
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken", back_populates="oauth2_grant", passive_deletes="all"
    )
    __table_args__ = (dict(sqlite_autoincrement=True),)


class OAuth2AuthorizationCode(HasId):
    """Single-use authorization code issued after consent, redeemed for tokens.

    The raw code is never stored — only its SHA-256 hash. Codes expire after a short TTL and
    are deleted in the same transaction that creates the grant before token issuance.
    """

    __tablename__ = "oauth2_authorization_codes"
    code_hash: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    user: Mapped["User"] = relationship("User")
    oauth2_client_id: Mapped[int] = mapped_column(
        ForeignKey("oauth2_clients.id", ondelete="CASCADE"),
        nullable=False,
    )
    client: Mapped["OAuth2Client"] = relationship(
        "OAuth2Client", back_populates="authorization_codes"
    )
    redirect_uri: Mapped[str] = mapped_column(String, nullable=False)
    code_challenge: Mapped[str] = mapped_column(String, nullable=False)
    code_challenge_method: Mapped[str] = mapped_column(String, nullable=False)
    scopes: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    resource: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    audience: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False, index=True)
    __table_args__ = (dict(sqlite_autoincrement=True),)


class RefreshToken(HasId):
    __tablename__ = "refresh_tokens"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False, index=True)
    oauth2_grant_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("oauth2_grants.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    oauth2_grant: Mapped[Optional["OAuth2Grant"]] = relationship(
        "OAuth2Grant", back_populates="refresh_tokens"
    )
    scopes: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    audience: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    # Set when the token is spent in a rotation. NULL means live; a timestamp means the
    # row is a tombstone, retained until expiry so that presenting the token again is
    # recognizable as a replay rather than an unknown token. A consumed row must never
    # authenticate: every read path filters on consumed_at IS NULL.
    consumed_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    token_hash: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    __table_args__ = (dict(sqlite_autoincrement=True),)


class AccessToken(HasId):
    __tablename__ = "access_tokens"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    user: Mapped["User"] = relationship("User", back_populates="access_tokens")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False, index=True)
    refresh_token_id: Mapped[int] = mapped_column(
        ForeignKey("refresh_tokens.id", ondelete="CASCADE"),
        index=True,
        unique=True,
    )
    scopes: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    audience: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    token_hash: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    __table_args__ = (dict(sqlite_autoincrement=True),)


class ApiKey(HasId):
    __tablename__ = "api_keys"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    user: Mapped["User"] = relationship("User", back_populates="api_keys")
    name: Mapped[str]
    description: Mapped[Optional[str]]
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    expires_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True, index=True)
    scopes: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    audience: Mapped[Optional[list[str]]] = mapped_column(JSON_, nullable=True)
    token_hash: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    __table_args__ = (dict(sqlite_autoincrement=True),)


CostType: TypeAlias = Literal["DEFAULT", "OVERRIDE"]


class GenerativeModel(HasId):
    __tablename__ = "generative_models"
    name: Mapped[str] = mapped_column(String, nullable=False)
    provider: Mapped[str]
    start_time: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)
    name_pattern: Mapped[re.Pattern[str]] = mapped_column(_RegexStr, nullable=False)
    is_built_in: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )
    type: Mapped[GenerativeModelType] = mapped_column(
        CheckConstraint(f"type IN ({_GENERATIVE_MODEL_TYPES_SQL})", name="valid_type"),
        default="LLM",
        server_default="LLM",
    )
    created_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp,
        server_default=func.now(),
        onupdate=func.now(),
        index=True,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)

    token_prices: Mapped[list["TokenPrice"]] = relationship(
        "TokenPrice",
        back_populates="model",
        cascade="all, delete-orphan",
        uselist=True,
    )

    __table_args__ = (
        Index(
            "ix_generative_models_match_criteria",
            "type",
            "name_pattern",
            "provider",
            "is_built_in",
            postgresql_where=sa.text("deleted_at IS NULL"),
            sqlite_where=sa.text("deleted_at IS NULL"),
            unique=True,
        ),
        Index(
            "ix_generative_models_name_is_built_in",
            "name",
            "is_built_in",
            "type",
            postgresql_where=sa.text("deleted_at IS NULL"),
            sqlite_where=sa.text("deleted_at IS NULL"),
            unique=True,
        ),
    )


@event.listens_for(GenerativeModel, "init")
def _default_generative_model_type(_: Any, __: Any, kwargs: dict[str, Any]) -> None:
    """Column defaults apply only on insert; unsaved models (e.g. in a `CostModelLookup`)
    need a type too."""
    kwargs.setdefault("type", "LLM")


class TokenPrice(HasId):
    __tablename__ = "token_prices"
    model_id: Mapped[int] = mapped_column(
        ForeignKey("generative_models.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_type: Mapped[str]
    is_prompt: Mapped[bool]
    base_rate: Mapped[float]
    customization: Mapped[Optional[TokenPriceCustomization]] = mapped_column(_TokenCustomization)

    model: Mapped["GenerativeModel"] = relationship(
        "GenerativeModel",
        back_populates="token_prices",
    )

    __table_args__ = (
        UniqueConstraint(
            "model_id",
            "token_type",
            "is_prompt",
        ),
    )


class PromptLabel(HasId):
    __tablename__ = "prompt_labels"
    name: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    description: Mapped[Optional[str]]
    color: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    prompts_prompt_labels: Mapped[list["PromptPromptLabel"]] = relationship(
        "PromptPromptLabel",
        back_populates="prompt_label",
        cascade="all, delete-orphan",
        uselist=True,
    )


class Prompt(HasId):
    __tablename__ = "prompts"
    source_prompt_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("prompts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    name: Mapped[Identifier] = mapped_column(_Identifier, unique=True, index=True, nullable=False)
    description: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    prompts_prompt_labels: Mapped[list["PromptPromptLabel"]] = relationship(
        "PromptPromptLabel",
        back_populates="prompt",
        cascade="all, delete-orphan",
        uselist=True,
    )

    prompt_versions: Mapped[list["PromptVersion"]] = relationship(
        "PromptVersion",
        back_populates="prompt",
        cascade="all, delete-orphan",
        uselist=True,
    )

    prompt_version_tags: Mapped[list["PromptVersionTag"]] = relationship(
        "PromptVersionTag",
        back_populates="prompt",
        cascade="all, delete-orphan",
        uselist=True,
    )

    # Deleting a prompt an evaluator runs is refused by the database, not nulled by the ORM.
    llm_evaluators: Mapped[list["LLMEvaluator"]] = relationship(
        "LLMEvaluator",
        back_populates="prompt",
        uselist=True,
        passive_deletes="all",
    )


class PromptPromptLabel(HasId):
    __tablename__ = "prompts_prompt_labels"
    prompt_label_id: Mapped[int] = mapped_column(
        ForeignKey("prompt_labels.id", ondelete="CASCADE"),
        nullable=False,
    )
    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    prompt_label: Mapped["PromptLabel"] = relationship(
        "PromptLabel", back_populates="prompts_prompt_labels"
    )
    prompt: Mapped["Prompt"] = relationship("Prompt", back_populates="prompts_prompt_labels")

    __table_args__ = (UniqueConstraint("prompt_label_id", "prompt_id"),)


class PromptVersion(HasId):
    __tablename__ = "prompt_versions"

    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    # NULL = use built-in provider (secrets/env vars)
    # SET = use custom provider config for evaluator execution
    custom_provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("generative_model_custom_providers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    template_type: Mapped[PromptTemplateType] = mapped_column(
        _PromptTemplateType,
        CheckConstraint("template_type IN ('CHAT', 'STR')", name="template_type"),
        nullable=False,
    )
    template_format: Mapped[PromptTemplateFormat] = mapped_column(
        _TemplateFormat,
        CheckConstraint(
            "template_format IN ('F_STRING', 'MUSTACHE', 'NONE')", name="template_format"
        ),
        nullable=False,
    )
    template: Mapped[PromptTemplate] = mapped_column(_PromptTemplate, nullable=False)
    invocation_parameters: Mapped[PromptInvocationParameters] = mapped_column(
        _InvocationParameters, nullable=False
    )
    tools: Mapped[Optional[PromptTools]] = mapped_column(_Tools, default=Null(), nullable=True)
    response_format: Mapped[Optional[PromptResponseFormat]] = mapped_column(
        _PromptResponseFormat, default=Null(), nullable=True
    )
    model_provider: Mapped[ModelProvider] = mapped_column(_ModelProvider)
    model_name: Mapped[str]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())

    prompt: Mapped["Prompt"] = relationship("Prompt", back_populates="prompt_versions")

    prompt_version_tags: Mapped[list["PromptVersionTag"]] = relationship(
        "PromptVersionTag",
        back_populates="prompt_version",
        cascade="all, delete-orphan",
        uselist=True,
    )

    custom_provider: Mapped[Optional["GenerativeModelCustomProvider"]] = relationship(
        "GenerativeModelCustomProvider"
    )

    def has_identical_content(self, other: Self) -> bool:
        """
        Checks if the content of this prompt version is identical to the content of another prompt
        version, excluding fields such as id, created_at, and user_id that do not include the actual
        content of the prompt version.
        """
        return (
            self.description == other.description
            and self.template_type == other.template_type
            and self.template_format == other.template_format
            and self.template == other.template
            and self.invocation_parameters == other.invocation_parameters
            and self.tools == other.tools
            and self.response_format == other.response_format
            and self.model_provider == other.model_provider
            and self.custom_provider_id == other.custom_provider_id
            and self.model_name == other.model_name
            and self.metadata_ == other.metadata_
        )


class PromptVersionTag(HasId):
    __tablename__ = "prompt_version_tags"

    name: Mapped[Identifier] = mapped_column(_Identifier, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    prompt_version_id: Mapped[int] = mapped_column(
        ForeignKey("prompt_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    prompt: Mapped["Prompt"] = relationship("Prompt", back_populates="prompt_version_tags")
    prompt_version: Mapped["PromptVersion"] = relationship(
        "PromptVersion", back_populates="prompt_version_tags"
    )

    llm_evaluators: Mapped[list["LLMEvaluator"]] = relationship(
        "LLMEvaluator",
        back_populates="prompt_version_tag",
        uselist=True,
    )

    __table_args__ = (UniqueConstraint("name", "prompt_id"),)


class DecisionLabel(HasId):
    __tablename__ = "decision_labels"
    name: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    description: Mapped[Optional[str]]
    color: Mapped[Optional[str]] = mapped_column(_HexColor, nullable=True)
    __table_args__ = (dict(sqlite_autoincrement=True),)


class DecisionDecisionLabel(Base):
    __tablename__ = "decisions_decision_labels"
    decision_label_id: Mapped[int] = mapped_column(
        ForeignKey("decision_labels.id", ondelete="CASCADE"), nullable=False
    )
    decision_id: Mapped[int] = mapped_column(
        ForeignKey("decisions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    __table_args__ = (PrimaryKeyConstraint("decision_label_id", "decision_id"),)


class Decision(HasId):
    """A saved decision: a named, versioned typed function apps fetch by tag."""

    __tablename__ = "decisions"
    source_decision_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("decisions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    name: Mapped[Identifier] = mapped_column(_Identifier, unique=True, index=True, nullable=False)
    description: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    decision_versions: Mapped[list["DecisionVersion"]] = relationship(
        "DecisionVersion",
        back_populates="decision",
        cascade="all, delete-orphan",
        uselist=True,
    )
    decision_version_tags: Mapped[list["DecisionVersionTag"]] = relationship(
        "DecisionVersionTag",
        back_populates="decision",
        cascade="all, delete-orphan",
        uselist=True,
        overlaps="decision_version_tags",
    )

    __table_args__ = (dict(sqlite_autoincrement=True),)


class DecisionVersion(HasId):
    """An immutable version of a decision: its templates, questions, and model."""

    __tablename__ = "decision_versions"
    decision_id: Mapped[int] = mapped_column(
        ForeignKey("decisions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    template_format: Mapped[PromptTemplateFormat] = mapped_column(
        _TemplateFormat,
        CheckConstraint(
            "template_format IN ('F_STRING', 'MUSTACHE', 'NONE')", name="template_format"
        ),
        nullable=False,
    )
    state: Mapped[DecisionState] = mapped_column(_DecisionState, nullable=False)
    questions: Mapped[list[DecisionQuestion]] = mapped_column(_DecisionQuestions, nullable=False)
    model_provider: Mapped[ModelProvider] = mapped_column(_ModelProvider)
    model_name: Mapped[str]
    custom_provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("generative_model_custom_providers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())

    decision: Mapped["Decision"] = relationship("Decision", back_populates="decision_versions")
    decision_version_tags: Mapped[list["DecisionVersionTag"]] = relationship(
        "DecisionVersionTag",
        back_populates="decision_version",
        cascade="all, delete-orphan",
        uselist=True,
        overlaps="decision_version_tags",
    )

    # The target of the tags' composite foreign key, so a tag can never point at another
    # decision's version.
    __table_args__ = (UniqueConstraint("decision_id", "id"), dict(sqlite_autoincrement=True))


class DecisionVersionTag(HasId):
    """A movable name for one of a decision's versions, such as ``production``."""

    __tablename__ = "decision_version_tags"
    name: Mapped[Identifier] = mapped_column(_Identifier, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    decision_id: Mapped[int] = mapped_column(
        ForeignKey("decisions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    decision_version_id: Mapped[int] = mapped_column(index=True, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    decision: Mapped["Decision"] = relationship(
        "Decision", back_populates="decision_version_tags", overlaps="decision_version_tags"
    )
    decision_version: Mapped["DecisionVersion"] = relationship(
        "DecisionVersion",
        back_populates="decision_version_tags",
        overlaps="decision,decision_version_tags",
    )
    decision_evaluators: Mapped[list["DecisionEvaluator"]] = relationship(
        "DecisionEvaluator",
        back_populates="decision_version_tag",
        uselist=True,
    )

    __table_args__ = (
        UniqueConstraint("name", "decision_id"),
        ForeignKeyConstraint(
            ["decision_id", "decision_version_id"],
            ["decision_versions.decision_id", "decision_versions.id"],
            ondelete="CASCADE",
        ),
        dict(sqlite_autoincrement=True),
    )


class AnnotationConfig(HasId):
    __tablename__ = "annotation_configs"
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    config: Mapped[AnnotationConfigType] = mapped_column(_AnnotationConfig, nullable=False)


class ProjectAnnotationConfig(HasId):
    __tablename__ = "project_annotation_configs"
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    annotation_config_id: Mapped[int] = mapped_column(
        ForeignKey("annotation_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )

    __table_args__ = (UniqueConstraint("project_id", "annotation_config_id"),)


class SpanCost(HasId):
    __tablename__ = "span_costs"

    span_rowid: Mapped[int] = mapped_column(
        ForeignKey("spans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    trace_rowid: Mapped[int] = mapped_column(
        ForeignKey("traces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    span_start_time: Mapped[datetime] = mapped_column(
        UtcTimeStamp,
        nullable=False,
        index=True,
    )
    model_id: Mapped[Optional[int]] = mapped_column(
        sa.Integer,
        ForeignKey(
            "generative_models.id",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    total_cost: Mapped[Optional[float]]
    total_tokens: Mapped[Optional[float]]

    @hybrid_property
    def total_cost_per_token(self) -> Optional[float]:
        if self.total_cost is None or not self.total_tokens:
            return None
        return self.total_cost / self.total_tokens

    @total_cost_per_token.inplace.expression
    @classmethod
    def _total_cost_per_token_expression(cls) -> ColumnElement[Optional[float]]:
        return sql.case(
            (
                sa.and_(cls.total_tokens.isnot(None), cls.total_tokens != 0),
                cls.total_cost / cls.total_tokens,
            )
        )

    prompt_cost: Mapped[Optional[float]]
    prompt_tokens: Mapped[Optional[float]]

    @hybrid_property
    def prompt_cost_per_token(self) -> Optional[float]:
        if self.prompt_cost is None or not self.prompt_tokens:
            return None
        return self.prompt_cost / self.prompt_tokens

    @prompt_cost_per_token.inplace.expression
    @classmethod
    def _prompt_cost_per_token_expression(cls) -> ColumnElement[Optional[float]]:
        return sql.case(
            (
                sa.and_(cls.prompt_tokens.isnot(None), cls.prompt_tokens != 0),
                cls.prompt_cost / cls.prompt_tokens,
            )
        )

    completion_cost: Mapped[Optional[float]]
    completion_tokens: Mapped[Optional[float]]

    @hybrid_property
    def completion_cost_per_token(self) -> Optional[float]:
        if self.completion_cost is None or not self.completion_tokens:
            return None
        return self.completion_cost / self.completion_tokens

    @completion_cost_per_token.inplace.expression
    @classmethod
    def _completion_cost_per_token_expression(cls) -> ColumnElement[Optional[float]]:
        return sql.case(
            (
                sa.and_(cls.completion_tokens.isnot(None), cls.completion_tokens != 0),
                cls.completion_cost / cls.completion_tokens,
            )
        )

    span: Mapped["Span"] = relationship("Span", back_populates="span_cost")
    trace: Mapped["Trace"] = relationship("Trace", back_populates="span_costs")
    span_cost_details: Mapped[list["SpanCostDetail"]] = relationship(
        "SpanCostDetail",
        back_populates="span_cost",
        cascade="all, delete-orphan",
        uselist=True,
    )

    __table_args__ = (
        Index(
            "ix_span_costs_model_id_span_start_time",
            "model_id",
            "span_start_time",
        ),
    )

    def append_detail(self, detail: "SpanCostDetail") -> None:
        self.span_cost_details.append(detail)
        if (cost := detail.cost) is not None:
            if detail.is_prompt:
                self.prompt_cost = (self.prompt_cost or 0) + cost
            else:
                self.completion_cost = (self.completion_cost or 0) + cost
            self.total_cost = (self.total_cost or 0) + cost
        if tokens := detail.tokens:
            if detail.is_prompt:
                self.prompt_tokens = (self.prompt_tokens or 0) + tokens
            else:
                self.completion_tokens = (self.completion_tokens or 0) + tokens
            self.total_tokens = (self.total_tokens or 0) + tokens


class SpanCostDetail(HasId):
    __tablename__ = "span_cost_details"
    span_cost_id: Mapped[int] = mapped_column(
        ForeignKey("span_costs.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_type: Mapped[str] = mapped_column(index=True)
    is_prompt: Mapped[bool]

    cost: Mapped[Optional[float]]
    tokens: Mapped[Optional[float]]
    cost_per_token: Mapped[Optional[float]]

    span_cost: Mapped["SpanCost"] = relationship("SpanCost", back_populates="span_cost_details")

    __table_args__ = (
        UniqueConstraint(
            "span_cost_id",
            "token_type",
            "is_prompt",
        ),
    )


class Evaluator(HasId):
    __tablename__ = "evaluators"
    kind: Mapped[EvaluatorKind] = mapped_column(
        CheckConstraint(
            "kind IN ('LLM', 'CODE', 'BUILTIN', 'DECISION')", name="valid_evaluator_kind"
        ),
        nullable=False,
    )
    name: Mapped[Identifier] = mapped_column(_Identifier, nullable=False, unique=True)
    description: Mapped[Optional[str]]
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata")
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())

    user: Mapped[Optional["User"]] = relationship("User")
    dataset_evaluators: Mapped[list["DatasetEvaluators"]] = relationship(
        "DatasetEvaluators",
        back_populates="evaluator",
        passive_deletes="all",
        uselist=True,
    )

    __mapper_args__ = {
        "polymorphic_on": "kind",
        "polymorphic_identity": None,  # Base class is abstract
    }

    __table_args__ = (UniqueConstraint("kind", "id"),)


class DecisionEvaluator(Evaluator):
    __tablename__ = "decision_evaluators"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[Literal["DECISION"]] = mapped_column(
        CheckConstraint("kind = 'DECISION'", name="valid_evaluator_kind"),
        server_default="DECISION",
        nullable=False,
    )
    decision_id: Mapped[int] = mapped_column(
        ForeignKey("decisions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    decision_version_tag_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("decision_version_tags.id", ondelete="SET NULL"),
        index=True,
    )
    scoring_config: Mapped[DecisionScoringConfig] = mapped_column(
        _DecisionScoringConfig, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    decision_version_tag: Mapped[Optional["DecisionVersionTag"]] = relationship(
        "DecisionVersionTag", back_populates="decision_evaluators"
    )
    selected_version: Mapped["DecisionVersion"] = relationship(
        "DecisionVersion",
        secondary=lambda: _DECISION_EVALUATOR_SELECTED_VERSIONS,
        primaryjoin=lambda: (
            DecisionEvaluator.id
            == foreign(_DECISION_EVALUATOR_SELECTED_VERSIONS.c.decision_evaluator_id)
        ),
        secondaryjoin=lambda: (
            DecisionVersion.id
            == foreign(_DECISION_EVALUATOR_SELECTED_VERSIONS.c.decision_version_id)
        ),
        viewonly=True,
        uselist=False,
        innerjoin=True,
        lazy="joined",
    )

    @property
    def output_configs(self) -> list[OutputConfigType]:
        from phoenix.db.types.decision_evaluators import (
            adapt_scoring_config,
            derive_decision_output_configs,
        )

        questions = self.selected_version.questions
        return derive_decision_output_configs(
            questions, adapt_scoring_config(questions, self.scoring_config)
        )

    __mapper_args__ = {"polymorphic_identity": "DECISION"}
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["kind", "id"], ["evaluators.kind", "evaluators.id"], ondelete="CASCADE"
        ),
    )


def _decision_evaluator_selected_versions() -> sa.Subquery:
    """The version each decision evaluator runs: its tag's, or its decision's newest."""
    evaluators = DecisionEvaluator.__table__
    tags = DecisionVersionTag.__table__
    versions = DecisionVersion.__table__
    tagged = (
        select(tags.c.decision_version_id)
        .where(tags.c.id == evaluators.c.decision_version_tag_id)
        .scalar_subquery()
    )
    newest = (
        select(func.max(versions.c.id))
        .where(versions.c.decision_id == evaluators.c.decision_id)
        .scalar_subquery()
    )
    return select(
        evaluators.c.id.label("decision_evaluator_id"),
        func.coalesce(tagged, newest).label("decision_version_id"),
    ).subquery("decision_evaluator_selected_versions")


_DECISION_EVALUATOR_SELECTED_VERSIONS: sa.Subquery = _decision_evaluator_selected_versions()


class LLMEvaluator(Evaluator):
    __tablename__ = "llm_evaluators"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[Literal["LLM"]] = mapped_column(
        CheckConstraint("kind = 'LLM'", name="valid_evaluator_kind"),
        server_default="LLM",
        nullable=False,
    )
    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    prompt_version_tag_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("prompt_version_tags.id", ondelete="SET NULL"),
        index=True,
    )
    output_configs: Mapped[list[CategoricalOutputConfig]] = mapped_column(
        _CategoricalOutputConfigList, nullable=False
    )
    input_schema: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON_, nullable=True)
    """The prompt's variables with a description on each the author described. NULL means
    none were, and the schema is inferred from the prompt alone."""
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    prompt: Mapped["Prompt"] = relationship("Prompt", back_populates="llm_evaluators")
    prompt_version_tag: Mapped[Optional["PromptVersionTag"]] = relationship(
        "PromptVersionTag", back_populates="llm_evaluators"
    )
    selected_prompt_version: Mapped["PromptVersion"] = relationship(
        "PromptVersion",
        secondary=lambda: _LLM_EVALUATOR_SELECTED_PROMPT_VERSIONS,
        primaryjoin=lambda: (
            LLMEvaluator.id == foreign(_LLM_EVALUATOR_SELECTED_PROMPT_VERSIONS.c.llm_evaluator_id)
        ),
        secondaryjoin=lambda: (
            PromptVersion.id == foreign(_LLM_EVALUATOR_SELECTED_PROMPT_VERSIONS.c.prompt_version_id)
        ),
        viewonly=True,
        uselist=False,
        innerjoin=True,
        lazy="joined",
    )
    __mapper_args__ = {
        "polymorphic_identity": "LLM",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["kind", "id"],
            ["evaluators.kind", "evaluators.id"],
            ondelete="CASCADE",
        ),
    )


def _llm_evaluator_selected_prompt_versions() -> sa.Subquery:
    """The prompt version each LLM evaluator runs: its tag's, or its prompt's newest."""
    evaluators = LLMEvaluator.__table__
    tags = PromptVersionTag.__table__
    versions = PromptVersion.__table__
    tagged = (
        select(tags.c.prompt_version_id)
        .where(tags.c.id == evaluators.c.prompt_version_tag_id)
        .scalar_subquery()
    )
    newest = (
        select(func.max(versions.c.id))
        .where(versions.c.prompt_id == evaluators.c.prompt_id)
        .scalar_subquery()
    )
    return select(
        evaluators.c.id.label("llm_evaluator_id"),
        func.coalesce(tagged, newest).label("prompt_version_id"),
    ).subquery("llm_evaluator_selected_prompt_versions")


_LLM_EVALUATOR_SELECTED_PROMPT_VERSIONS: sa.Subquery = _llm_evaluator_selected_prompt_versions()


class Language(Base):
    __tablename__ = "languages"
    name: Mapped[LanguageName] = mapped_column(String, primary_key=True)


class SandboxProvider(Base):
    """Admin-scoped provider config; user-level config lives on SandboxConfig."""

    __tablename__ = "sandbox_providers"

    backend_type: Mapped[SandboxBackendType] = mapped_column(String, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSON_, nullable=False, server_default="{}")
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    user: Mapped[Optional["User"]] = relationship("User")


class SandboxConfig(HasId):
    __tablename__ = "sandbox_configs"
    backend_type: Mapped[SandboxBackendType] = mapped_column(
        ForeignKey("sandbox_providers.backend_type", ondelete="RESTRICT"), nullable=False
    )
    language: Mapped[LanguageName] = mapped_column(
        ForeignKey("languages.name", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[Identifier] = mapped_column(_Identifier, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(nullable=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSON_, nullable=False, server_default="{}")
    timeout: Mapped[int] = mapped_column(Integer, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user: Mapped[Optional["User"]] = relationship("User")
    __table_args__ = (
        UniqueConstraint("backend_type", "name"),
        UniqueConstraint("language", "id"),
    )


class CodeEvaluator(Evaluator):
    __tablename__ = "code_evaluators"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[Literal["CODE"]] = mapped_column(
        CheckConstraint("kind = 'CODE'", name="valid_evaluator_kind"),
        server_default="CODE",
        nullable=False,
    )
    language: Mapped[LanguageName] = mapped_column(
        ForeignKey("languages.name", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sandbox_config_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sandbox_configs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    input_mapping: Mapped[InputMapping] = mapped_column(
        _InputMapping, nullable=False, server_default='{"literal_mapping": {}, "path_mapping": {}}'
    )
    output_configs: Mapped[list[AnnotationConfigType]] = mapped_column(
        _AnnotationConfigList, nullable=False, server_default="[]"
    )
    input_schema: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON_, nullable=True)
    """The `evaluate` parameters with a description on each the author described. NULL
    means none were, and the schema is inferred from the current version's source alone."""
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    sandbox_config: Mapped[Optional["SandboxConfig"]] = relationship(
        "SandboxConfig", foreign_keys="[CodeEvaluator.sandbox_config_id]"
    )
    versions: Mapped[list["CodeEvaluatorVersion"]] = relationship(
        "CodeEvaluatorVersion",
        back_populates="code_evaluator",
        cascade="all, delete-orphan",
        foreign_keys="CodeEvaluatorVersion.code_evaluator_id",
        uselist=True,
    )

    __mapper_args__ = {
        "polymorphic_identity": "CODE",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["kind", "id"],
            ["evaluators.kind", "evaluators.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["sandbox_config_id", "language"],
            ["sandbox_configs.id", "sandbox_configs.language"],
            name="fk_code_evaluators_sandbox_config_language",
        ),
    )


class CodeEvaluatorVersion(HasId):
    __tablename__ = "code_evaluator_code_versions"

    code_evaluator_id: Mapped[int] = mapped_column(
        ForeignKey("code_evaluators.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    source_code: Mapped[str] = mapped_column(nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())

    code_evaluator: Mapped["CodeEvaluator"] = relationship(
        "CodeEvaluator",
        back_populates="versions",
        foreign_keys=[code_evaluator_id],
    )
    user: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (
        Index("ix_code_evaluator_code_versions_code_evaluator_id_id", "code_evaluator_id", "id"),
        {"sqlite_autoincrement": True},
    )

    def has_identical_content(self, other: Self) -> bool:
        return self.source_code == other.source_code


class BuiltinEvaluator(Evaluator):
    """
    Database reflection of the in-memory builtin evaluator registry.

    This table is synchronized on application startup to stay in sync
    with the Python code definitions. IDs are auto-generated positive
    integers by the database.

    Builtin evaluators are part of the polymorphic evaluator hierarchy,
    allowing unified queries and FK references from dataset_evaluators.
    """

    __tablename__ = "builtin_evaluators"

    id: Mapped[int] = mapped_column(_Integer, primary_key=True)
    kind: Mapped[Literal["BUILTIN"]] = mapped_column(
        CheckConstraint("kind = 'BUILTIN'", name="valid_evaluator_kind"),
        server_default="BUILTIN",
        nullable=False,
    )

    key: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    input_schema: Mapped[dict[str, Any]] = mapped_column(JSON_, nullable=False)
    output_configs: Mapped[list[OutputConfigType]] = mapped_column(
        _OutputConfigList, nullable=False
    )

    # Track when this was last synced from the registry
    synced_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __mapper_args__ = {
        "polymorphic_identity": "BUILTIN",
    }
    __table_args__ = (  # type: ignore[assignment]
        ForeignKeyConstraint(
            ["kind", "id"],
            ["evaluators.kind", "evaluators.id"],
            ondelete="CASCADE",
        ),
    )


class DatasetEvaluators(HasId):
    __tablename__ = "dataset_evaluators"
    dataset_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("datasets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # Unified evaluator_id FK - works for all evaluator types (LLM, CODE, BUILTIN, DECISION)
    evaluator_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("evaluators.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    name: Mapped[Identifier] = mapped_column(_Identifier, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    output_configs: Mapped[Optional[list[OutputConfigType]]] = mapped_column(
        _OutputConfigOverrideList, nullable=True
    )
    input_mapping: Mapped[InputMapping] = mapped_column(_InputMapping, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    cleanup_retry_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    dataset: Mapped[Optional["Dataset"]] = relationship(
        "Dataset", back_populates="dataset_evaluators"
    )
    evaluator: Mapped[Optional["Evaluator"]] = relationship(
        "Evaluator", back_populates="dataset_evaluators"
    )
    user: Mapped[Optional["User"]] = relationship("User")
    project: Mapped["Project"] = relationship("Project")

    __table_args__ = (
        CheckConstraint(
            "(deleted_at IS NULL AND dataset_id IS NOT NULL AND evaluator_id IS NOT NULL) "
            "OR (deleted_at IS NOT NULL AND evaluator_id IS NULL)",
            name="valid_lifecycle",
        ),
        Index(
            "ix_dataset_evaluators_live_name",
            "dataset_id",
            "name",
            unique=True,
            postgresql_where=text(live_row_predicate()),
            sqlite_where=text(live_row_predicate()),
        ),
        Index(
            "ix_dataset_evaluators_tombstoned",
            "deleted_at",
            "id",
            postgresql_where=text(tombstoned_row_predicate()),
            sqlite_where=text(tombstoned_row_predicate()),
        ),
        dict(sqlite_autoincrement=True),
    )


class Secret(Base):
    __tablename__ = "secrets"
    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )


@event.listens_for(Secret, "before_insert")
@event.listens_for(Secret, "before_update")
def validate_secret_config(_: Any, __: Any, target: "Secret") -> None:
    """Validate that secret value is encrypted before database write.

    Note: This uses a heuristic check (is_encrypted), not cryptographic verification.
    The check validates structural properties of Fernet tokens (base64 encoding,
    version byte, minimum length) to catch accidental storage of plaintext data.

    This is a defense-in-depth measure - the application layer should ensure
    encryption happens correctly, and this check catches programming errors.
    """
    if not is_encrypted(target.value):
        raise ValueError("Value is not encrypted")


class GenerativeModelCustomProvider(HasId):
    __tablename__ = "generative_model_custom_providers"
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    description: Mapped[Optional[str]]
    provider: Mapped[str] = mapped_column(String, nullable=False)
    sdk: Mapped[GenerativeModelSDK] = mapped_column(String, nullable=False)
    config: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    model_types: Mapped[list["CustomProviderModelType"]] = relationship(
        "CustomProviderModelType",
        back_populates="provider",
        lazy="selectin",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def models(self) -> ProviderModels:
        return provider_models_from_rows(self.model_types)


class CustomProviderModelType(Base):
    __tablename__ = "custom_provider_model_types"
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("generative_model_custom_providers.id", ondelete="CASCADE"),
        nullable=False,
    )
    model_type: Mapped[ModelTypeKey] = mapped_column(String, nullable=False)

    provider: Mapped["GenerativeModelCustomProvider"] = relationship(
        "GenerativeModelCustomProvider",
        back_populates="model_types",
    )
    profile_links: Mapped[list["CustomProviderModelProfile"]] = relationship(
        "CustomProviderModelProfile",
        back_populates="provider_model_type",
        order_by="CustomProviderModelProfile.position",
        lazy="selectin",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        PrimaryKeyConstraint("provider_id", "model_type"),
        CheckConstraint("model_type IN ('CHAT', 'DECISION')", name="valid_model_type"),
    )


class ModelProfile(HasId):
    __tablename__ = "model_profiles"
    model_type: Mapped[ModelTypeKey] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        UniqueConstraint("id", "model_type"),
        CheckConstraint("model_type IN ('CHAT', 'DECISION')", name="valid_model_type"),
        CheckConstraint("name <> '' AND name = trim(name)", name="valid_name"),
        dict(sqlite_autoincrement=True),
    )


class CustomProviderModelProfile(Base):
    __tablename__ = "custom_provider_model_profiles"
    provider_id: Mapped[int] = mapped_column(nullable=False)
    model_type: Mapped[ModelTypeKey] = mapped_column(String, nullable=False)
    model_profile_id: Mapped[int] = mapped_column(nullable=False, unique=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    provider_model_type: Mapped["CustomProviderModelType"] = relationship(
        "CustomProviderModelType",
        back_populates="profile_links",
        overlaps="profile",
    )
    profile: Mapped["ModelProfile"] = relationship(
        "ModelProfile",
        lazy="selectin",
        overlaps="profile_links,provider_model_type",
    )

    __table_args__ = (
        PrimaryKeyConstraint("provider_id", "model_type", "position"),
        ForeignKeyConstraint(
            ["provider_id", "model_type"],
            [
                "custom_provider_model_types.provider_id",
                "custom_provider_model_types.model_type",
            ],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["model_profile_id", "model_type"],
            ["model_profiles.id", "model_profiles.model_type"],
            ondelete="CASCADE",
        ),
    )


def provider_models_from_rows(
    rows: Sequence[CustomProviderModelType],
) -> ProviderModels:
    by_type: dict[ModelTypeKey, ModelsOfType] = {}
    for row in rows:
        links = sorted(row.profile_links, key=lambda link: link.position)
        by_type[row.model_type] = ModelsOfType(names=tuple(link.profile.name for link in links))
    return ProviderModels(
        chat=by_type.get("CHAT"),
        decision=by_type.get("DECISION"),
    )


def build_model_type_row(
    model_type: ModelTypeKey, models_of_type: ModelsOfType
) -> CustomProviderModelType:
    return CustomProviderModelType(
        model_type=model_type,
        profile_links=[
            CustomProviderModelProfile(
                position=position,
                profile=ModelProfile(model_type=model_type, name=name),
            )
            for position, name in enumerate(models_of_type.names)
        ],
    )


def provider_models_to_rows(served: ProviderModels) -> list[CustomProviderModelType]:
    return [
        build_model_type_row(model_type, models_of_type)
        for model_type in MODEL_TYPES
        if (models_of_type := served.get_models_of_type(model_type)) is not None
    ]


@event.listens_for(GenerativeModelCustomProvider, "init")
def _init_provider_model_types(
    _: GenerativeModelCustomProvider, __: Any, kwargs: dict[str, Any]
) -> None:
    if "model_types" not in kwargs and "sdk" in kwargs:
        kwargs["model_types"] = provider_models_to_rows(default_provider_models(kwargs["sdk"]))


@event.listens_for(GenerativeModelCustomProvider, "before_insert")
@event.listens_for(GenerativeModelCustomProvider, "before_update")
def validate_provider_config(_: Any, __: Any, target: "GenerativeModelCustomProvider") -> None:
    """Validate that provider config is encrypted before database write.

    Note: This uses a heuristic check (is_encrypted), not cryptographic verification.
    The check validates structural properties of Fernet tokens (base64 encoding,
    version byte, minimum length) to catch accidental storage of plaintext data.

    This is a defense-in-depth measure - the application layer should ensure
    encryption happens correctly, and this check catches programming errors.
    """
    if not is_encrypted(target.config):
        raise ValueError("Config is not encrypted")


_UUID_GLOB = "-".join("[0-9a-fA-F]" * length for length in (8, 4, 4, 4, 12))  # SQLite GLOB pattern
_UUID_REGEX = "^{}$".format(
    "-".join(f"[0-9a-fA-F]{{{length}}}" for length in (8, 4, 4, 4, 12))
)  # PostgreSQL POSIX pattern


class matches_uuid_format(ColumnElement[bool]):  # noqa: N801  -- a SQL construct
    """A ``CHECK``-able predicate: does a column hold a UUID in 8-4-4-4-12 hex form?

    SQLite has ``GLOB`` but no regex operator; PostgreSQL has ``~`` but no
    ``GLOB``. Neither spelling is portable, so the predicate renders per
    dialect and callers get one expression that works on both.
    """

    inherit_cache = True
    type = Boolean()

    def __init__(self, column_name: str) -> None:
        self.column_name = column_name


@compiles(matches_uuid_format, "sqlite")
def _compile_matches_uuid_format_sqlite(
    element: matches_uuid_format,
    compiler: SQLCompiler,
    **kw: Any,
) -> str:
    return f"{compiler.preparer.quote(element.column_name)} GLOB '{_UUID_GLOB}'"


@compiles(matches_uuid_format, "postgresql")
def _compile_matches_uuid_format_postgresql(
    element: matches_uuid_format,
    compiler: SQLCompiler,
    **kw: Any,
) -> str:
    return f"{compiler.preparer.quote(element.column_name)} ~ '{_UUID_REGEX}'"


class AgentSession(HasId):
    __tablename__ = "agent_sessions"
    project_name: Mapped[str] = mapped_column(String, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,  # sessions may be created while auth is disabled
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    model_provider: Mapped[ModelProvider] = mapped_column(_ModelProvider, nullable=False)
    model_name: Mapped[str] = mapped_column(String, nullable=False)
    custom_provider_id: Mapped[Optional[int]] = mapped_column(
        # SET NULL turns a deleted custom provider's sessions into builtin
        # selections of the model_provider and model_name columns.
        ForeignKey("generative_model_custom_providers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    is_ephemeral: Mapped[bool] = mapped_column(default=False)
    heartbeat_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    user: Mapped[Optional["User"]] = relationship("User")
    custom_provider: Mapped[Optional["GenerativeModelCustomProvider"]] = relationship(
        "GenerativeModelCustomProvider"
    )
    snapshot: Mapped[Optional["AgentSessionSnapshot"]] = relationship(
        "AgentSessionSnapshot",
        back_populates="agent_session",
        uselist=False,
        passive_deletes="all",
    )
    messages: Mapped[list["AgentSessionMessage"]] = relationship(
        "AgentSessionMessage",
        order_by="AgentSessionMessage.id",
        cascade="all, delete-orphan",
        back_populates="agent_session",
    )
    __table_args__ = (
        Index(
            "ix_agent_sessions_user_id_updated_at",
            "user_id",
            updated_at.desc(),
        ),
        Index(
            "ix_agent_sessions_ephemeral_updated_at",
            "updated_at",
            postgresql_where=text("is_ephemeral IS TRUE"),
            sqlite_where=text("is_ephemeral IS TRUE"),
        ),
        Index(
            "ix_agent_sessions_updated_at_id",
            "updated_at",
            "id",
        ),
        dict(sqlite_autoincrement=True),
    )


class AgentSessionMessage(HasId):
    __tablename__ = "agent_session_messages"
    agent_session_id: Mapped[int] = mapped_column(
        ForeignKey("agent_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    message: Mapped[PhoenixUIMessage] = mapped_column(_PhoenixUIMessage, nullable=False)
    message_id: Mapped[str] = mapped_column(
        String,
        sa.Computed(message["id"].as_string(), persisted=True),
        nullable=False,
        unique=True,
    )
    is_compaction_message: Mapped[bool] = mapped_column(
        Boolean,
        sa.Computed(
            func.coalesce(
                message[["metadata", "phoenix", "isCompactionMessage"]].as_boolean(),
                sa.false(),
            ),
            persisted=True,
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    agent_session: Mapped[AgentSession] = relationship(
        "AgentSession",
        back_populates="messages",
    )
    __table_args__ = (
        CheckConstraint(matches_uuid_format("message_id"), name="valid_message_id"),
        Index(
            "ix_agent_session_messages_agent_session_id_id",
            "agent_session_id",
            "id",
        ),
        Index(
            "ix_agent_session_messages_compaction",
            "agent_session_id",
            sa.desc("id"),
            postgresql_where=text("is_compaction_message"),
            sqlite_where=text("is_compaction_message"),
        ),
        dict(sqlite_autoincrement=True),
    )


class AgentSessionSnapshot(HasId):
    __tablename__ = "agent_session_snapshots"
    agent_session_id: Mapped[int] = mapped_column(
        ForeignKey("agent_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    bashkit_snapshot: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    agent_session: Mapped[AgentSession] = relationship(
        "AgentSession",
        back_populates="snapshot",
    )
    __table_args__ = (dict(sqlite_autoincrement=True),)


def _default_evaluation_delay_seconds(context: DefaultExecutionContext) -> int:
    """Spans have no quiet period; every other target starts at the default delay."""
    target = context.get_current_parameters()["evaluation_target"]  # type: ignore[no-untyped-call]
    return 0 if target == "SPAN" else DEFAULT_EVALUATION_DELAY_SECONDS


class ProjectEvaluator(HasId):
    """Attaches an evaluator to a project for online evaluation: which spans, traces or
    sessions to match, how they are sampled, and the annotation name results are
    written under. filter_condition and sampling_rate apply to every evaluation_target;
    evaluation_delay_seconds applies to TRACE and SESSION, which are evaluated once no
    new span has arrived for that long."""

    __tablename__ = "project_evaluators"
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    evaluator_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("evaluators.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    trace_project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[Identifier] = mapped_column(_Identifier, nullable=False)
    filter_condition: Mapped[str] = mapped_column(String, nullable=False, server_default="")
    evaluation_target: Mapped[EvaluationTarget] = mapped_column(
        CheckConstraint(
            "evaluation_target IN ('SPAN', 'TRACE', 'SESSION')",
            name="valid_evaluation_target",
        ),
        nullable=False,
    )
    evaluation_delay_seconds: Mapped[int] = mapped_column(
        Integer,
        CheckConstraint(
            "(evaluation_target = 'SPAN' AND evaluation_delay_seconds = 0) OR "
            "(evaluation_target <> 'SPAN' AND evaluation_delay_seconds >= "
            f"{MINIMUM_EVALUATION_DELAY_SECONDS})",
            name="valid_evaluation_delay_seconds",
        ),
        nullable=False,
        default=_default_evaluation_delay_seconds,
    )
    input_mapping: Mapped[Optional[InputMapping]] = mapped_column(
        _OptionalInputMapping, nullable=True
    )
    sampling_rate: Mapped[float] = mapped_column(
        Float,
        CheckConstraint(
            "0.0 <= sampling_rate AND sampling_rate <= 1.0",
            name="valid_sampling_rate",
        ),
        nullable=False,
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    tracing_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)
    cleanup_retry_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)

    project: Mapped["Project"] = relationship("Project", foreign_keys=[project_id])
    trace_project: Mapped["Project"] = relationship("Project", foreign_keys=[trace_project_id])
    evaluator: Mapped[Optional["Evaluator"]] = relationship("Evaluator")

    __table_args__ = (
        CheckConstraint(
            "(deleted_at IS NULL AND evaluator_id IS NOT NULL) "
            "OR (deleted_at IS NOT NULL AND evaluator_id IS NULL)",
            name="valid_lifecycle",
        ),
        Index(
            "ix_project_evaluators_live_name",
            "project_id",
            "name",
            unique=True,
            postgresql_where=text(live_row_predicate()),
            sqlite_where=text(live_row_predicate()),
        ),
        Index(
            "ix_project_evaluators_tombstoned",
            "deleted_at",
            "id",
            postgresql_where=text(tombstoned_row_predicate()),
            sqlite_where=text(tombstoned_row_predicate()),
        ),
        dict(sqlite_autoincrement=True),
    )


class ProjectEvaluatorState(Base):
    """Where the evaluation producers are for one project evaluator, apart from what users
    configure. A span evaluator evaluates only spans above ``span_start_rowid``; a trace or
    session evaluator has swept through ``swept_through_at``. A row is written when there is
    a position to record, and a missing row means no span start and a sweep from the
    evaluator's creation."""

    __tablename__ = "project_evaluator_state"
    project_evaluator_id: Mapped[int] = mapped_column(
        ForeignKey("project_evaluators.id", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )
    span_start_rowid: Mapped[Optional[int]] = mapped_column(_Integer, nullable=True)
    swept_through_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp, nullable=True)


class EvalWorkLease(HasId):
    """A named scan lease that normally keeps one replica at a time doing an evaluation
    producer's scan, so replicas do not repeat each other's queries. It is held while
    heartbeat_at stays fresh; once it goes stale another replica may take it. The lease is
    advisory: no write is fenced on it."""

    __tablename__ = "eval_work_leases"
    name: Mapped[str] = mapped_column(String, nullable=False)
    holder: Mapped[Optional[str]] = mapped_column(String)
    heartbeat_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)

    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (UniqueConstraint("name"), dict(sqlite_autoincrement=True))


SPAN_CURSOR_ID = 1

SPAN_ROWID_FLOOR = -(2**31)
"""An exclusive lower bound below every span id on every backend, inside the INT4 range so it
binds against ``spans.id``. New PostgreSQL deployments start span ids at
``SPAN_ROWID_FLOOR + 1``."""


class EvalSpanCursor(Base):
    """The span producer's position in the span arrival log, as Span.id values. The table
    holds a single row."""

    __tablename__ = "eval_span_cursors"
    id: Mapped[int] = mapped_column(
        _Integer,
        CheckConstraint("id = 1", name="single_row"),
        primary_key=True,
        autoincrement=False,
    )
    produced_through_id: Mapped[int] = mapped_column(_Integer, nullable=False, server_default="0")

    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )


class EvalWorkUnit(HasId):
    """A span-level eval task — run one evaluator against one span. The producer
    materializes rows here; consumers claim, run, and complete them."""

    __tablename__ = "eval_work_units"
    span_rowid: Mapped[int] = mapped_column(
        ForeignKey("spans.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_evaluator_id: Mapped[int] = mapped_column(
        ForeignKey("project_evaluators.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status: Mapped[EvalWorkStatus] = mapped_column(
        CheckConstraint(eval_work_status_check(), name="valid_eval_work_status"),
        default="PENDING",
        server_default="PENDING",
    )

    claimed_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)
    claimed_by: Mapped[Optional[str]] = mapped_column(String)

    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error: Mapped[Optional[str]] = mapped_column(String)
    cooldown_until: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)

    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    span: Mapped["Span"] = relationship("Span")
    project_evaluator: Mapped["ProjectEvaluator"] = relationship("ProjectEvaluator")

    __table_args__ = (
        UniqueConstraint("span_rowid", "project_evaluator_id"),
        Index(
            "ix_eval_work_units_claimable",
            "status",
            "id",
            "created_at",
            postgresql_where=text(queued_index_predicate()),
            sqlite_where=text(queued_index_predicate()),
        ),
        # Each evaluator's queued work by status and age, read without walking its history.
        # It covers the reads, which is also what makes SQLite pick it over the full
        # project_evaluator_id index.
        Index(
            "ix_eval_work_units_project_evaluator_live",
            "project_evaluator_id",
            "status",
            "created_at",
            postgresql_where=text(queued_index_predicate()),
            sqlite_where=text(queued_index_predicate()),
        ),
        Index(
            "ix_eval_work_units_terminal",
            "updated_at",
            postgresql_where=text(terminal_index_predicate()),
            sqlite_where=text(terminal_index_predicate()),
        ),
        # Each evaluator's newest success and newest failure, found without walking its history.
        Index(
            "ix_eval_work_units_project_evaluator_done",
            "project_evaluator_id",
            "updated_at",
            postgresql_where=text(done_index_predicate()),
            sqlite_where=text(done_index_predicate()),
        ),
        Index(
            "ix_eval_work_units_project_evaluator_failed",
            "project_evaluator_id",
            "updated_at",
            postgresql_where=text(failed_index_predicate()),
            sqlite_where=text(failed_index_predicate()),
        ),
        dict(sqlite_autoincrement=True),
    )


class EvalSessionWorkUnit(HasId):
    __tablename__ = "eval_session_work_units"
    project_session_rowid: Mapped[int] = mapped_column(
        ForeignKey("project_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_evaluator_id: Mapped[int] = mapped_column(
        ForeignKey("project_evaluators.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    decided_through: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False)
    status: Mapped[EvalWorkStatus] = mapped_column(
        CheckConstraint(eval_work_status_check(), name="valid_eval_work_status"),
        default="PENDING",
        server_default="PENDING",
    )
    claimed_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)
    claimed_by: Mapped[Optional[str]] = mapped_column(String)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error: Mapped[Optional[str]] = mapped_column(String)
    cooldown_until: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    project_session: Mapped["ProjectSession"] = relationship("ProjectSession")
    project_evaluator: Mapped["ProjectEvaluator"] = relationship("ProjectEvaluator")

    __table_args__ = (
        UniqueConstraint("project_session_rowid", "project_evaluator_id"),
        Index(
            "ix_eval_session_work_units_claimable",
            "status",
            "id",
            "created_at",
            postgresql_where=text(queued_index_predicate()),
            sqlite_where=text(queued_index_predicate()),
        ),
        # Each evaluator's queued work by status and age, read without walking its history.
        # It covers the reads, which is also what makes SQLite pick it over the full
        # project_evaluator_id index.
        Index(
            "ix_eval_session_work_units_project_evaluator_live",
            "project_evaluator_id",
            "status",
            "created_at",
            postgresql_where=text(queued_index_predicate()),
            sqlite_where=text(queued_index_predicate()),
        ),
        Index(
            "ix_eval_session_work_units_terminal",
            "updated_at",
            postgresql_where=text(terminal_index_predicate()),
            sqlite_where=text(terminal_index_predicate()),
        ),
        # Each evaluator's newest success and newest failure, found without walking its history.
        Index(
            "ix_eval_session_work_units_project_evaluator_done",
            "project_evaluator_id",
            "updated_at",
            postgresql_where=text(done_index_predicate()),
            sqlite_where=text(done_index_predicate()),
        ),
        Index(
            "ix_eval_session_work_units_project_evaluator_failed",
            "project_evaluator_id",
            "updated_at",
            postgresql_where=text(failed_index_predicate()),
            sqlite_where=text(failed_index_predicate()),
        ),
        dict(sqlite_autoincrement=True),
    )


class EvalTraceWorkUnit(HasId):
    """A trace-level eval task — run one evaluator against one trace."""

    __tablename__ = "eval_trace_work_units"
    trace_rowid: Mapped[int] = mapped_column(
        ForeignKey("traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_evaluator_id: Mapped[int] = mapped_column(
        ForeignKey("project_evaluators.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    decided_through: Mapped[datetime] = mapped_column(UtcTimeStamp, nullable=False)
    status: Mapped[EvalWorkStatus] = mapped_column(
        CheckConstraint(eval_work_status_check(), name="valid_eval_work_status"),
        default="PENDING",
        server_default="PENDING",
    )
    claimed_at: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)
    claimed_by: Mapped[Optional[str]] = mapped_column(String)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error: Mapped[Optional[str]] = mapped_column(String)
    cooldown_until: Mapped[Optional[datetime]] = mapped_column(UtcTimeStamp)
    created_at: Mapped[datetime] = mapped_column(UtcTimeStamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcTimeStamp, server_default=func.now(), onupdate=func.now()
    )

    trace: Mapped["Trace"] = relationship("Trace")
    project_evaluator: Mapped["ProjectEvaluator"] = relationship("ProjectEvaluator")

    __table_args__ = (
        UniqueConstraint("trace_rowid", "project_evaluator_id"),
        Index(
            "ix_eval_trace_work_units_claimable",
            "status",
            "id",
            "created_at",
            postgresql_where=text(queued_index_predicate()),
            sqlite_where=text(queued_index_predicate()),
        ),
        # Each evaluator's queued work by status and age, read without walking its history.
        # It covers the reads, which is also what makes SQLite pick it over the full
        # project_evaluator_id index.
        Index(
            "ix_eval_trace_work_units_project_evaluator_live",
            "project_evaluator_id",
            "status",
            "created_at",
            postgresql_where=text(queued_index_predicate()),
            sqlite_where=text(queued_index_predicate()),
        ),
        Index(
            "ix_eval_trace_work_units_terminal",
            "updated_at",
            postgresql_where=text(terminal_index_predicate()),
            sqlite_where=text(terminal_index_predicate()),
        ),
        # Each evaluator's newest success and newest failure, found without walking its history.
        Index(
            "ix_eval_trace_work_units_project_evaluator_done",
            "project_evaluator_id",
            "updated_at",
            postgresql_where=text(done_index_predicate()),
            sqlite_where=text(done_index_predicate()),
        ),
        Index(
            "ix_eval_trace_work_units_project_evaluator_failed",
            "project_evaluator_id",
            "updated_at",
            postgresql_where=text(failed_index_predicate()),
            sqlite_where=text(failed_index_predicate()),
        ),
        dict(sqlite_autoincrement=True),
    )
