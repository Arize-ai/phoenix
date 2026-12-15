"""Payloads of the events Phoenix sends when a resource changes.

Each payload wraps the resource in the same model its REST API returns, so a receiver can
parse an event with the types it already uses for the REST API. The payloads do not depend
on how an event is delivered.
"""

from typing import Literal

from pydantic import Field

from phoenix.server.api.events.event_types import EventType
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
from phoenix.server.api.routers.v1.users import User


class EventEnvelope(V1RoutesBaseModel):
    id: str = Field(
        description=(
            "The unique ID of the event. Every delivery of the same event has the same ID, "
            "so receivers can discard duplicates."
        )
    )
    timestamp: IsoDatetime = Field(description="The time the change occurred.")


class ProjectEvent(EventEnvelope):
    """A project was created, updated, or deleted."""

    type: Literal[
        EventType.PROJECT_CREATED,
        EventType.PROJECT_UPDATED,
        EventType.PROJECT_DELETED,
    ]
    data: Project


class DatasetEvent(EventEnvelope):
    """A dataset was created, updated, or deleted."""

    type: Literal[
        EventType.DATASET_CREATED,
        EventType.DATASET_UPDATED,
        EventType.DATASET_DELETED,
    ]
    data: Dataset


class DatasetVersionEvent(EventEnvelope):
    """A dataset version was created because examples were added, changed, or removed."""

    type: Literal[EventType.DATASET_VERSION_CREATED]
    data: DatasetVersion


class ExperimentEvent(EventEnvelope):
    """An experiment was created, updated, or deleted."""

    type: Literal[
        EventType.EXPERIMENT_CREATED,
        EventType.EXPERIMENT_UPDATED,
        EventType.EXPERIMENT_DELETED,
    ]
    data: Experiment


class PromptEvent(EventEnvelope):
    """A prompt was created, updated, or deleted."""

    type: Literal[
        EventType.PROMPT_CREATED,
        EventType.PROMPT_UPDATED,
        EventType.PROMPT_DELETED,
    ]
    data: Prompt


class PromptVersionEvent(EventEnvelope):
    """A prompt version was created."""

    type: Literal[EventType.PROMPT_VERSION_CREATED]
    data: PromptVersion


class PromptVersionTagEvent(EventEnvelope):
    """A prompt version tag was created, moved to another version, or deleted."""

    type: Literal[
        EventType.PROMPT_VERSION_TAG_CREATED,
        EventType.PROMPT_VERSION_TAG_UPDATED,
        EventType.PROMPT_VERSION_TAG_DELETED,
    ]
    data: PromptVersionTag


class DecisionEvent(EventEnvelope):
    """A decision was created, updated, or deleted."""

    type: Literal[
        EventType.DECISION_CREATED,
        EventType.DECISION_UPDATED,
        EventType.DECISION_DELETED,
    ]
    data: Decision


class DecisionVersionEvent(EventEnvelope):
    """A decision version was created."""

    type: Literal[EventType.DECISION_VERSION_CREATED]
    data: DecisionVersion


class DecisionVersionTagEvent(EventEnvelope):
    """A decision version tag was created, moved to another version, or deleted."""

    type: Literal[
        EventType.DECISION_VERSION_TAG_CREATED,
        EventType.DECISION_VERSION_TAG_UPDATED,
        EventType.DECISION_VERSION_TAG_DELETED,
    ]
    data: DecisionVersionTag


class EvaluatorEvent(EventEnvelope):
    """An evaluator was created, updated, or deleted."""

    type: Literal[
        EventType.EVALUATOR_CREATED,
        EventType.EVALUATOR_UPDATED,
        EventType.EVALUATOR_DELETED,
    ]
    data: EvaluatorDefinition


class ProjectEvaluatorEvent(EventEnvelope):
    """A project evaluator was created, updated, or deleted."""

    type: Literal[
        EventType.PROJECT_EVALUATOR_CREATED,
        EventType.PROJECT_EVALUATOR_UPDATED,
        EventType.PROJECT_EVALUATOR_DELETED,
    ]
    data: ProjectEvaluator


class DatasetEvaluatorEvent(EventEnvelope):
    """A dataset evaluator was created, updated, or deleted."""

    type: Literal[
        EventType.DATASET_EVALUATOR_CREATED,
        EventType.DATASET_EVALUATOR_UPDATED,
        EventType.DATASET_EVALUATOR_DELETED,
    ]
    data: DatasetEvaluator


class AnnotationConfigEvent(EventEnvelope):
    """An annotation config was created, updated, or deleted."""

    type: Literal[
        EventType.ANNOTATION_CONFIG_CREATED,
        EventType.ANNOTATION_CONFIG_UPDATED,
        EventType.ANNOTATION_CONFIG_DELETED,
    ]
    data: AnnotationConfig


class UserEvent(EventEnvelope):
    """A user was created, updated, or deleted."""

    type: Literal[
        EventType.USER_CREATED,
        EventType.USER_UPDATED,
        EventType.USER_DELETED,
    ]
    data: User


class UserApiKeyEvent(EventEnvelope):
    """A user API key was created or deleted. The payload never contains the key itself."""

    type: Literal[
        EventType.USER_API_KEY_CREATED,
        EventType.USER_API_KEY_DELETED,
    ]
    data: UserApiKey


class SystemApiKeyEvent(EventEnvelope):
    """A system API key was created or deleted. The payload never contains the key itself."""

    type: Literal[
        EventType.SYSTEM_API_KEY_CREATED,
        EventType.SYSTEM_API_KEY_DELETED,
    ]
    data: ApiKey


class CustomModelProviderEvent(EventEnvelope):
    """A custom model provider was created, updated, or deleted.

    The payload never contains the provider's credentials.
    """

    type: Literal[
        EventType.CUSTOM_MODEL_PROVIDER_CREATED,
        EventType.CUSTOM_MODEL_PROVIDER_UPDATED,
        EventType.CUSTOM_MODEL_PROVIDER_DELETED,
    ]
    data: CustomModelProvider


class SandboxConfigEvent(EventEnvelope):
    """A sandbox config was created, updated, or deleted."""

    type: Literal[
        EventType.SANDBOX_CONFIG_CREATED,
        EventType.SANDBOX_CONFIG_UPDATED,
        EventType.SANDBOX_CONFIG_DELETED,
    ]
    data: SandboxConfig


EVENT_PAYLOAD_MODELS: tuple[type[EventEnvelope], ...] = (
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
)
