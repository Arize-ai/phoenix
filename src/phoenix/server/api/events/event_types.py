"""The types of events Phoenix emits when a resource changes."""

from enum import StrEnum


class EventResource(StrEnum):
    PROJECT = "project"
    DATASET = "dataset"
    DATASET_VERSION = "dataset_version"
    EXPERIMENT = "experiment"
    PROMPT = "prompt"
    PROMPT_VERSION = "prompt_version"
    PROMPT_VERSION_TAG = "prompt_version_tag"
    DECISION = "decision"
    DECISION_VERSION = "decision_version"
    DECISION_VERSION_TAG = "decision_version_tag"
    EVALUATOR = "evaluator"
    PROJECT_EVALUATOR = "project_evaluator"
    DATASET_EVALUATOR = "dataset_evaluator"
    ANNOTATION_CONFIG = "annotation_config"
    USER = "user"
    USER_API_KEY = "user_api_key"
    SYSTEM_API_KEY = "system_api_key"
    CUSTOM_MODEL_PROVIDER = "custom_model_provider"
    SANDBOX_CONFIG = "sandbox_config"
    WEBHOOK = "webhook"


class EventAction(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    DELETED = "deleted"
    TEST = "test"


class EventType(StrEnum):
    """An event type, written as ``{resource}.{action}``."""

    PROJECT_CREATED = "project.created"
    PROJECT_UPDATED = "project.updated"
    PROJECT_DELETED = "project.deleted"
    DATASET_CREATED = "dataset.created"
    DATASET_UPDATED = "dataset.updated"
    DATASET_DELETED = "dataset.deleted"
    DATASET_VERSION_CREATED = "dataset_version.created"
    EXPERIMENT_CREATED = "experiment.created"
    EXPERIMENT_UPDATED = "experiment.updated"
    EXPERIMENT_DELETED = "experiment.deleted"
    PROMPT_CREATED = "prompt.created"
    PROMPT_UPDATED = "prompt.updated"
    PROMPT_DELETED = "prompt.deleted"
    PROMPT_VERSION_CREATED = "prompt_version.created"
    PROMPT_VERSION_TAG_CREATED = "prompt_version_tag.created"
    PROMPT_VERSION_TAG_UPDATED = "prompt_version_tag.updated"
    PROMPT_VERSION_TAG_DELETED = "prompt_version_tag.deleted"
    DECISION_CREATED = "decision.created"
    DECISION_UPDATED = "decision.updated"
    DECISION_DELETED = "decision.deleted"
    DECISION_VERSION_CREATED = "decision_version.created"
    DECISION_VERSION_TAG_CREATED = "decision_version_tag.created"
    DECISION_VERSION_TAG_UPDATED = "decision_version_tag.updated"
    DECISION_VERSION_TAG_DELETED = "decision_version_tag.deleted"
    EVALUATOR_CREATED = "evaluator.created"
    EVALUATOR_UPDATED = "evaluator.updated"
    EVALUATOR_DELETED = "evaluator.deleted"
    PROJECT_EVALUATOR_CREATED = "project_evaluator.created"
    PROJECT_EVALUATOR_UPDATED = "project_evaluator.updated"
    PROJECT_EVALUATOR_DELETED = "project_evaluator.deleted"
    DATASET_EVALUATOR_CREATED = "dataset_evaluator.created"
    DATASET_EVALUATOR_UPDATED = "dataset_evaluator.updated"
    DATASET_EVALUATOR_DELETED = "dataset_evaluator.deleted"
    ANNOTATION_CONFIG_CREATED = "annotation_config.created"
    ANNOTATION_CONFIG_UPDATED = "annotation_config.updated"
    ANNOTATION_CONFIG_DELETED = "annotation_config.deleted"
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DELETED = "user.deleted"
    USER_API_KEY_CREATED = "user_api_key.created"
    USER_API_KEY_DELETED = "user_api_key.deleted"
    SYSTEM_API_KEY_CREATED = "system_api_key.created"
    SYSTEM_API_KEY_DELETED = "system_api_key.deleted"
    CUSTOM_MODEL_PROVIDER_CREATED = "custom_model_provider.created"
    CUSTOM_MODEL_PROVIDER_UPDATED = "custom_model_provider.updated"
    CUSTOM_MODEL_PROVIDER_DELETED = "custom_model_provider.deleted"
    SANDBOX_CONFIG_CREATED = "sandbox_config.created"
    SANDBOX_CONFIG_UPDATED = "sandbox_config.updated"
    SANDBOX_CONFIG_DELETED = "sandbox_config.deleted"
    WEBHOOK_TEST = "webhook.test"

    @property
    def resource(self) -> EventResource:
        """Return the resource that changed. Raises `ValueError` for an unknown resource."""
        resource, _ = self.value.split(".")
        return EventResource(resource)

    @property
    def action(self) -> EventAction:
        """Return the change that happened. Raises `ValueError` for an unknown action."""
        _, action = self.value.split(".")
        return EventAction(action)
