"""Payloads of the events Phoenix sends when a resource changes.

Each payload wraps the resource in the same model its REST API returns, so a receiver can
parse an event with the types it already uses for the REST API. The payloads do not depend
on how an event is delivered.
"""

from typing import Literal

from pydantic import Field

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

    type: Literal["project.created", "project.updated", "project.deleted"]
    data: Project


class DatasetEvent(EventEnvelope):
    """A dataset was created, updated, or deleted."""

    type: Literal["dataset.created", "dataset.updated", "dataset.deleted"]
    data: Dataset


class DatasetVersionEvent(EventEnvelope):
    """A dataset version was created because examples were added, changed, or removed."""

    type: Literal["dataset_version.created"]
    data: DatasetVersion


class ExperimentEvent(EventEnvelope):
    """An experiment was created, updated, or deleted."""

    type: Literal["experiment.created", "experiment.updated", "experiment.deleted"]
    data: Experiment


class PromptEvent(EventEnvelope):
    """A prompt was created, updated, or deleted."""

    type: Literal["prompt.created", "prompt.updated", "prompt.deleted"]
    data: Prompt


class PromptVersionEvent(EventEnvelope):
    """A prompt version was created."""

    type: Literal["prompt_version.created"]
    data: PromptVersion


class PromptVersionTagEvent(EventEnvelope):
    """A prompt version tag was created, moved to another version, or deleted."""

    type: Literal[
        "prompt_version_tag.created",
        "prompt_version_tag.updated",
        "prompt_version_tag.deleted",
    ]
    data: PromptVersionTag


class DecisionEvent(EventEnvelope):
    """A decision was created, updated, or deleted."""

    type: Literal["decision.created", "decision.updated", "decision.deleted"]
    data: Decision


class DecisionVersionEvent(EventEnvelope):
    """A decision version was created."""

    type: Literal["decision_version.created"]
    data: DecisionVersion


class DecisionVersionTagEvent(EventEnvelope):
    """A decision version tag was created, moved to another version, or deleted."""

    type: Literal[
        "decision_version_tag.created",
        "decision_version_tag.updated",
        "decision_version_tag.deleted",
    ]
    data: DecisionVersionTag


class EvaluatorEvent(EventEnvelope):
    """An evaluator was created, updated, or deleted."""

    type: Literal["evaluator.created", "evaluator.updated", "evaluator.deleted"]
    data: EvaluatorDefinition


class ProjectEvaluatorEvent(EventEnvelope):
    """A project evaluator was created, updated, or deleted."""

    type: Literal[
        "project_evaluator.created",
        "project_evaluator.updated",
        "project_evaluator.deleted",
    ]
    data: ProjectEvaluator


class DatasetEvaluatorEvent(EventEnvelope):
    """A dataset evaluator was created, updated, or deleted."""

    type: Literal[
        "dataset_evaluator.created",
        "dataset_evaluator.updated",
        "dataset_evaluator.deleted",
    ]
    data: DatasetEvaluator


class AnnotationConfigEvent(EventEnvelope):
    """An annotation config was created, updated, or deleted."""

    type: Literal[
        "annotation_config.created",
        "annotation_config.updated",
        "annotation_config.deleted",
    ]
    data: AnnotationConfig


class UserEvent(EventEnvelope):
    """A user was created, updated, or deleted."""

    type: Literal["user.created", "user.updated", "user.deleted"]
    data: User


class UserApiKeyEvent(EventEnvelope):
    """A user API key was created or deleted. The payload never contains the key itself."""

    type: Literal["user_api_key.created", "user_api_key.deleted"]
    data: UserApiKey


class SystemApiKeyEvent(EventEnvelope):
    """A system API key was created or deleted. The payload never contains the key itself."""

    type: Literal["system_api_key.created", "system_api_key.deleted"]
    data: ApiKey


class CustomModelProviderEvent(EventEnvelope):
    """A custom model provider was created, updated, or deleted.

    The payload never contains the provider's credentials.
    """

    type: Literal[
        "custom_model_provider.created",
        "custom_model_provider.updated",
        "custom_model_provider.deleted",
    ]
    data: CustomModelProvider


class SandboxConfigEvent(EventEnvelope):
    """A sandbox config was created, updated, or deleted."""

    type: Literal[
        "sandbox_config.created",
        "sandbox_config.updated",
        "sandbox_config.deleted",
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
