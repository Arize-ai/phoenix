"""Payloads of the events Phoenix sends when a resource changes.

Facts about an event sit at the top level of its payload. The resources sit in `data`: the
object that changed, under a key named after its resource and in the same model its REST API
returns, and its parents beside it as references. A receiver reads the object as
`payload["data"][payload["resource_type"]]`. The payloads do not depend on how an event is
delivered.
"""

from typing import Annotated, Any, Literal, Union

from pydantic import ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema
from typing_extensions import Self

from phoenix.server.api.events.event_types import EventAction, EventResource, EventType
from phoenix.server.api.routers.v1.annotation_config_models import AnnotationConfig
from phoenix.server.api.routers.v1.api_keys import ApiKey, UserApiKey
from phoenix.server.api.routers.v1.custom_model_providers import CustomModelProvider
from phoenix.server.api.routers.v1.dataset_evaluators import DatasetEvaluator
from phoenix.server.api.routers.v1.datasets import Dataset, DatasetVersion
from phoenix.server.api.routers.v1.decision_models import (
    Decision,
    DecisionVersion,
    DecisionVersionTag,
)
from phoenix.server.api.routers.v1.evaluators import EvaluatorDefinition
from phoenix.server.api.routers.v1.experiments import Experiment
from phoenix.server.api.routers.v1.models import IsoDatetime, V1RoutesBaseModel
from phoenix.server.api.routers.v1.project_evaluators import ProjectEvaluator
from phoenix.server.api.routers.v1.projects import Project
from phoenix.server.api.routers.v1.prompt_models import Prompt, PromptVersion, PromptVersionTag
from phoenix.server.api.routers.v1.sandbox_configs import SandboxConfig
from phoenix.server.api.routers.v1.users import DbUser, LDAPUser, OAuth2User, UserData


class UserActor(V1RoutesBaseModel):
    """A user made the change, in the UI or with one of their API keys."""

    type: Literal["user"]
    id: str = Field(description="The GlobalID of the user.")
    username: str = Field(description="The user's username when the change was made.")


class SystemApiKeyActor(V1RoutesBaseModel):
    """A request authenticated with a system API key made the change."""

    type: Literal["system_api_key"]
    id: str = Field(description="The GlobalID of the system API key.")
    name: str = Field(description="The key's name when the change was made.")


class SystemActor(V1RoutesBaseModel):
    """Phoenix made the change on its own, such as in a retention job."""

    type: Literal["system"]


Actor = Annotated[
    Union[UserActor, SystemApiKeyActor, SystemActor],
    Field(discriminator="type"),
]


class ParentReference(V1RoutesBaseModel):
    """A resource the object belongs to, by ID. Used for versions, which have no name."""

    id: str = Field(description="The GlobalID of the resource.")


class NamedParentReference(V1RoutesBaseModel):
    """A resource the object belongs to, by ID and name."""

    id: str = Field(description="The GlobalID of the resource.")
    name: str = Field(description="The resource's name when the event was built.")


def _remove_default(json_schema: dict[str, Any]) -> None:
    json_schema.pop("default", None)


class Event(V1RoutesBaseModel):
    """The fields every event payload has. Each payload model narrows `type`, `resource_type`
    and `action` to its own values and adds `data`."""

    id: str = Field(
        description=(
            "The unique ID of the event. Every delivery of the same event has the same ID, "
            "so receivers can discard duplicates."
        )
    )
    type: EventType
    resource_type: EventResource
    action: EventAction
    timestamp: IsoDatetime = Field(description="The time the change occurred.")
    # SkipJsonSchema and _remove_default make the field optional in the schema without
    # making it nullable.
    actor: Union[Actor, SkipJsonSchema[None]] = Field(
        default=None,
        exclude_if=lambda actor: actor is None,
        json_schema_extra=_remove_default,
        description="Who made the change. Omitted when authentication is disabled.",
    )

    @model_validator(mode="after")
    def _check_type_is_resource_type_and_action(self) -> Self:
        if self.type.value != f"{self.resource_type.value}.{self.action.value}":
            raise ValueError(
                f"type {self.type.value!r} must be resource_type {self.resource_type.value!r} "
                f"and action {self.action.value!r} joined by a dot"
            )
        return self

    # The REST models in `data` leave optional fields UNDEFINED, which only serialize when
    # unset fields are excluded, as the REST routes do with `response_model_exclude_unset`.
    def model_dump(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("exclude_unset", True)
        return super().model_dump(*args, **kwargs)

    def model_dump_json(self, *args: Any, **kwargs: Any) -> str:
        kwargs.setdefault("exclude_unset", True)
        return super().model_dump_json(*args, **kwargs)


class ProjectEventData(V1RoutesBaseModel):
    project: Project


class ProjectEvent(Event):
    """A project was created, updated, or deleted."""

    type: Literal[
        EventType.PROJECT_CREATED,
        EventType.PROJECT_UPDATED,
        EventType.PROJECT_DELETED,
    ]
    resource_type: Literal[EventResource.PROJECT]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: ProjectEventData


class DatasetEventData(V1RoutesBaseModel):
    dataset: Dataset


class DatasetEvent(Event):
    """A dataset was created, updated, or deleted."""

    type: Literal[
        EventType.DATASET_CREATED,
        EventType.DATASET_UPDATED,
        EventType.DATASET_DELETED,
    ]
    resource_type: Literal[EventResource.DATASET]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: DatasetEventData


class DatasetVersionEventData(V1RoutesBaseModel):
    dataset_version: DatasetVersion
    dataset: NamedParentReference


class DatasetVersionEvent(Event):
    """A dataset version was created because examples were added, changed, or removed."""

    type: Literal[EventType.DATASET_VERSION_CREATED]
    resource_type: Literal[EventResource.DATASET_VERSION]
    action: Literal[EventAction.CREATED]
    data: DatasetVersionEventData


class ExperimentEventData(V1RoutesBaseModel):
    experiment: Experiment
    dataset: NamedParentReference


class ExperimentEvent(Event):
    """An experiment was created, updated, or deleted."""

    type: Literal[
        EventType.EXPERIMENT_CREATED,
        EventType.EXPERIMENT_UPDATED,
        EventType.EXPERIMENT_DELETED,
    ]
    resource_type: Literal[EventResource.EXPERIMENT]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: ExperimentEventData


class PromptEventData(V1RoutesBaseModel):
    prompt: Prompt


class PromptEvent(Event):
    """A prompt was created, updated, or deleted."""

    type: Literal[
        EventType.PROMPT_CREATED,
        EventType.PROMPT_UPDATED,
        EventType.PROMPT_DELETED,
    ]
    resource_type: Literal[EventResource.PROMPT]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: PromptEventData


class PromptVersionEventData(V1RoutesBaseModel):
    prompt_version: PromptVersion
    prompt: NamedParentReference


class PromptVersionEvent(Event):
    """A prompt version was created."""

    type: Literal[EventType.PROMPT_VERSION_CREATED]
    resource_type: Literal[EventResource.PROMPT_VERSION]
    action: Literal[EventAction.CREATED]
    data: PromptVersionEventData


class PromptVersionTagEventData(V1RoutesBaseModel):
    prompt_version_tag: PromptVersionTag
    prompt_version: ParentReference
    prompt: NamedParentReference


class PromptVersionTagEvent(Event):
    """A prompt version tag was created, moved to another version, or deleted."""

    type: Literal[
        EventType.PROMPT_VERSION_TAG_CREATED,
        EventType.PROMPT_VERSION_TAG_UPDATED,
        EventType.PROMPT_VERSION_TAG_DELETED,
    ]
    resource_type: Literal[EventResource.PROMPT_VERSION_TAG]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: PromptVersionTagEventData


class DecisionEventData(V1RoutesBaseModel):
    decision: Decision


class DecisionEvent(Event):
    """A decision was created, updated, or deleted."""

    type: Literal[
        EventType.DECISION_CREATED,
        EventType.DECISION_UPDATED,
        EventType.DECISION_DELETED,
    ]
    resource_type: Literal[EventResource.DECISION]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: DecisionEventData


class DecisionVersionEventData(V1RoutesBaseModel):
    decision_version: DecisionVersion
    decision: NamedParentReference


class DecisionVersionEvent(Event):
    """A decision version was created."""

    type: Literal[EventType.DECISION_VERSION_CREATED]
    resource_type: Literal[EventResource.DECISION_VERSION]
    action: Literal[EventAction.CREATED]
    data: DecisionVersionEventData


class DecisionVersionTagEventData(V1RoutesBaseModel):
    decision_version_tag: DecisionVersionTag
    decision_version: ParentReference
    decision: NamedParentReference


class DecisionVersionTagEvent(Event):
    """A decision version tag was created, moved to another version, or deleted."""

    type: Literal[
        EventType.DECISION_VERSION_TAG_CREATED,
        EventType.DECISION_VERSION_TAG_UPDATED,
        EventType.DECISION_VERSION_TAG_DELETED,
    ]
    resource_type: Literal[EventResource.DECISION_VERSION_TAG]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: DecisionVersionTagEventData


class EvaluatorEventData(V1RoutesBaseModel):
    evaluator: EvaluatorDefinition


class EvaluatorEvent(Event):
    """An evaluator was created, updated, or deleted."""

    type: Literal[
        EventType.EVALUATOR_CREATED,
        EventType.EVALUATOR_UPDATED,
        EventType.EVALUATOR_DELETED,
    ]
    resource_type: Literal[EventResource.EVALUATOR]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: EvaluatorEventData


class ProjectEvaluatorEventData(V1RoutesBaseModel):
    project_evaluator: ProjectEvaluator
    project: NamedParentReference
    evaluator: NamedParentReference


class ProjectEvaluatorEvent(Event):
    """A project evaluator was created, updated, or deleted."""

    type: Literal[
        EventType.PROJECT_EVALUATOR_CREATED,
        EventType.PROJECT_EVALUATOR_UPDATED,
        EventType.PROJECT_EVALUATOR_DELETED,
    ]
    resource_type: Literal[EventResource.PROJECT_EVALUATOR]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: ProjectEvaluatorEventData


class DatasetEvaluatorEventData(V1RoutesBaseModel):
    dataset_evaluator: DatasetEvaluator
    dataset: NamedParentReference
    evaluator: NamedParentReference


class DatasetEvaluatorEvent(Event):
    """A dataset evaluator was created, updated, or deleted."""

    type: Literal[
        EventType.DATASET_EVALUATOR_CREATED,
        EventType.DATASET_EVALUATOR_UPDATED,
        EventType.DATASET_EVALUATOR_DELETED,
    ]
    resource_type: Literal[EventResource.DATASET_EVALUATOR]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: DatasetEvaluatorEventData


class AnnotationConfigEventData(V1RoutesBaseModel):
    annotation_config: AnnotationConfig


class AnnotationConfigEvent(Event):
    """An annotation config was created, updated, or deleted."""

    type: Literal[
        EventType.ANNOTATION_CONFIG_CREATED,
        EventType.ANNOTATION_CONFIG_UPDATED,
        EventType.ANNOTATION_CONFIG_DELETED,
    ]
    resource_type: Literal[EventResource.ANNOTATION_CONFIG]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: AnnotationConfigEventData


class LocalUserWithoutPassword(UserData, DbUser):
    """The REST `LocalUser` without its `password` field, so that no event can carry one.

    Builds from a REST `LocalUser`, ignoring its password.
    """

    model_config = ConfigDict(from_attributes=True)

    auth_method: Literal["LOCAL"]
    password_needs_reset: bool


EventUser = Annotated[
    Union[LocalUserWithoutPassword, OAuth2User, LDAPUser],
    Field(discriminator="auth_method"),
]


class UserEventData(V1RoutesBaseModel):
    user: EventUser


class UserEvent(Event):
    """A user was created, updated, or deleted."""

    type: Literal[
        EventType.USER_CREATED,
        EventType.USER_UPDATED,
        EventType.USER_DELETED,
    ]
    resource_type: Literal[EventResource.USER]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: UserEventData


class UserApiKeyEventData(V1RoutesBaseModel):
    user_api_key: UserApiKey


class UserApiKeyEvent(Event):
    """A user API key was created or deleted. The payload never contains the key itself."""

    type: Literal[
        EventType.USER_API_KEY_CREATED,
        EventType.USER_API_KEY_DELETED,
    ]
    resource_type: Literal[EventResource.USER_API_KEY]
    action: Literal[
        EventAction.CREATED,
        EventAction.DELETED,
    ]
    data: UserApiKeyEventData


class SystemApiKeyEventData(V1RoutesBaseModel):
    system_api_key: ApiKey


class SystemApiKeyEvent(Event):
    """A system API key was created or deleted. The payload never contains the key itself."""

    type: Literal[
        EventType.SYSTEM_API_KEY_CREATED,
        EventType.SYSTEM_API_KEY_DELETED,
    ]
    resource_type: Literal[EventResource.SYSTEM_API_KEY]
    action: Literal[
        EventAction.CREATED,
        EventAction.DELETED,
    ]
    data: SystemApiKeyEventData


class CustomModelProviderEventData(V1RoutesBaseModel):
    custom_model_provider: CustomModelProvider


class CustomModelProviderEvent(Event):
    """A custom model provider was created, updated, or deleted.

    The payload never contains the provider's credentials."""

    type: Literal[
        EventType.CUSTOM_MODEL_PROVIDER_CREATED,
        EventType.CUSTOM_MODEL_PROVIDER_UPDATED,
        EventType.CUSTOM_MODEL_PROVIDER_DELETED,
    ]
    resource_type: Literal[EventResource.CUSTOM_MODEL_PROVIDER]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: CustomModelProviderEventData


class SandboxConfigEventData(V1RoutesBaseModel):
    sandbox_config: SandboxConfig


class SandboxConfigEvent(Event):
    """A sandbox config was created, updated, or deleted."""

    type: Literal[
        EventType.SANDBOX_CONFIG_CREATED,
        EventType.SANDBOX_CONFIG_UPDATED,
        EventType.SANDBOX_CONFIG_DELETED,
    ]
    resource_type: Literal[EventResource.SANDBOX_CONFIG]
    action: Literal[
        EventAction.CREATED,
        EventAction.UPDATED,
        EventAction.DELETED,
    ]
    data: SandboxConfigEventData


class WebhookTestEventData(V1RoutesBaseModel):
    """Empty: a test event carries no resource."""


class WebhookTestEvent(Event):
    """A test event, sent to check that a receiver verifies signatures."""

    type: Literal[EventType.WEBHOOK_TEST]
    resource_type: Literal[EventResource.WEBHOOK]
    action: Literal[EventAction.TEST]
    data: WebhookTestEventData


EVENT_PAYLOAD_MODELS: tuple[type[Event], ...] = (
    ProjectEvent,
    DatasetEvent,
    DatasetVersionEvent,
    ExperimentEvent,
    PromptEvent,
    PromptVersionEvent,
    PromptVersionTagEvent,
    DecisionEvent,
    DecisionVersionEvent,
    DecisionVersionTagEvent,
    EvaluatorEvent,
    ProjectEvaluatorEvent,
    DatasetEvaluatorEvent,
    AnnotationConfigEvent,
    UserEvent,
    UserApiKeyEvent,
    SystemApiKeyEvent,
    CustomModelProviderEvent,
    SandboxConfigEvent,
    WebhookTestEvent,
)
