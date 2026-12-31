"""Do not edit"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Literal, Optional, TypedDict, Union

from typing_extensions import NotRequired


class AgentSessionConflictError(TypedDict):
    code: Literal[
        "agent_session_busy",
        "agent_session_model_stale",
        "agent_session_messages_stale",
        "agent_session_tool_outputs_conflict",
        "agent_session_tool_approvals_conflict",
        "agent_session_already_compact",
        "agent_session_compaction_conflict",
    ]
    message: NotRequired[str]


class AgentSessionSummary(TypedDict):
    id: str
    title: str
    created_at: str
    updated_at: str
    is_ephemeral: bool


class AnnotationResult(TypedDict):
    label: NotRequired[str]
    score: NotRequired[float]
    explanation: NotRequired[str]


class AnonymousUser(TypedDict):
    auth_method: Literal["ANONYMOUS"]


class ApiKeyData(TypedDict):
    name: str
    description: NotRequired[str]
    expires_at: NotRequired[str]


class ApiKey(ApiKeyData):
    id: str
    created_at: str


class ApiKeyUser(TypedDict):
    id: str
    username: str
    email: Optional[str]


class AppContext(TypedDict):
    type: Literal["app"]
    currentDateTime: str
    timeZone: str


class AssistantMessageMetadataUsageCacheTokenDetails(TypedDict):
    cacheRead: int
    cacheWrite: int


class AssistantMessageMetadataUsageTokens(TypedDict):
    prompt: int
    completion: int
    total: int


class CategoricalAnnotationValue(TypedDict):
    label: str
    score: NotRequired[float]


class ChatCompletionErrorDetail(TypedDict):
    message: str
    type: str
    param: NotRequired[str]
    code: NotRequired[str]


class ChatCompletionErrorResponse(TypedDict):
    error: ChatCompletionErrorDetail


class ChatCompletionMessage(TypedDict):
    content: str
    role: NotRequired[Literal["assistant"]]


class ChatCompletionStreamOptions(TypedDict):
    include_usage: NotRequired[bool]


class ChatCompletionTextPart(TypedDict):
    type: Literal["text"]
    text: str


class ChatCompletionUsagePromptTokensDetails(TypedDict):
    cached_tokens: int


class ChatRequestCredential(TypedDict):
    key: Literal["GITHUB_PERSONAL_ACCESS_TOKEN"]
    value: str


class CodeEvaluatorUIContext(TypedDict):
    type: Literal["code_evaluator"]
    evaluatorNodeId: NotRequired[str]


class CodeEvaluatorVersion(TypedDict):
    id: str
    evaluator_id: str
    source_code: str
    created_at: str


class CodeEvaluatorVersionsResponseBody(TypedDict):
    data: Sequence[CodeEvaluatorVersion]
    next_cursor: Optional[str]


class CreateApiKeyRequestBody(TypedDict):
    data: ApiKeyData


class CreateDatasetLabelRequestBody(TypedDict):
    name: str
    color: str
    description: NotRequired[str]


class CreateDatasetSplitRequestBody(TypedDict):
    name: str
    description: NotRequired[str]
    color: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    example_ids: NotRequired[Sequence[str]]


class CreateExperimentRequestBody(TypedDict):
    name: NotRequired[str]
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    version_id: NotRequired[str]
    splits: NotRequired[Sequence[str]]
    repetitions: NotRequired[int]


class CreateExperimentRunRequestBody(TypedDict):
    dataset_example_id: str
    output: Any
    repetition_number: int
    start_time: str
    end_time: str
    trace_id: NotRequired[str]
    error: NotRequired[str]


class CreateExperimentRunResponseBodyData(TypedDict):
    id: str


class CreateProjectRequestBody(TypedDict):
    name: str
    description: NotRequired[str]


class CreateSpansResponseBody(TypedDict):
    total_received: int
    total_queued: int


class CreatedAgentSession(TypedDict):
    id: str


class CreatedApiKey(TypedDict):
    id: str
    name: str
    created_at: str
    key: str
    description: NotRequired[str]
    expires_at: NotRequired[str]


class CreatedCodeEvaluatorVersion(TypedDict):
    id: str
    evaluator_id: str
    source_code: str
    created_at: str
    was_created: bool


class CreatedCodeEvaluatorVersionResponseBody(TypedDict):
    data: CreatedCodeEvaluatorVersion


class CustomModelProvider(TypedDict):
    id: str
    name: str
    provider: str
    sdk: Literal["openai", "azure_openai", "anthropic", "google_genai", "aws_bedrock", "typesafe"]
    created_at: str
    updated_at: str
    description: NotRequired[str]


class CustomModelProviderEventData(TypedDict):
    custom_model_provider: CustomModelProvider


class CustomProviderModelSelection(TypedDict):
    providerType: Literal["custom"]
    providerId: str
    modelName: str


class DataUIPart(TypedDict):
    type: str
    data: Any
    id: NotRequired[str]


class Dataset(TypedDict):
    id: str
    name: str
    description: Optional[str]
    metadata: Mapping[str, Any]
    created_at: str
    updated_at: str
    example_count: int


class DatasetEventData(TypedDict):
    dataset: Dataset


class DatasetExampleSource(TypedDict):
    span_id: str
    span_node_id: str


class DatasetLabel(TypedDict):
    id: str
    name: str
    description: Optional[str]
    color: str


class DatasetSplit(TypedDict):
    id: str
    name: str
    description: Optional[str]
    color: str
    metadata: Mapping[str, Any]
    example_count: int
    created_at: str
    updated_at: str


class DatasetUIContext(TypedDict):
    type: Literal["dataset"]
    datasetNodeId: str
    datasetVersionNodeId: NotRequired[str]


class DatasetVersion(TypedDict):
    version_id: str
    description: Optional[str]
    metadata: Mapping[str, Any]
    created_at: datetime


class DatasetWithExampleCount(TypedDict):
    id: str
    name: str
    description: Optional[str]
    metadata: Mapping[str, Any]
    created_at: str
    updated_at: str
    example_count: int


class DecisionChoiceOption(TypedDict):
    value: str
    description: NotRequired[str]


class DecisionChoiceQuestion(TypedDict):
    type: Literal["choice"]
    name: str
    instructions: str
    choices: Sequence[DecisionChoiceOption]


class DecisionJsonState(TypedDict):
    type: Literal["json"]
    template: Any


class DecisionLabel(TypedDict):
    id: str
    name: str
    description: NotRequired[str]
    color: NotRequired[str]


class DecisionLabelData(TypedDict):
    name: str
    color: str
    description: NotRequired[str]


class DecisionLabelResponseBody(TypedDict):
    data: DecisionLabel


class DecisionLabelsResponseBody(TypedDict):
    data: Sequence[DecisionLabel]


class DecisionPredicateCriteria(TypedDict):
    true: NotRequired[str]
    false: NotRequired[str]


class DecisionPredicateQuestion(TypedDict):
    type: Literal["predicate"]
    name: str
    instructions: str
    criteria: NotRequired[DecisionPredicateCriteria]


class DecisionScaleLevel(TypedDict):
    label: str
    description: NotRequired[str]


class DecisionScaleQuestion(TypedDict):
    type: Literal["scale"]
    name: str
    instructions: str
    levels: Sequence[DecisionScaleLevel]


class DecisionTextState(TypedDict):
    type: Literal["text"]
    template: str


class DecisionVersionSelector(TypedDict):
    type: Literal["version"]
    decision_version_id: str


class DeleteSessionsRequestBody(TypedDict):
    session_identifiers: Sequence[str]


class Experiment(TypedDict):
    id: str
    dataset_id: str
    dataset_version_id: str
    name: str
    description: Optional[str]
    repetitions: int
    metadata: Mapping[str, Any]
    project_name: Optional[str]
    created_at: str
    updated_at: str
    example_count: int
    successful_run_count: int
    failed_run_count: int
    missing_run_count: int


class ExperimentEvaluationResult(TypedDict):
    label: NotRequired[str]
    score: NotRequired[float]
    explanation: NotRequired[str]


class ExperimentRun(TypedDict):
    dataset_example_id: str
    output: Any
    repetition_number: int
    start_time: str
    end_time: str
    id: str
    experiment_id: str
    trace_id: NotRequired[str]
    error: NotRequired[str]


class ExperimentTag(TypedDict):
    id: str
    name: str
    description: Optional[str]


class FileUIPart(TypedDict):
    type: Literal["file"]
    mediaType: str
    url: str
    filename: NotRequired[str]
    providerMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]


class GetApiKeysResponseBody(TypedDict):
    data: Sequence[ApiKey]


class GetCustomModelProvidersResponseBody(TypedDict):
    data: Sequence[CustomModelProvider]
    next_cursor: Optional[str]


class GetDatasetLabelResponseBody(TypedDict):
    data: DatasetLabel


class GetDatasetLabelsResponseBody(TypedDict):
    data: Sequence[DatasetLabel]
    next_cursor: Optional[str]


class GetDatasetResponseBody(TypedDict):
    data: DatasetWithExampleCount


class GetDecisionLabelsResponseBody(TypedDict):
    data: Sequence[DecisionLabel]
    next_cursor: Optional[str]


class GetExperimentResponseBody(TypedDict):
    data: Experiment


class GraphQLContext(TypedDict):
    type: Literal["graphql"]
    mutationsEnabled: bool


class InputMapping(TypedDict):
    literal_mapping: Mapping[str, Any]
    path_mapping: Mapping[str, str]


class InsertedSessionAnnotation(TypedDict):
    id: str


class InsertedSpanAnnotation(TypedDict):
    id: str


class InsertedSpanDocumentAnnotation(TypedDict):
    id: str


class InsertedTraceAnnotation(TypedDict):
    id: str


class LDAPUserData(TypedDict):
    email: str
    username: str
    role: Literal["SYSTEM", "ADMIN", "MEMBER", "VIEWER"]
    auth_method: Literal["LDAP"]


class LDAPUser(LDAPUserData):
    id: str
    created_at: str
    updated_at: str


class LatestDecisionVersionSelector(TypedDict):
    type: Literal["latest"]


class LatestPromptVersionSelector(TypedDict):
    type: Literal["latest"]


class ListAgentSessionsResponseBody(TypedDict):
    data: Sequence[AgentSessionSummary]
    next_cursor: Optional[str]


class ListDatasetLabelsForDatasetResponseBody(TypedDict):
    data: Sequence[DatasetLabel]


class ListDatasetSplitsResponseBody(TypedDict):
    data: Sequence[DatasetSplit]
    next_cursor: Optional[str]


class ListDatasetVersionsResponseBody(TypedDict):
    data: Sequence[DatasetVersion]
    next_cursor: Optional[str]


class ListDatasetsResponseBody(TypedDict):
    data: Sequence[Dataset]
    next_cursor: Optional[str]


class ListExperimentRunsResponseBody(TypedDict):
    data: Sequence[ExperimentRun]
    next_cursor: Optional[str]


class ListExperimentTagsResponseBody(TypedDict):
    data: Sequence[ExperimentTag]


class ListExperimentsResponseBody(TypedDict):
    data: Sequence[Experiment]
    next_cursor: Optional[str]


class LlmEvaluatorUIContext(TypedDict):
    type: Literal["llm_evaluator"]
    evaluatorNodeId: NotRequired[str]


class LocalUser(TypedDict):
    id: str
    created_at: str
    updated_at: str
    email: str
    username: str
    role: Literal["SYSTEM", "ADMIN", "MEMBER", "VIEWER"]
    auth_method: Literal["LOCAL"]
    password_needs_reset: bool


class LocalUserData(TypedDict):
    email: str
    username: str
    role: Literal["SYSTEM", "ADMIN", "MEMBER", "VIEWER"]
    auth_method: Literal["LOCAL"]
    password: NotRequired[str]


class McpAppCallToolRequestBody(TypedDict):
    serverId: str
    name: str
    credentials: NotRequired[Sequence[ChatRequestCredential]]
    arguments: NotRequired[Mapping[str, Any]]
    isApproved: NotRequired[bool]


class McpAppReadResourceRequestBody(TypedDict):
    serverId: str
    uri: str
    credentials: NotRequired[Sequence[ChatRequestCredential]]


class McpAppReadResourceResponseBody(TypedDict):
    data: Mapping[str, Any]


class McpAppToolCallApprovalRequired(TypedDict):
    status: NotRequired[Literal["approval_required"]]


class McpAppToolCallCompleted(TypedDict):
    result: Mapping[str, Any]
    status: NotRequired[Literal["completed"]]


class NamedParentReference(TypedDict):
    id: str
    name: str


class OAuth2UserData(TypedDict):
    email: str
    username: str
    role: Literal["SYSTEM", "ADMIN", "MEMBER", "VIEWER"]
    auth_method: Literal["OAUTH2"]
    oauth2_client_id: NotRequired[str]
    oauth2_user_id: NotRequired[str]


class OAuth2User(OAuth2UserData):
    id: str
    created_at: str
    updated_at: str
    profile_picture_url: NotRequired[str]


class OtlpStatus(TypedDict):
    code: NotRequired[int]
    message: NotRequired[str]


class ParentReference(TypedDict):
    id: str


class PatchDecisionLabelRequestBody(TypedDict):
    name: NotRequired[str]
    color: NotRequired[str]
    description: NotRequired[str]


class PatchDecisionRequestBody(TypedDict):
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]


class PatchProjectEvaluatorRequest(TypedDict):
    name: NotRequired[str]
    sampling_rate: NotRequired[float]
    filter_condition: NotRequired[str]
    enabled: NotRequired[bool]
    tracing_enabled: NotRequired[bool]
    input_mapping: NotRequired[InputMapping]
    evaluation_delay_seconds: NotRequired[int]


class PatchPromptRequestBody(TypedDict):
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]


class PlaygroundBuiltinModelUIContext(TypedDict):
    type: Literal["builtin"]
    provider: str
    modelName: str


class PlaygroundCustomProviderModelUIContext(TypedDict):
    type: Literal["custom"]
    customProviderId: str
    customProviderName: str
    provider: str
    modelName: str


class PlaygroundEvaluatorTaskUIContext(TypedDict):
    evaluatorKind: Literal["LLM", "CODE"]
    name: str
    kind: NotRequired[Literal["evaluator"]]
    isDirty: NotRequired[bool]


class PlaygroundEvaluatorUIContext(TypedDict):
    datasetEvaluatorId: str
    name: str
    kind: Literal["LLM", "CODE", "BUILTIN", "DECISION"]
    isBuiltin: bool
    isApplied: bool


class PlaygroundExperimentScaffoldUIContext(TypedDict):
    name: NotRequired[str]
    description: NotRequired[str]
    hasMetadata: NotRequired[bool]


class PlaygroundPromptTaskUIContext(TypedDict):
    kind: NotRequired[Literal["prompt"]]


class PredicateScoring(TypedDict):
    type: Literal["predicate"]
    threshold: NotRequired[float]
    optimization_direction: NotRequired[Literal["MINIMIZE", "MAXIMIZE", "NONE"]]


class Project(TypedDict):
    name: str
    id: str
    description: NotRequired[str]


class ProjectEvaluator(TypedDict):
    id: str
    project_id: str
    evaluator_id: str
    evaluator_type: Literal["llm", "code", "builtin", "decision"]
    trace_project_id: str
    name: str
    evaluation_target: Literal["SPAN", "TRACE", "SESSION"]
    sampling_rate: float
    filter_condition: str
    enabled: bool
    tracing_enabled: bool
    input_mapping: Optional[InputMapping]
    evaluation_delay_seconds: int


class ProjectEvaluatorEventData(TypedDict):
    project_evaluator: ProjectEvaluator
    project: NamedParentReference
    evaluator: NamedParentReference


class ProjectEvaluatorResponseBody(TypedDict):
    data: ProjectEvaluator


class ProjectEvaluatorsResponseBody(TypedDict):
    data: Sequence[ProjectEvaluator]
    next_cursor: Optional[str]


class ProjectEventData(TypedDict):
    project: Project


class ProjectRetentionPolicyData(TypedDict):
    project_id: str
    policy_id: Optional[str]


class ProjectUIContext(TypedDict):
    type: Literal["project"]
    projectNodeId: str
    spanFilter: NotRequired[str]


class PromptData(TypedDict):
    name: str
    description: NotRequired[str]
    source_prompt_id: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]


class Prompt(PromptData):
    id: str


class PromptAnthropicOutputConfig(TypedDict):
    effort: NotRequired[Literal["low", "medium", "high", "xhigh", "max"]]


class PromptAnthropicThinkingConfigAdaptive(TypedDict):
    type: Literal["adaptive"]
    display: NotRequired[Literal["summarized", "omitted"]]


class PromptAnthropicThinkingConfigDisabled(TypedDict):
    type: Literal["disabled"]


class PromptAnthropicThinkingConfigEnabled(TypedDict):
    type: Literal["enabled"]
    budget_tokens: int
    display: NotRequired[Literal["summarized", "omitted"]]


class PromptAwsInvocationParametersContent(TypedDict):
    max_tokens: NotRequired[int]
    temperature: NotRequired[float]
    top_p: NotRequired[float]
    stop_sequences: NotRequired[Sequence[str]]


class PromptAzureOpenAIInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptCerebrasInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptDeepSeekInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptEventData(TypedDict):
    prompt: Prompt


class PromptFireworksInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptGoogleThinkingConfig(TypedDict):
    thinking_budget: NotRequired[int]
    thinking_level: NotRequired[Literal["minimal", "low", "medium", "high"]]
    include_thoughts: NotRequired[bool]


class PromptGroqInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptMetaInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptMoonshotInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptOllamaInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptOpenAIInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptPerplexityInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptResponseFormatJSONSchemaDefinition(TypedDict):
    name: str
    description: NotRequired[str]
    schema: NotRequired[Mapping[str, Any]]
    strict: NotRequired[bool]


class PromptStringTemplate(TypedDict):
    type: Literal["string"]
    template: str


class PromptTogetherInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptToolChoiceNone(TypedDict):
    type: Literal["none"]


class PromptToolChoiceOneOrMore(TypedDict):
    type: Literal["one_or_more"]


class PromptToolChoiceSpecificFunctionTool(TypedDict):
    type: Literal["specific_function"]
    function_name: str


class PromptToolChoiceZeroOrMore(TypedDict):
    type: Literal["zero_or_more"]


class PromptToolFunctionDefinition(TypedDict):
    name: str
    description: NotRequired[str]
    parameters: NotRequired[Mapping[str, Any]]
    strict: NotRequired[bool]


class PromptToolRaw(TypedDict):
    type: Literal["raw"]
    raw: Mapping[str, Any]


class PromptUIContext(TypedDict):
    type: Literal["prompt"]
    promptNodeId: str


class PromptVersionSelector(TypedDict):
    type: Literal["version"]
    prompt_version_id: str


class PromptVersionTagData(TypedDict):
    name: str
    description: NotRequired[str]


class PromptVersionTag(PromptVersionTagData):
    id: str
    prompt_version_id: NotRequired[str]


class PromptVersionTagEventData(TypedDict):
    prompt_version_tag: PromptVersionTag
    prompt_version: ParentReference
    prompt: NamedParentReference


class PromptVersionUIContext(TypedDict):
    type: Literal["prompt_version"]
    promptNodeId: str
    promptVersionNodeId: str


class PromptXAIInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptZAIInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    top_p: NotRequired[float]
    seed: NotRequired[int]
    stop: NotRequired[Sequence[str]]
    reasoning_effort: NotRequired[Literal["none", "minimal", "low", "medium", "high", "xhigh"]]
    extra_body: NotRequired[Mapping[str, Any]]


class PydanticAIMessageMetadata(TypedDict):
    timestamp: NotRequired[str]


class ReasoningUIPart(TypedDict):
    type: Literal["reasoning"]
    text: str
    id: NotRequired[str]
    state: NotRequired[Literal["streaming", "done"]]
    providerMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]


class SandboxConfig(TypedDict):
    id: str
    name: str
    description: Optional[str]
    language: Literal["PYTHON", "TYPESCRIPT"]
    backend_type: str
    is_usable: bool


class SandboxConfigEventData(TypedDict):
    sandbox_config: SandboxConfig


class SandboxConfigsResponseBody(TypedDict):
    data: Sequence[SandboxConfig]
    next_cursor: Optional[str]


class ScaleScoring(TypedDict):
    type: Literal["scale"]
    include_label: NotRequired[bool]
    optimization_direction: NotRequired[Literal["MINIMIZE", "MAXIMIZE", "NONE"]]


class SecretKeyValue(TypedDict):
    key: str
    value: Optional[str]


class SessionAnnotationData(TypedDict):
    name: str
    annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]
    session_id: str
    result: NotRequired[AnnotationResult]
    metadata: NotRequired[Mapping[str, Any]]
    identifier: NotRequired[str]


class SessionAnnotation(SessionAnnotationData):
    id: str
    created_at: str
    updated_at: str
    source: Literal["API", "APP"]
    user_id: Optional[str]


class SessionAnnotationsResponseBody(TypedDict):
    data: Sequence[SessionAnnotation]
    next_cursor: Optional[str]


class SessionNoteData(TypedDict):
    session_id: str
    note: str
    identifier: NotRequired[str]


class SessionTraceData(TypedDict):
    id: str
    trace_id: str
    start_time: str
    end_time: str


class SessionUIContext(TypedDict):
    type: Literal["session"]
    projectNodeId: str
    sessionNodeId: str


class SetDatasetLabelsForDatasetResponseBody(TypedDict):
    data: Sequence[DatasetLabel]


class SetDatasetLabelsRequestBody(TypedDict):
    dataset_label_ids: NotRequired[Sequence[str]]


class SetDecisionLabelsRequestBody(TypedDict):
    decision_label_ids: Sequence[str]


class SetExperimentTagRequestBody(TypedDict):
    name: str
    description: NotRequired[str]


class SetExperimentTagResponseBody(TypedDict):
    data: ExperimentTag


class SetProjectAnnotationConfigsRequestBody(TypedDict):
    annotation_config_ids: Sequence[str]


class SetProjectRetentionPolicyRequestBody(TypedDict):
    policy_id: Optional[str]


class SetProjectRetentionPolicyResponseBody(TypedDict):
    data: ProjectRetentionPolicyData


class SourceDocumentUIPart(TypedDict):
    type: Literal["source-document"]
    sourceId: str
    mediaType: str
    title: str
    filename: NotRequired[str]
    providerMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]


class SourceUrlUIPart(TypedDict):
    type: Literal["source-url"]
    sourceId: str
    url: str
    title: NotRequired[str]
    providerMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]


class SpanAnnotationData(TypedDict):
    name: str
    annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]
    span_id: str
    result: NotRequired[AnnotationResult]
    metadata: NotRequired[Mapping[str, Any]]
    identifier: NotRequired[str]


class SpanAnnotation(SpanAnnotationData):
    id: str
    created_at: str
    updated_at: str
    source: Literal["API", "APP"]
    user_id: Optional[str]


class SpanAnnotationsResponseBody(TypedDict):
    data: Sequence[SpanAnnotation]
    next_cursor: Optional[str]


class SpanContext(TypedDict):
    trace_id: str
    span_id: str


class SpanDocumentAnnotationData(TypedDict):
    name: str
    annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]
    span_id: str
    document_position: int
    result: NotRequired[AnnotationResult]
    metadata: NotRequired[Mapping[str, Any]]
    identifier: NotRequired[str]


class SpanEvent(TypedDict):
    name: str
    timestamp: str
    attributes: NotRequired[Mapping[str, Any]]


class SpanNoteData(TypedDict):
    span_id: str
    note: str
    identifier: NotRequired[str]


class SpanUIContext(TypedDict):
    type: Literal["span"]
    projectNodeId: NotRequired[str]
    spanNodeId: NotRequired[str]
    otelSpanId: NotRequired[str]


class StepStartUIPart(TypedDict):
    type: Literal["step-start"]


class SubagentsContext(TypedDict):
    type: Literal["subagents"]
    enabled: bool


class SystemActor(TypedDict):
    type: Literal["system"]


class SystemApiKeyActor(TypedDict):
    type: Literal["system_api_key"]
    id: str
    name: str


class SystemApiKeyEventData(TypedDict):
    system_api_key: ApiKey


class TextContentPart(TypedDict):
    type: Literal["text"]
    text: str


class TextUIPart(TypedDict):
    type: Literal["text"]
    text: str
    state: NotRequired[Literal["streaming", "done"]]
    providerMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]


class ToolApproval(TypedDict):
    toolCallId: str
    approved: bool


class ToolApprovalRequested(TypedDict):
    id: str


class ToolApprovalResponded(TypedDict):
    id: str
    approved: bool
    reason: NotRequired[str]


class ToolApprovalRespondedPart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["approval-responded"]]
    input: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class ToolCallFunction(TypedDict):
    type: Literal["function"]
    name: str
    arguments: str


class ToolInputAvailablePart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["input-available"]]
    input: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class ToolOutputDeniedPart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["output-denied"]]
    input: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class ToolResultContentPart(TypedDict):
    type: Literal["tool_result"]
    tool_call_id: str
    tool_result: Optional[Union[bool, int, float, str, Mapping[str, Any], Sequence[Any]]]


class TraceAnnotationData(TypedDict):
    name: str
    annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]
    trace_id: str
    result: NotRequired[AnnotationResult]
    metadata: NotRequired[Mapping[str, Any]]
    identifier: NotRequired[str]


class TraceAnnotation(TraceAnnotationData):
    id: str
    created_at: str
    updated_at: str
    source: Literal["API", "APP"]
    user_id: Optional[str]


class TraceAnnotationsResponseBody(TypedDict):
    data: Sequence[TraceAnnotation]
    next_cursor: Optional[str]


class TraceNoteData(TypedDict):
    trace_id: str
    note: str
    identifier: NotRequired[str]


class TraceSpanData(TypedDict):
    id: str
    span_id: str
    parent_id: Optional[str]
    name: str
    span_kind: str
    status_code: str
    start_time: str
    end_time: str


class TraceUIContext(TypedDict):
    type: Literal["trace"]
    projectNodeId: str
    otelTraceId: str


class TransferTracesData(TypedDict):
    transferred_trace_count: int
    destination_project_id: str


class TransferTracesRequestBody(TypedDict):
    trace_identifiers: Sequence[str]
    destination_project_identifier: str


class TransferTracesResponseBody(TypedDict):
    data: TransferTracesData


class TurnTraceContext(TypedDict):
    traceId: str
    rootSpanId: str
    startedAt: str


class UpdateDatasetLabelRequestBody(TypedDict):
    name: NotRequired[str]
    color: NotRequired[str]
    description: NotRequired[str]


class UpdateDatasetLabelResponseBody(TypedDict):
    data: DatasetLabel


class UpdateDatasetSplitRequestBody(TypedDict):
    name: NotRequired[str]
    description: NotRequired[str]
    color: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    add_example_ids: NotRequired[Sequence[str]]
    remove_example_ids: NotRequired[Sequence[str]]


class UpdateDatasetSplitResponseBody(TypedDict):
    data: DatasetSplit


class UpdateExperimentRequestBody(TypedDict):
    name: NotRequired[str]
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]


class UpdateExperimentResponseBody(TypedDict):
    data: Experiment


class UpdateProjectRequestBody(TypedDict):
    description: NotRequired[str]


class UpdateProjectResponseBody(TypedDict):
    data: Project


class UploadDatasetData(TypedDict):
    dataset_id: str
    version_id: str
    num_created_examples: int
    num_updated_examples: int
    num_deleted_examples: int


class UploadDatasetResponseBody(TypedDict):
    data: UploadDatasetData


class UpsertExperimentEvaluationRequestBody(TypedDict):
    experiment_run_id: str
    name: str
    annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]
    start_time: str
    end_time: str
    result: NotRequired[ExperimentEvaluationResult]
    error: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    trace_id: NotRequired[str]


class UpsertExperimentEvaluationResponseBodyData(TypedDict):
    id: str


class UpsertOrDeleteSecretsRequest(TypedDict):
    secrets: Sequence[SecretKeyValue]


class UpsertOrDeleteSecretsResult(TypedDict):
    upserted_keys: Sequence[str]
    deleted_keys: Sequence[str]


class UserActor(TypedDict):
    type: Literal["user"]
    id: str
    username: str


class UserApiKey(TypedDict):
    id: str
    name: str
    created_at: str
    user: ApiKeyUser
    description: NotRequired[str]
    expires_at: NotRequired[str]


class UserApiKeyEventData(TypedDict):
    user_api_key: UserApiKey


class UserEventData(TypedDict):
    user: Union[LocalUser, OAuth2User, LDAPUser]


class ValidationError(TypedDict):
    loc: Sequence[Union[str, int]]
    msg: str
    type: str
    input: NotRequired[Any]
    ctx: NotRequired[Mapping[str, Any]]


class WebAccessContext(TypedDict):
    type: Literal["web_access"]
    enabled: bool


class WebhookTestEventData(TypedDict):
    pass


class PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolInputStreamingPart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["input-streaming"]]
    input: NotRequired[Any]
    rawInput: NotRequired[str]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputAvailablePart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    output: Any
    title: NotRequired[str]
    state: NotRequired[Literal["output-available"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    resultProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    preliminary: NotRequired[bool]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputErrorPart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    errorText: str
    title: NotRequired[str]
    state: NotRequired[Literal["output-error"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    resultProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PhoenixDbTypesDataStreamProtocolRequestTypesToolInputStreamingPart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["input-streaming"]]
    input: NotRequired[Any]
    rawInput: NotRequired[str]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputAvailablePart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["output-available"]]
    input: NotRequired[Any]
    output: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    resultProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    preliminary: NotRequired[bool]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputErrorPart(TypedDict):
    type: str
    toolCallId: str
    errorText: str
    title: NotRequired[str]
    state: NotRequired[Literal["output-error"]]
    input: NotRequired[Any]
    rawInput: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    resultProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PydanticAiUiVercelAiRequestTypesDynamicToolInputStreamingPart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["input-streaming"]]
    input: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PydanticAiUiVercelAiRequestTypesDynamicToolOutputAvailablePart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    output: Any
    title: NotRequired[str]
    state: NotRequired[Literal["output-available"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    preliminary: NotRequired[bool]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PydanticAiUiVercelAiRequestTypesDynamicToolOutputErrorPart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    errorText: str
    title: NotRequired[str]
    state: NotRequired[Literal["output-error"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PydanticAiUiVercelAiRequestTypesToolInputStreamingPart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["input-streaming"]]
    input: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PydanticAiUiVercelAiRequestTypesToolOutputAvailablePart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["output-available"]]
    input: NotRequired[Any]
    output: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    preliminary: NotRequired[bool]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class PydanticAiUiVercelAiRequestTypesToolOutputErrorPart(TypedDict):
    type: str
    toolCallId: str
    errorText: str
    title: NotRequired[str]
    state: NotRequired[Literal["output-error"]]
    input: NotRequired[Any]
    rawInput: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class AgentErrorData(TypedDict):
    errorText: str


class BindingCounts(TypedDict):
    project: int
    dataset: int


class McpAppData(TypedDict):
    resourceUri: str
    toolInput: Mapping[str, Any]
    result: Mapping[str, Any]
    serverId: NotRequired[str]
    serverHash: NotRequired[str]


class PhoenixToolCallCallbackProviderMetadata(TypedDict):
    toolExecutionEnvironment: Literal["client", "server"]
    toolInputEmittedAt: NotRequired[str]
    clientStartedAt: NotRequired[str]
    clientEndedAt: NotRequired[str]
    outcome: NotRequired[Literal["interrupted"]]


class PhoenixToolCallProviderMetadata(TypedDict):
    toolExecutionEnvironment: Literal["client", "server"]
    toolInputEmittedAt: NotRequired[str]


class ProblemFieldError(TypedDict):
    field: str
    code: str
    message: str


class SessionSummaryChunk(TypedDict):
    type: Literal["data-session-summary"]
    data: str
    id: NotRequired[str]
    transient: NotRequired[Literal[True]]


class TranscriptPersistedData(TypedDict):
    messageId: str


class AddDatasetLabelToDatasetResponseBody(TypedDict):
    data: DatasetLabel


class AnnotateSessionsRequestBody(TypedDict):
    data: Sequence[SessionAnnotationData]


class AnnotateSessionsResponseBody(TypedDict):
    data: Sequence[InsertedSessionAnnotation]


class AnnotateSpanDocumentsRequestBody(TypedDict):
    data: Sequence[SpanDocumentAnnotationData]


class AnnotateSpanDocumentsResponseBody(TypedDict):
    data: Sequence[InsertedSpanDocumentAnnotation]


class AnnotateSpansRequestBody(TypedDict):
    data: Sequence[SpanAnnotationData]


class AnnotateSpansResponseBody(TypedDict):
    data: Sequence[InsertedSpanAnnotation]


class AnnotateTracesRequestBody(TypedDict):
    data: Sequence[TraceAnnotationData]


class AnnotateTracesResponseBody(TypedDict):
    data: Sequence[InsertedTraceAnnotation]


class AssistantMessageMetadataUsage(TypedDict):
    tokens: AssistantMessageMetadataUsageTokens
    promptDetails: NotRequired[AssistantMessageMetadataUsageCacheTokenDetails]


class BuiltInModelProvider(TypedDict):
    provider: Literal[
        "OPENAI",
        "AZURE_OPENAI",
        "ANTHROPIC",
        "GOOGLE",
        "DEEPSEEK",
        "XAI",
        "OLLAMA",
        "AWS",
        "CEREBRAS",
        "FIREWORKS",
        "GROQ",
        "MOONSHOT",
        "MINIMAX",
        "PERPLEXITY",
        "TOGETHER",
        "ZAI",
        "META",
        "OPENROUTER",
        "TYPESAFE",
    ]
    name: str


class BuiltInProviderModelSelection(TypedDict):
    providerType: Literal["builtin"]
    provider: Literal[
        "OPENAI",
        "AZURE_OPENAI",
        "ANTHROPIC",
        "GOOGLE",
        "DEEPSEEK",
        "XAI",
        "OLLAMA",
        "AWS",
        "CEREBRAS",
        "FIREWORKS",
        "GROQ",
        "MOONSHOT",
        "MINIMAX",
        "PERPLEXITY",
        "TOGETHER",
        "ZAI",
        "META",
        "OPENROUTER",
        "TYPESAFE",
    ]
    modelName: str


class CategoricalAnnotationConfigData(TypedDict):
    type: Literal["CATEGORICAL"]
    name: str
    optimization_direction: Literal["MINIMIZE", "MAXIMIZE", "NONE"]
    values: Sequence[CategoricalAnnotationValue]
    description: NotRequired[str]


class CategoricalAnnotationConfig(CategoricalAnnotationConfigData):
    id: str


class ChatCompletionChoice(TypedDict):
    message: ChatCompletionMessage
    finish_reason: str
    index: NotRequired[int]


class ChatCompletionRequestMessage(TypedDict):
    role: Literal["system", "developer", "user", "assistant"]
    content: Union[str, Sequence[ChatCompletionTextPart]]


class ChatCompletionUsage(TypedDict):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    prompt_tokens_details: NotRequired[ChatCompletionUsagePromptTokensDetails]


class ChoiceScoring(TypedDict):
    type: Literal["choice"]
    scores: NotRequired[Mapping[str, float]]
    optimization_direction: NotRequired[Literal["MINIMIZE", "MAXIMIZE", "NONE"]]


class CloneDecisionRequestBody(TypedDict):
    name: str
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]


class ClonePromptRequestBody(TypedDict):
    name: str
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]


class ClonePromptResponseBody(TypedDict):
    data: Prompt


class ContinuousAnnotationConfigData(TypedDict):
    type: Literal["CONTINUOUS"]
    name: str
    optimization_direction: Literal["MINIMIZE", "MAXIMIZE", "NONE"]
    description: NotRequired[str]
    lower_bound: NotRequired[float]
    upper_bound: NotRequired[float]


class ContinuousAnnotationConfig(ContinuousAnnotationConfigData):
    id: str


class CreateAgentSessionResponseBody(TypedDict):
    data: CreatedAgentSession


class CreateApiKeyResponseBody(TypedDict):
    data: CreatedApiKey


class CreateChatCompletionRequestBody(TypedDict):
    model: str
    messages: Sequence[ChatCompletionRequestMessage]
    stream: NotRequired[bool]
    temperature: NotRequired[float]
    top_p: NotRequired[float]
    max_tokens: NotRequired[int]
    max_completion_tokens: NotRequired[int]
    stop: NotRequired[Union[str, Sequence[str]]]
    frequency_penalty: NotRequired[float]
    presence_penalty: NotRequired[float]
    seed: NotRequired[int]
    n: NotRequired[int]
    stream_options: NotRequired[ChatCompletionStreamOptions]
    tools: NotRequired[Sequence[Any]]
    tool_choice: NotRequired[Any]
    response_format: NotRequired[Mapping[str, Any]]


class CreateDatasetLabelResponseBody(TypedDict):
    data: DatasetLabel


class CreateDatasetSplitResponseBody(TypedDict):
    data: DatasetSplit


class CreateExperimentResponseBody(TypedDict):
    data: Experiment


class CreateExperimentRunResponseBody(TypedDict):
    data: CreateExperimentRunResponseBodyData


class CreateProjectEvaluatorRequest(TypedDict):
    name: str
    evaluator_id: str
    evaluation_target: Literal["SPAN", "TRACE", "SESSION"]
    sampling_rate: float
    filter_condition: NotRequired[str]
    enabled: NotRequired[bool]
    tracing_enabled: NotRequired[bool]
    input_mapping: NotRequired[InputMapping]
    evaluation_delay_seconds: NotRequired[int]


class CreateProjectResponseBody(TypedDict):
    data: Project


class CreatePromptVersionTagResponseBody(TypedDict):
    data: PromptVersionTag


class CreateSessionNoteRequestBody(TypedDict):
    data: SessionNoteData


class CreateSessionNoteResponseBody(TypedDict):
    data: InsertedSessionAnnotation


class CreateSpanNoteRequestBody(TypedDict):
    data: SpanNoteData


class CreateSpanNoteResponseBody(TypedDict):
    data: InsertedSpanAnnotation


class CreateTraceNoteRequestBody(TypedDict):
    data: TraceNoteData


class CreateTraceNoteResponseBody(TypedDict):
    data: InsertedTraceAnnotation


class CreateUserRequestBody(TypedDict):
    user: Union[LocalUserData, OAuth2UserData, LDAPUserData]
    send_welcome_email: NotRequired[bool]


class CreateUserResponseBody(TypedDict):
    data: Union[LocalUser, OAuth2User, LDAPUser]


class CustomModelProviderEvent(TypedDict):
    id: str
    type: Literal[
        "custom_model_provider.created",
        "custom_model_provider.updated",
        "custom_model_provider.deleted",
    ]
    resource_type: Literal["custom_model_provider"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: CustomModelProviderEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class DatasetEvent(TypedDict):
    id: str
    type: Literal["dataset.created", "dataset.updated", "dataset.deleted"]
    resource_type: Literal["dataset"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: DatasetEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class DatasetExample(TypedDict):
    id: str
    node_id: str
    input: Mapping[str, Any]
    output: Mapping[str, Any]
    metadata: Mapping[str, Any]
    updated_at: str
    source: NotRequired[DatasetExampleSource]


class DatasetVersionEventData(TypedDict):
    dataset_version: DatasetVersion
    dataset: NamedParentReference


class Decision(TypedDict):
    id: str
    name: str
    created_at: str
    updated_at: str
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    source_decision_id: NotRequired[str]


class DecisionData(TypedDict):
    name: str
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]


class DecisionEvaluatorDecision(TypedDict):
    decision_id: str
    selector: Union[DecisionVersionSelector, LatestDecisionVersionSelector]
    resolved_decision_version_id: str


class DecisionEvaluatorDecisionInput(TypedDict):
    selector: DecisionVersionSelector


class DecisionEventData(TypedDict):
    decision: Decision


class DecisionScoringConfig(TypedDict):
    questions: NotRequired[Mapping[str, Union[PredicateScoring, ChoiceScoring, ScaleScoring]]]


class DecisionVersion(TypedDict):
    id: str
    decision_id: str
    decision_name: str
    version_number: int
    tag_names: Sequence[str]
    template_format: Literal["MUSTACHE", "F_STRING", "NONE"]
    state: Union[DecisionTextState, DecisionJsonState]
    questions: Sequence[
        Union[DecisionPredicateQuestion, DecisionChoiceQuestion, DecisionScaleQuestion]
    ]
    variables: Sequence[str]
    model_provider: Literal[
        "OPENAI",
        "AZURE_OPENAI",
        "ANTHROPIC",
        "GOOGLE",
        "DEEPSEEK",
        "XAI",
        "OLLAMA",
        "AWS",
        "CEREBRAS",
        "FIREWORKS",
        "GROQ",
        "MOONSHOT",
        "MINIMAX",
        "PERPLEXITY",
        "TOGETHER",
        "ZAI",
        "META",
        "OPENROUTER",
        "TYPESAFE",
    ]
    model_name: str
    created_at: str
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    custom_provider_id: NotRequired[str]


class DecisionVersionData(TypedDict):
    template_format: Literal["MUSTACHE", "F_STRING", "NONE"]
    state: Union[DecisionTextState, DecisionJsonState]
    questions: Sequence[
        Union[DecisionPredicateQuestion, DecisionChoiceQuestion, DecisionScaleQuestion]
    ]
    model_provider: Literal[
        "OPENAI",
        "AZURE_OPENAI",
        "ANTHROPIC",
        "GOOGLE",
        "DEEPSEEK",
        "XAI",
        "OLLAMA",
        "AWS",
        "CEREBRAS",
        "FIREWORKS",
        "GROQ",
        "MOONSHOT",
        "MINIMAX",
        "PERPLEXITY",
        "TOGETHER",
        "ZAI",
        "META",
        "OPENROUTER",
        "TYPESAFE",
    ]
    model_name: str
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    custom_provider_id: NotRequired[str]


class DecisionVersionEventData(TypedDict):
    decision_version: DecisionVersion
    decision: NamedParentReference


class DecisionVersionTag(TypedDict):
    id: str
    name: str
    decision_version_id: str
    description: NotRequired[str]


class DecisionVersionTagData(TypedDict):
    name: str
    description: NotRequired[str]


class DecisionVersionTagEventData(TypedDict):
    decision_version_tag: DecisionVersionTag
    decision_version: ParentReference
    decision: NamedParentReference


class DynamicToolApprovalRequestedPart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    title: NotRequired[str]
    state: NotRequired[Literal["approval-requested"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class DynamicToolApprovalRespondedPart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    title: NotRequired[str]
    state: NotRequired[Literal["approval-responded"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class DynamicToolInputAvailablePart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    title: NotRequired[str]
    state: NotRequired[Literal["input-available"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class DynamicToolOutputDeniedPart(TypedDict):
    type: Literal["dynamic-tool"]
    toolName: str
    toolCallId: str
    input: Any
    title: NotRequired[str]
    state: NotRequired[Literal["output-denied"]]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class ExperimentEventData(TypedDict):
    experiment: Experiment
    dataset: NamedParentReference


class FreeformAnnotationConfigData(TypedDict):
    type: Literal["FREEFORM"]
    name: str
    description: NotRequired[str]
    optimization_direction: NotRequired[Literal["MINIMIZE", "MAXIMIZE", "NONE"]]
    threshold: NotRequired[float]
    lower_bound: NotRequired[float]
    upper_bound: NotRequired[float]


class FreeformAnnotationConfig(FreeformAnnotationConfigData):
    id: str


class GetAllUserApiKeysResponseBody(TypedDict):
    data: Sequence[UserApiKey]
    next_cursor: Optional[str]


class GetAnnotationConfigResponseBody(TypedDict):
    data: Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]


class GetAnnotationConfigsResponseBody(TypedDict):
    data: Sequence[
        Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]
    ]
    next_cursor: Optional[str]


class GetDecisionResponseBody(TypedDict):
    data: Decision


class GetDecisionVersionResponseBody(TypedDict):
    data: DecisionVersion


class GetDecisionVersionTagsResponseBody(TypedDict):
    data: Sequence[DecisionVersionTag]
    next_cursor: Optional[str]


class GetDecisionVersionsResponseBody(TypedDict):
    data: Sequence[DecisionVersion]
    next_cursor: Optional[str]


class GetDecisionsResponseBody(TypedDict):
    data: Sequence[Decision]
    next_cursor: Optional[str]


class GetModelProvidersResponseBody(TypedDict):
    data: Sequence[BuiltInModelProvider]


class GetProjectAnnotationConfigsResponseBody(TypedDict):
    data: Sequence[
        Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]
    ]
    next_cursor: Optional[str]


class GetProjectResponseBody(TypedDict):
    data: Project


class GetProjectsResponseBody(TypedDict):
    data: Sequence[Project]
    next_cursor: Optional[str]


class GetPromptVersionTagsResponseBody(TypedDict):
    data: Sequence[PromptVersionTag]
    next_cursor: Optional[str]


class GetPromptsResponseBody(TypedDict):
    data: Sequence[Prompt]
    next_cursor: Optional[str]


class GetUsersResponseBody(TypedDict):
    data: Sequence[Union[LocalUser, OAuth2User, LDAPUser]]
    next_cursor: Optional[str]


class GetViewerResponseBody(TypedDict):
    data: Union[LocalUser, OAuth2User, LDAPUser, AnonymousUser]


class HTTPValidationError(TypedDict):
    detail: NotRequired[Sequence[ValidationError]]


class IncompleteExperimentEvaluation(TypedDict):
    experiment_run: ExperimentRun
    dataset_example: DatasetExample
    evaluation_names: Sequence[str]


class IncompleteExperimentRun(TypedDict):
    dataset_example: DatasetExample
    repetition_numbers: Sequence[int]


class LLMEvaluatorPrompt(TypedDict):
    prompt_id: str
    selector: Union[PromptVersionSelector, LatestPromptVersionSelector]
    resolved_prompt_version_id: Optional[str]


class LLMEvaluatorPromptInput(TypedDict):
    selector: PromptVersionSelector


class LegacyAssistantMessageMetadata(TypedDict):
    type: Literal["assistant"]
    sessionId: str
    turnTraceContext: NotRequired[TurnTraceContext]
    usage: NotRequired[AssistantMessageMetadataUsage]
    interrupted: NotRequired[bool]


class ListDatasetExamplesData(TypedDict):
    dataset_id: str
    version_id: str
    examples: Sequence[DatasetExample]
    filtered_splits: NotRequired[Sequence[str]]


class ListDatasetExamplesResponseBody(TypedDict):
    data: ListDatasetExamplesData


class McpAppCallToolResponseBody(TypedDict):
    data: Union[McpAppToolCallCompleted, McpAppToolCallApprovalRequired]


class PatchCodeEvaluatorRequest(TypedDict):
    type: Literal["code"]
    name: NotRequired[str]
    description: NotRequired[str]
    sandbox_config_id: NotRequired[str]
    input_mapping: NotRequired[InputMapping]
    output_configs: NotRequired[
        Sequence[
            Union[
                CategoricalAnnotationConfigData,
                ContinuousAnnotationConfigData,
                FreeformAnnotationConfigData,
            ]
        ]
    ]
    input_schema: NotRequired[Mapping[str, Any]]


class PatchDatasetEvaluatorRequest(TypedDict):
    name: NotRequired[str]
    input_mapping: NotRequired[InputMapping]
    description: NotRequired[str]
    output_configs: NotRequired[
        Sequence[
            Union[
                CategoricalAnnotationConfigData,
                ContinuousAnnotationConfigData,
                FreeformAnnotationConfigData,
            ]
        ]
    ]


class PatchDecisionEvaluatorRequest(TypedDict):
    type: Literal["decision"]
    name: NotRequired[str]
    decision: NotRequired[DecisionEvaluatorDecisionInput]
    description: NotRequired[str]
    scoring_config: NotRequired[DecisionScoringConfig]


class PatchDecisionResponseBody(TypedDict):
    data: Decision


class PatchLLMEvaluatorRequest(TypedDict):
    type: Literal["llm"]
    name: NotRequired[str]
    description: NotRequired[str]
    prompt: NotRequired[LLMEvaluatorPromptInput]
    output_configs: NotRequired[Sequence[CategoricalAnnotationConfigData]]
    input_schema: NotRequired[Mapping[str, Any]]


class PatchPromptResponseBody(TypedDict):
    data: Prompt


class PhoenixAssistantMessageMetadata(TypedDict):
    type: Literal["assistant"]
    sessionId: str
    turnTraceContext: NotRequired[TurnTraceContext]
    usage: NotRequired[AssistantMessageMetadataUsage]
    interrupted: NotRequired[bool]


class PlaygroundInstanceUIContext(TypedDict):
    instanceId: int
    model: NotRequired[
        Union[PlaygroundBuiltinModelUIContext, PlaygroundCustomProviderModelUIContext]
    ]
    experimentId: NotRequired[str]
    task: NotRequired[Union[PlaygroundPromptTaskUIContext, PlaygroundEvaluatorTaskUIContext]]


class PlaygroundUIContext(TypedDict):
    type: Literal["playground"]
    taskKind: NotRequired[Literal["prompt", "evaluator"]]
    recordExperiments: NotRequired[bool]
    repetitions: NotRequired[int]
    nextExperimentScaffold: NotRequired[PlaygroundExperimentScaffoldUIContext]
    instances: NotRequired[Sequence[PlaygroundInstanceUIContext]]
    evaluators: NotRequired[Sequence[PlaygroundEvaluatorUIContext]]


class ProjectEvaluatorEvent(TypedDict):
    id: str
    type: Literal[
        "project_evaluator.created", "project_evaluator.updated", "project_evaluator.deleted"
    ]
    resource_type: Literal["project_evaluator"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: ProjectEvaluatorEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class ProjectEvent(TypedDict):
    id: str
    type: Literal["project.created", "project.updated", "project.deleted"]
    resource_type: Literal["project"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: ProjectEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class PromptAnthropicInvocationParametersContent(TypedDict):
    max_tokens: int
    temperature: NotRequired[float]
    top_p: NotRequired[float]
    stop_sequences: NotRequired[Sequence[str]]
    output_config: NotRequired[PromptAnthropicOutputConfig]
    thinking: NotRequired[
        Union[
            PromptAnthropicThinkingConfigDisabled,
            PromptAnthropicThinkingConfigEnabled,
            PromptAnthropicThinkingConfigAdaptive,
        ]
    ]
    extra_body: NotRequired[Mapping[str, Any]]


class PromptAwsInvocationParameters(TypedDict):
    type: Literal["aws"]
    aws: PromptAwsInvocationParametersContent


class PromptAzureOpenAIInvocationParameters(TypedDict):
    type: Literal["azure_openai"]
    azure_openai: PromptAzureOpenAIInvocationParametersContent


class PromptCerebrasInvocationParameters(TypedDict):
    type: Literal["cerebras"]
    cerebras: PromptCerebrasInvocationParametersContent


class PromptDeepSeekInvocationParameters(TypedDict):
    type: Literal["deepseek"]
    deepseek: PromptDeepSeekInvocationParametersContent


class PromptEvent(TypedDict):
    id: str
    type: Literal["prompt.created", "prompt.updated", "prompt.deleted"]
    resource_type: Literal["prompt"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: PromptEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class PromptFireworksInvocationParameters(TypedDict):
    type: Literal["fireworks"]
    fireworks: PromptFireworksInvocationParametersContent


class PromptGoogleInvocationParametersContent(TypedDict):
    temperature: NotRequired[float]
    max_output_tokens: NotRequired[int]
    stop_sequences: NotRequired[Sequence[str]]
    presence_penalty: NotRequired[float]
    frequency_penalty: NotRequired[float]
    top_p: NotRequired[float]
    top_k: NotRequired[int]
    thinking_config: NotRequired[PromptGoogleThinkingConfig]


class PromptGroqInvocationParameters(TypedDict):
    type: Literal["groq"]
    groq: PromptGroqInvocationParametersContent


class PromptMetaInvocationParameters(TypedDict):
    type: Literal["meta"]
    meta: PromptMetaInvocationParametersContent


class PromptMoonshotInvocationParameters(TypedDict):
    type: Literal["moonshot"]
    moonshot: PromptMoonshotInvocationParametersContent


class PromptOllamaInvocationParameters(TypedDict):
    type: Literal["ollama"]
    ollama: PromptOllamaInvocationParametersContent


class PromptOpenAIInvocationParameters(TypedDict):
    type: Literal["openai"]
    openai: PromptOpenAIInvocationParametersContent


class PromptPerplexityInvocationParameters(TypedDict):
    type: Literal["perplexity"]
    perplexity: PromptPerplexityInvocationParametersContent


class PromptResponseFormatJSONSchema(TypedDict):
    type: Literal["json_schema"]
    json_schema: PromptResponseFormatJSONSchemaDefinition


class PromptTogetherInvocationParameters(TypedDict):
    type: Literal["together"]
    together: PromptTogetherInvocationParametersContent


class PromptToolFunction(TypedDict):
    type: Literal["function"]
    function: PromptToolFunctionDefinition


class PromptTools(TypedDict):
    type: Literal["tools"]
    tools: Sequence[Union[PromptToolFunction, PromptToolRaw]]
    tool_choice: NotRequired[
        Union[
            PromptToolChoiceNone,
            PromptToolChoiceZeroOrMore,
            PromptToolChoiceOneOrMore,
            PromptToolChoiceSpecificFunctionTool,
        ]
    ]
    disable_parallel_tool_calls: NotRequired[bool]


class PromptVersionTagEvent(TypedDict):
    id: str
    type: Literal[
        "prompt_version_tag.created", "prompt_version_tag.updated", "prompt_version_tag.deleted"
    ]
    resource_type: Literal["prompt_version_tag"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: PromptVersionTagEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class PromptXAIInvocationParameters(TypedDict):
    type: Literal["xai"]
    xai: PromptXAIInvocationParametersContent


class PromptZAIInvocationParameters(TypedDict):
    type: Literal["zai"]
    zai: PromptZAIInvocationParametersContent


class ResponseBodyUpsertOrDeleteSecretsResult(TypedDict):
    data: UpsertOrDeleteSecretsResult


class SandboxConfigEvent(TypedDict):
    id: str
    type: Literal["sandbox_config.created", "sandbox_config.updated", "sandbox_config.deleted"]
    resource_type: Literal["sandbox_config"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: SandboxConfigEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class SessionData(TypedDict):
    id: str
    session_id: str
    project_id: str
    start_time: str
    end_time: str
    traces: Sequence[SessionTraceData]
    token_count_prompt: NotRequired[int]
    token_count_completion: NotRequired[int]
    token_count_total: NotRequired[int]


class SetProjectAnnotationConfigsResponseBody(TypedDict):
    data: Sequence[
        Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]
    ]
    next_cursor: Optional[str]


class Span(TypedDict):
    name: str
    context: SpanContext
    span_kind: str
    start_time: str
    end_time: str
    status_code: str
    id: NotRequired[str]
    parent_id: NotRequired[str]
    status_message: NotRequired[str]
    attributes: NotRequired[Mapping[str, Any]]
    events: NotRequired[Sequence[SpanEvent]]


class SpansResponseBody(TypedDict):
    data: Sequence[Span]
    next_cursor: Optional[str]


class SubmitAgentSessionToolApprovalsRequestBody(TypedDict):
    toolApprovals: Sequence[ToolApproval]
    lastMessageId: str


class SubmitAgentSessionToolOutputsRequestBody(TypedDict):
    toolOutputs: Sequence[
        Union[
            PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputAvailablePart,
            PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputErrorPart,
            PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputAvailablePart,
            PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputErrorPart,
        ]
    ]
    lastMessageId: str


class SystemApiKeyEvent(TypedDict):
    id: str
    type: Literal["system_api_key.created", "system_api_key.deleted"]
    resource_type: Literal["system_api_key"]
    action: Literal["created", "deleted"]
    timestamp: str
    data: SystemApiKeyEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class ToolApprovalRequestedPart(TypedDict):
    type: str
    toolCallId: str
    title: NotRequired[str]
    state: NotRequired[Literal["approval-requested"]]
    input: NotRequired[Any]
    providerExecuted: NotRequired[bool]
    callProviderMetadata: NotRequired[Mapping[str, Mapping[str, Any]]]
    approval: NotRequired[Union[ToolApprovalRequested, ToolApprovalResponded]]


class ToolCallContentPart(TypedDict):
    type: Literal["tool_call"]
    tool_call_id: str
    tool_call: ToolCallFunction


class TraceData(TypedDict):
    id: str
    trace_id: str
    project_id: str
    start_time: str
    end_time: str
    token_count_prompt: NotRequired[int]
    token_count_completion: NotRequired[int]
    token_count_total: NotRequired[int]
    spans: NotRequired[Sequence[TraceSpanData]]


class UIContexts(TypedDict):
    project: NotRequired[ProjectUIContext]
    trace: NotRequired[TraceUIContext]
    session: NotRequired[SessionUIContext]
    span: NotRequired[SpanUIContext]
    prompt: NotRequired[PromptUIContext]
    promptVersion: NotRequired[PromptVersionUIContext]
    dataset: NotRequired[DatasetUIContext]
    playground: NotRequired[PlaygroundUIContext]
    codeEvaluator: NotRequired[CodeEvaluatorUIContext]
    llmEvaluator: NotRequired[LlmEvaluatorUIContext]


class UpdateAnnotationConfigResponseBody(TypedDict):
    data: Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]


class UpsertExperimentEvaluationResponseBody(TypedDict):
    data: UpsertExperimentEvaluationResponseBodyData


class UserApiKeyEvent(TypedDict):
    id: str
    type: Literal["user_api_key.created", "user_api_key.deleted"]
    resource_type: Literal["user_api_key"]
    action: Literal["created", "deleted"]
    timestamp: str
    data: UserApiKeyEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class UserEvent(TypedDict):
    id: str
    type: Literal["user.created", "user.updated", "user.deleted"]
    resource_type: Literal["user"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: UserEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class WebhookTestEvent(TypedDict):
    type: Literal["webhook.test"]
    id: str
    resource_type: Literal["webhook"]
    action: Literal["test"]
    timestamp: str
    data: WebhookTestEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class AgentErrorChunk(TypedDict):
    type: Literal["data-error"]
    data: AgentErrorData
    id: NotRequired[str]
    transient: NotRequired[bool]


class ProblemDetail(TypedDict):
    type: str
    title: str
    status: int
    detail: str
    code: str
    reason: NotRequired[str]
    errors: NotRequired[Sequence[ProblemFieldError]]
    existing_id: NotRequired[str]
    current_version_id: NotRequired[str]
    binding_counts: NotRequired[BindingCounts]


class TranscriptPersistedChunk(TypedDict):
    type: Literal["data-transcript-persisted"]
    data: TranscriptPersistedData
    id: NotRequired[str]
    transient: NotRequired[Literal[True]]


class AgentSessionData(TypedDict):
    id: str
    title: str
    created_at: str
    updated_at: str
    is_ephemeral: bool
    model: Union[CustomProviderModelSelection, BuiltInProviderModelSelection]
    is_active: bool
    last_message_id: NotRequired[str]


class AnnotationConfigEventData(TypedDict):
    annotation_config: Union[
        CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig
    ]


class AssignAnnotationConfigToProjectResponseBody(TypedDict):
    data: Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]


class BuiltInEvaluatorDefinition(TypedDict):
    type: Literal["builtin"]
    id: str
    name: str
    description: Optional[str]
    key: str
    input_schema: Mapping[str, Any]
    output_configs: Sequence[
        Union[
            CategoricalAnnotationConfigData,
            ContinuousAnnotationConfigData,
            FreeformAnnotationConfigData,
        ]
    ]


class ChatCompletion(TypedDict):
    id: str
    created: int
    model: str
    choices: Sequence[ChatCompletionChoice]
    usage: ChatCompletionUsage
    object: NotRequired[Literal["chat.completion"]]


class CloneDecisionResponseBody(TypedDict):
    data: Decision


class CodeEvaluatorDefinition(TypedDict):
    type: Literal["code"]
    id: str
    name: str
    description: Optional[str]
    language: Literal["PYTHON", "TYPESCRIPT"]
    sandbox_config_id: Optional[str]
    input_mapping: Optional[InputMapping]
    output_configs: Sequence[
        Union[
            CategoricalAnnotationConfigData,
            ContinuousAnnotationConfigData,
            FreeformAnnotationConfigData,
        ]
    ]
    current_version_id: Optional[str]
    source_code: Optional[str]
    input_schema: Optional[Mapping[str, Any]]


class CodeEvaluatorVersionRequest(TypedDict):
    source_code: str
    expected_current_version_id: NotRequired[str]
    description: NotRequired[str]
    sandbox_config_id: NotRequired[str]
    input_mapping: NotRequired[InputMapping]
    output_configs: NotRequired[
        Sequence[
            Union[
                CategoricalAnnotationConfigData,
                ContinuousAnnotationConfigData,
                FreeformAnnotationConfigData,
            ]
        ]
    ]
    input_schema: NotRequired[Mapping[str, Any]]


class CompactAgentSessionRequestBody(TypedDict):
    model: Union[CustomProviderModelSelection, BuiltInProviderModelSelection]


class CreateAgentSessionRequestBody(TypedDict):
    model: Union[CustomProviderModelSelection, BuiltInProviderModelSelection]
    title: NotRequired[str]
    is_ephemeral: NotRequired[bool]


class CreateAnnotationConfigResponseBody(TypedDict):
    data: Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]


class CreateCodeEvaluatorRequest(TypedDict):
    type: Literal["code"]
    name: str
    source_code: str
    language: Literal["PYTHON", "TYPESCRIPT"]
    sandbox_config_id: str
    input_mapping: InputMapping
    output_configs: Sequence[
        Union[
            CategoricalAnnotationConfigData,
            ContinuousAnnotationConfigData,
            FreeformAnnotationConfigData,
        ]
    ]
    description: NotRequired[str]
    input_schema: NotRequired[Mapping[str, Any]]


class CreateDatasetEvaluatorRequest(TypedDict):
    name: str
    evaluator_id: str
    input_mapping: InputMapping
    description: NotRequired[str]
    output_configs: NotRequired[
        Sequence[
            Union[
                CategoricalAnnotationConfigData,
                ContinuousAnnotationConfigData,
                FreeformAnnotationConfigData,
            ]
        ]
    ]


class CreateDecisionEvaluatorRequest(TypedDict):
    type: Literal["decision"]
    name: str
    decision: DecisionEvaluatorDecisionInput
    description: NotRequired[str]
    scoring_config: NotRequired[DecisionScoringConfig]


class CreateDecisionRequestBody(TypedDict):
    decision: DecisionData
    version: DecisionVersionData
    tags: NotRequired[Sequence[DecisionVersionTagData]]


class CreateDecisionResponseBody(TypedDict):
    data: DecisionVersion


class CreateDecisionVersionRequestBody(TypedDict):
    version: DecisionVersionData
    tags: NotRequired[Sequence[DecisionVersionTagData]]


class CreateDecisionVersionResponseBody(TypedDict):
    data: DecisionVersion


class CreateDecisionVersionTagResponseBody(TypedDict):
    data: DecisionVersionTag


class CreateLLMEvaluatorRequest(TypedDict):
    type: Literal["llm"]
    name: str
    prompt: LLMEvaluatorPromptInput
    output_configs: Sequence[CategoricalAnnotationConfigData]
    description: NotRequired[str]
    input_schema: NotRequired[Mapping[str, Any]]


class CreateSpansRequestBody(TypedDict):
    data: Sequence[Span]


class DatasetEvaluator(TypedDict):
    id: str
    dataset_id: str
    evaluator_id: str
    evaluator_type: Literal["llm", "code", "builtin", "decision"]
    trace_project_id: str
    name: str
    input_mapping: InputMapping
    description: Optional[str]
    output_configs: Optional[
        Sequence[
            Union[
                CategoricalAnnotationConfigData,
                ContinuousAnnotationConfigData,
                FreeformAnnotationConfigData,
            ]
        ]
    ]


class DatasetEvaluatorEventData(TypedDict):
    dataset_evaluator: DatasetEvaluator
    dataset: NamedParentReference
    evaluator: NamedParentReference


class DatasetEvaluatorResponseBody(TypedDict):
    data: DatasetEvaluator


class DatasetEvaluatorsResponseBody(TypedDict):
    data: Sequence[DatasetEvaluator]
    next_cursor: Optional[str]


class DatasetVersionEvent(TypedDict):
    type: Literal["dataset_version.created"]
    id: str
    resource_type: Literal["dataset_version"]
    action: Literal["created"]
    timestamp: str
    data: DatasetVersionEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class DecisionEvaluatorDefinition(TypedDict):
    type: Literal["decision"]
    id: str
    name: str
    description: Optional[str]
    decision: DecisionEvaluatorDecision
    scoring_config: DecisionScoringConfig
    output_configs: Sequence[
        Union[
            CategoricalAnnotationConfigData,
            ContinuousAnnotationConfigData,
            FreeformAnnotationConfigData,
        ]
    ]


class DecisionEvent(TypedDict):
    id: str
    type: Literal["decision.created", "decision.updated", "decision.deleted"]
    resource_type: Literal["decision"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: DecisionEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class DecisionVersionEvent(TypedDict):
    type: Literal["decision_version.created"]
    id: str
    resource_type: Literal["decision_version"]
    action: Literal["created"]
    timestamp: str
    data: DecisionVersionEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class DecisionVersionTagEvent(TypedDict):
    id: str
    type: Literal[
        "decision_version_tag.created",
        "decision_version_tag.updated",
        "decision_version_tag.deleted",
    ]
    resource_type: Literal["decision_version_tag"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: DecisionVersionTagEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class DeleteAnnotationConfigResponseBody(TypedDict):
    data: Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig]


class ExperimentEvent(TypedDict):
    id: str
    type: Literal["experiment.created", "experiment.updated", "experiment.deleted"]
    resource_type: Literal["experiment"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: ExperimentEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class GetAgentSessionResponseBody(TypedDict):
    data: AgentSessionData


class GetIncompleteEvaluationsResponseBody(TypedDict):
    data: Sequence[IncompleteExperimentEvaluation]
    next_cursor: Optional[str]


class GetIncompleteExperimentRunsResponseBody(TypedDict):
    data: Sequence[IncompleteExperimentRun]
    next_cursor: Optional[str]


class GetSessionResponseBody(TypedDict):
    data: SessionData


class GetSessionsResponseBody(TypedDict):
    data: Sequence[SessionData]
    next_cursor: Optional[str]


class GetSpanResponseBody(TypedDict):
    data: Span


class GetTracesResponseBody(TypedDict):
    data: Sequence[TraceData]
    next_cursor: Optional[str]


class LLMEvaluatorDefinition(TypedDict):
    type: Literal["llm"]
    id: str
    name: str
    description: Optional[str]
    prompt: LLMEvaluatorPrompt
    output_configs: Sequence[CategoricalAnnotationConfigData]
    input_schema: Optional[Mapping[str, Any]]


class LegacyAssistantMetadataUIMessage(TypedDict):
    id: str
    role: Literal["system", "user", "assistant"]
    parts: Sequence[
        Union[
            TextUIPart,
            ReasoningUIPart,
            PydanticAiUiVercelAiRequestTypesToolInputStreamingPart,
            ToolInputAvailablePart,
            PydanticAiUiVercelAiRequestTypesToolOutputAvailablePart,
            PydanticAiUiVercelAiRequestTypesToolOutputErrorPart,
            ToolApprovalRequestedPart,
            ToolApprovalRespondedPart,
            ToolOutputDeniedPart,
            PydanticAiUiVercelAiRequestTypesDynamicToolInputStreamingPart,
            DynamicToolInputAvailablePart,
            PydanticAiUiVercelAiRequestTypesDynamicToolOutputAvailablePart,
            PydanticAiUiVercelAiRequestTypesDynamicToolOutputErrorPart,
            DynamicToolApprovalRequestedPart,
            DynamicToolApprovalRespondedPart,
            DynamicToolOutputDeniedPart,
            SourceUrlUIPart,
            SourceDocumentUIPart,
            FileUIPart,
            DataUIPart,
            StepStartUIPart,
        ]
    ]
    metadata: NotRequired[LegacyAssistantMessageMetadata]


class LegacyChatRegenerateMessage(TypedDict):
    trigger: Literal["regenerate-message"]
    id: str
    messages: Sequence[LegacyAssistantMetadataUIMessage]
    model: Union[CustomProviderModelSelection, BuiltInProviderModelSelection]
    messageId: NotRequired[str]
    ingestTraces: NotRequired[bool]
    exportRemoteTraces: NotRequired[bool]
    attachUserId: NotRequired[bool]
    contexts: NotRequired[
        Sequence[
            Union[
                AppContext,
                ProjectUIContext,
                TraceUIContext,
                SessionUIContext,
                PromptUIContext,
                PromptVersionUIContext,
                SpanUIContext,
                PlaygroundUIContext,
                CodeEvaluatorUIContext,
                LlmEvaluatorUIContext,
                DatasetUIContext,
                GraphQLContext,
                WebAccessContext,
                SubagentsContext,
            ]
        ]
    ]
    editPermission: NotRequired[Literal["manual", "bypass"]]
    requestedSkills: NotRequired[Sequence[str]]


class LegacyChatSubmitMessage(TypedDict):
    id: str
    messages: Sequence[LegacyAssistantMetadataUIMessage]
    model: Union[CustomProviderModelSelection, BuiltInProviderModelSelection]
    trigger: NotRequired[Literal["submit-message"]]
    ingestTraces: NotRequired[bool]
    exportRemoteTraces: NotRequired[bool]
    attachUserId: NotRequired[bool]
    contexts: NotRequired[
        Sequence[
            Union[
                AppContext,
                ProjectUIContext,
                TraceUIContext,
                SessionUIContext,
                PromptUIContext,
                PromptVersionUIContext,
                SpanUIContext,
                PlaygroundUIContext,
                CodeEvaluatorUIContext,
                LlmEvaluatorUIContext,
                DatasetUIContext,
                GraphQLContext,
                WebAccessContext,
                SubagentsContext,
            ]
        ]
    ]
    editPermission: NotRequired[Literal["manual", "bypass"]]
    requestedSkills: NotRequired[Sequence[str]]


class PatchAgentSessionRequestBody(TypedDict):
    title: NotRequired[str]
    model: NotRequired[Union[CustomProviderModelSelection, BuiltInProviderModelSelection]]


class PatchAgentSessionResponseBody(TypedDict):
    data: AgentSessionData


class PhoenixUserMessageMetadata(TypedDict):
    type: Literal["user"]
    currentDateTime: str
    timeZone: str
    isCompactionMessage: NotRequired[bool]
    uiContexts: NotRequired[UIContexts]
    editPermission: NotRequired[Literal["manual", "bypass"]]


class PromptAnthropicInvocationParameters(TypedDict):
    type: Literal["anthropic"]
    anthropic: PromptAnthropicInvocationParametersContent


class PromptGoogleInvocationParameters(TypedDict):
    type: Literal["google"]
    google: PromptGoogleInvocationParametersContent


class PromptMessage(TypedDict):
    role: Literal["user", "assistant", "model", "ai", "tool", "system", "developer"]
    content: Union[
        str, Sequence[Union[TextContentPart, ToolCallContentPart, ToolResultContentPart]]
    ]


class AnnotationConfigEvent(TypedDict):
    id: str
    type: Literal[
        "annotation_config.created", "annotation_config.updated", "annotation_config.deleted"
    ]
    resource_type: Literal["annotation_config"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: AnnotationConfigEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class DatasetEvaluatorEvent(TypedDict):
    id: str
    type: Literal[
        "dataset_evaluator.created", "dataset_evaluator.updated", "dataset_evaluator.deleted"
    ]
    resource_type: Literal["dataset_evaluator"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: DatasetEvaluatorEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class EvaluatorDefinitionResponseBody(TypedDict):
    data: Union[
        CodeEvaluatorDefinition,
        LLMEvaluatorDefinition,
        BuiltInEvaluatorDefinition,
        DecisionEvaluatorDefinition,
    ]


class EvaluatorDefinitionsResponseBody(TypedDict):
    data: Sequence[
        Union[
            CodeEvaluatorDefinition,
            LLMEvaluatorDefinition,
            BuiltInEvaluatorDefinition,
            DecisionEvaluatorDefinition,
        ]
    ]
    next_cursor: Optional[str]


class EvaluatorEventData(TypedDict):
    evaluator: Union[
        CodeEvaluatorDefinition,
        LLMEvaluatorDefinition,
        BuiltInEvaluatorDefinition,
        DecisionEvaluatorDefinition,
    ]


class MessageMetadata(TypedDict):
    phoenix: NotRequired[Union[PhoenixAssistantMessageMetadata, PhoenixUserMessageMetadata]]
    pydantic_ai: NotRequired[PydanticAIMessageMetadata]


class PhoenixUIMessage(TypedDict):
    id: str
    role: Literal["system", "user", "assistant"]
    parts: Sequence[
        Union[
            TextUIPart,
            ReasoningUIPart,
            PhoenixDbTypesDataStreamProtocolRequestTypesToolInputStreamingPart,
            ToolInputAvailablePart,
            PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputAvailablePart,
            PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputErrorPart,
            ToolApprovalRequestedPart,
            ToolApprovalRespondedPart,
            ToolOutputDeniedPart,
            PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolInputStreamingPart,
            DynamicToolInputAvailablePart,
            PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputAvailablePart,
            PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputErrorPart,
            DynamicToolApprovalRequestedPart,
            DynamicToolApprovalRespondedPart,
            DynamicToolOutputDeniedPart,
            SourceUrlUIPart,
            SourceDocumentUIPart,
            FileUIPart,
            DataUIPart,
            StepStartUIPart,
        ]
    ]
    metadata: NotRequired[MessageMetadata]


class PromptChatTemplate(TypedDict):
    type: Literal["chat"]
    messages: Sequence[PromptMessage]


class PromptVersionData(TypedDict):
    model_provider: Literal[
        "OPENAI",
        "AZURE_OPENAI",
        "ANTHROPIC",
        "GOOGLE",
        "DEEPSEEK",
        "XAI",
        "OLLAMA",
        "AWS",
        "CEREBRAS",
        "FIREWORKS",
        "GROQ",
        "MOONSHOT",
        "MINIMAX",
        "PERPLEXITY",
        "TOGETHER",
        "ZAI",
        "META",
        "OPENROUTER",
        "TYPESAFE",
    ]
    model_name: str
    template: Union[PromptChatTemplate, PromptStringTemplate]
    template_type: Literal["STR", "CHAT"]
    template_format: Literal["MUSTACHE", "F_STRING", "NONE"]
    invocation_parameters: Union[
        PromptOpenAIInvocationParameters,
        PromptAzureOpenAIInvocationParameters,
        PromptAnthropicInvocationParameters,
        PromptGoogleInvocationParameters,
        PromptDeepSeekInvocationParameters,
        PromptXAIInvocationParameters,
        PromptOllamaInvocationParameters,
        PromptAwsInvocationParameters,
        PromptCerebrasInvocationParameters,
        PromptFireworksInvocationParameters,
        PromptGroqInvocationParameters,
        PromptMoonshotInvocationParameters,
        PromptPerplexityInvocationParameters,
        PromptTogetherInvocationParameters,
        PromptZAIInvocationParameters,
        PromptMetaInvocationParameters,
    ]
    description: NotRequired[str]
    metadata: NotRequired[Mapping[str, Any]]
    tools: NotRequired[PromptTools]
    response_format: NotRequired[PromptResponseFormatJSONSchema]
    custom_provider_id: NotRequired[str]


class PromptVersion(PromptVersionData):
    id: str
    created_at: str
    prompt_id: NotRequired[str]
    prompt_name: NotRequired[str]
    version_number: NotRequired[int]
    tag_names: NotRequired[Sequence[str]]


class PromptVersionEventData(TypedDict):
    prompt_version: PromptVersion
    prompt: NamedParentReference


class SubmitAgentSessionToolApprovalsResponseBody(TypedDict):
    data: PhoenixUIMessage


class SubmitAgentSessionToolOutputsResponseBody(TypedDict):
    data: PhoenixUIMessage


class ChatRequestBody(TypedDict):
    headless: bool
    model: Union[CustomProviderModelSelection, BuiltInProviderModelSelection]
    id: str
    contexts: NotRequired[
        Sequence[
            Union[
                AppContext,
                ProjectUIContext,
                TraceUIContext,
                SessionUIContext,
                PromptUIContext,
                PromptVersionUIContext,
                SpanUIContext,
                PlaygroundUIContext,
                CodeEvaluatorUIContext,
                LlmEvaluatorUIContext,
                DatasetUIContext,
                GraphQLContext,
                WebAccessContext,
                SubagentsContext,
            ]
        ]
    ]
    editPermission: NotRequired[Literal["manual", "bypass"]]
    requestedSkills: NotRequired[Sequence[str]]
    trigger: NotRequired[Literal["submit-message"]]
    message: NotRequired[PhoenixUIMessage]
    toolOutputs: NotRequired[
        Sequence[
            Union[
                PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputAvailablePart,
                PhoenixDbTypesDataStreamProtocolRequestTypesToolOutputErrorPart,
                PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputAvailablePart,
                PhoenixDbTypesDataStreamProtocolRequestTypesDynamicToolOutputErrorPart,
            ]
        ]
    ]
    toolApprovals: NotRequired[Sequence[ToolApproval]]
    lastMessageId: NotRequired[str]
    credentials: NotRequired[Sequence[ChatRequestCredential]]
    recordLocalTraces: NotRequired[bool]
    exportRemoteTraces: NotRequired[bool]
    instrumentUserId: NotRequired[bool]


class CompactAgentSessionResponseBody(TypedDict):
    data: PhoenixUIMessage


class CreatePromptRequestBody(TypedDict):
    prompt: PromptData
    version: PromptVersionData
    tags: NotRequired[Sequence[PromptVersionTagData]]


class CreatePromptResponseBody(TypedDict):
    data: PromptVersion


class CreatePromptVersionRequestBody(TypedDict):
    version: PromptVersionData
    tags: NotRequired[Sequence[PromptVersionTagData]]


class CreatePromptVersionResponseBody(TypedDict):
    data: PromptVersion


class EvaluatorEvent(TypedDict):
    id: str
    type: Literal["evaluator.created", "evaluator.updated", "evaluator.deleted"]
    resource_type: Literal["evaluator"]
    action: Literal["created", "updated", "deleted"]
    timestamp: str
    data: EvaluatorEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class GetPromptResponseBody(TypedDict):
    data: PromptVersion


class GetPromptVersionsResponseBody(TypedDict):
    data: Sequence[PromptVersion]
    next_cursor: Optional[str]


class ListAgentSessionMessagesResponseBody(TypedDict):
    data: Sequence[PhoenixUIMessage]
    next_cursor: Optional[str]


class PromptVersionEvent(TypedDict):
    type: Literal["prompt_version.created"]
    id: str
    resource_type: Literal["prompt_version"]
    action: Literal["created"]
    timestamp: str
    data: PromptVersionEventData
    actor: NotRequired[Union[UserActor, SystemApiKeyActor, SystemActor]]


class OtlpAnyValue(TypedDict):
    array_value: NotRequired[OtlpArrayValue]
    bool_value: NotRequired[bool]
    bytes_value: NotRequired[str]
    double_value: NotRequired[Union[float, str, Literal["Infinity", "-Infinity", "NaN"]]]
    int_value: NotRequired[Union[int, str]]
    kvlist_value: NotRequired[None]
    string_value: NotRequired[str]


class OtlpArrayValue(TypedDict):
    values: NotRequired[Sequence[OtlpAnyValue]]


class OtlpEvent(TypedDict):
    attributes: NotRequired[Sequence[OtlpKeyValue]]
    dropped_attributes_count: NotRequired[int]
    name: NotRequired[str]
    time_unix_nano: NotRequired[Union[int, str]]


class OtlpKeyValue(TypedDict):
    key: NotRequired[str]
    value: NotRequired[OtlpAnyValue]


class OtlpSpan(TypedDict):
    attributes: NotRequired[Sequence[OtlpKeyValue]]
    dropped_attributes_count: NotRequired[int]
    dropped_events_count: NotRequired[int]
    dropped_links_count: NotRequired[int]
    end_time_unix_nano: NotRequired[Union[int, str]]
    events: NotRequired[Sequence[OtlpEvent]]
    flags: NotRequired[int]
    kind: NotRequired[
        Union[
            int,
            Literal[
                "SPAN_KIND_UNSPECIFIED",
                "SPAN_KIND_INTERNAL",
                "SPAN_KIND_SERVER",
                "SPAN_KIND_CLIENT",
                "SPAN_KIND_PRODUCER",
                "SPAN_KIND_CONSUMER",
            ],
        ]
    ]
    links: NotRequired[None]
    name: NotRequired[str]
    parent_span_id: NotRequired[str]
    span_id: NotRequired[str]
    start_time_unix_nano: NotRequired[Union[int, str]]
    status: NotRequired[OtlpStatus]
    trace_id: NotRequired[str]
    trace_state: NotRequired[str]


class OtlpSpansResponseBody(TypedDict):
    data: Sequence[OtlpSpan]
    next_cursor: Optional[str]
