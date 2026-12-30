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
    DESTINATION = "destination"


class EventAction(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    DELETED = "deleted"
    TEST = "test"


class EventType(StrEnum):
    """An event type, written as ``{resource}.{action}``."""

    PROJECT_CREATED = f"{EventResource.PROJECT}.{EventAction.CREATED}"
    PROJECT_UPDATED = f"{EventResource.PROJECT}.{EventAction.UPDATED}"
    PROJECT_DELETED = f"{EventResource.PROJECT}.{EventAction.DELETED}"
    DATASET_CREATED = f"{EventResource.DATASET}.{EventAction.CREATED}"
    DATASET_UPDATED = f"{EventResource.DATASET}.{EventAction.UPDATED}"
    DATASET_DELETED = f"{EventResource.DATASET}.{EventAction.DELETED}"
    DATASET_VERSION_CREATED = f"{EventResource.DATASET_VERSION}.{EventAction.CREATED}"
    EXPERIMENT_CREATED = f"{EventResource.EXPERIMENT}.{EventAction.CREATED}"
    EXPERIMENT_UPDATED = f"{EventResource.EXPERIMENT}.{EventAction.UPDATED}"
    EXPERIMENT_DELETED = f"{EventResource.EXPERIMENT}.{EventAction.DELETED}"
    PROMPT_CREATED = f"{EventResource.PROMPT}.{EventAction.CREATED}"
    PROMPT_UPDATED = f"{EventResource.PROMPT}.{EventAction.UPDATED}"
    PROMPT_DELETED = f"{EventResource.PROMPT}.{EventAction.DELETED}"
    PROMPT_VERSION_CREATED = f"{EventResource.PROMPT_VERSION}.{EventAction.CREATED}"
    PROMPT_VERSION_TAG_CREATED = f"{EventResource.PROMPT_VERSION_TAG}.{EventAction.CREATED}"
    PROMPT_VERSION_TAG_UPDATED = f"{EventResource.PROMPT_VERSION_TAG}.{EventAction.UPDATED}"
    PROMPT_VERSION_TAG_DELETED = f"{EventResource.PROMPT_VERSION_TAG}.{EventAction.DELETED}"
    DECISION_CREATED = f"{EventResource.DECISION}.{EventAction.CREATED}"
    DECISION_UPDATED = f"{EventResource.DECISION}.{EventAction.UPDATED}"
    DECISION_DELETED = f"{EventResource.DECISION}.{EventAction.DELETED}"
    DECISION_VERSION_CREATED = f"{EventResource.DECISION_VERSION}.{EventAction.CREATED}"
    DECISION_VERSION_TAG_CREATED = f"{EventResource.DECISION_VERSION_TAG}.{EventAction.CREATED}"
    DECISION_VERSION_TAG_UPDATED = f"{EventResource.DECISION_VERSION_TAG}.{EventAction.UPDATED}"
    DECISION_VERSION_TAG_DELETED = f"{EventResource.DECISION_VERSION_TAG}.{EventAction.DELETED}"
    EVALUATOR_CREATED = f"{EventResource.EVALUATOR}.{EventAction.CREATED}"
    EVALUATOR_UPDATED = f"{EventResource.EVALUATOR}.{EventAction.UPDATED}"
    EVALUATOR_DELETED = f"{EventResource.EVALUATOR}.{EventAction.DELETED}"
    PROJECT_EVALUATOR_CREATED = f"{EventResource.PROJECT_EVALUATOR}.{EventAction.CREATED}"
    PROJECT_EVALUATOR_UPDATED = f"{EventResource.PROJECT_EVALUATOR}.{EventAction.UPDATED}"
    PROJECT_EVALUATOR_DELETED = f"{EventResource.PROJECT_EVALUATOR}.{EventAction.DELETED}"
    DATASET_EVALUATOR_CREATED = f"{EventResource.DATASET_EVALUATOR}.{EventAction.CREATED}"
    DATASET_EVALUATOR_UPDATED = f"{EventResource.DATASET_EVALUATOR}.{EventAction.UPDATED}"
    DATASET_EVALUATOR_DELETED = f"{EventResource.DATASET_EVALUATOR}.{EventAction.DELETED}"
    ANNOTATION_CONFIG_CREATED = f"{EventResource.ANNOTATION_CONFIG}.{EventAction.CREATED}"
    ANNOTATION_CONFIG_UPDATED = f"{EventResource.ANNOTATION_CONFIG}.{EventAction.UPDATED}"
    ANNOTATION_CONFIG_DELETED = f"{EventResource.ANNOTATION_CONFIG}.{EventAction.DELETED}"
    USER_CREATED = f"{EventResource.USER}.{EventAction.CREATED}"
    USER_UPDATED = f"{EventResource.USER}.{EventAction.UPDATED}"
    USER_DELETED = f"{EventResource.USER}.{EventAction.DELETED}"
    USER_API_KEY_CREATED = f"{EventResource.USER_API_KEY}.{EventAction.CREATED}"
    USER_API_KEY_DELETED = f"{EventResource.USER_API_KEY}.{EventAction.DELETED}"
    SYSTEM_API_KEY_CREATED = f"{EventResource.SYSTEM_API_KEY}.{EventAction.CREATED}"
    SYSTEM_API_KEY_DELETED = f"{EventResource.SYSTEM_API_KEY}.{EventAction.DELETED}"
    CUSTOM_MODEL_PROVIDER_CREATED = f"{EventResource.CUSTOM_MODEL_PROVIDER}.{EventAction.CREATED}"
    CUSTOM_MODEL_PROVIDER_UPDATED = f"{EventResource.CUSTOM_MODEL_PROVIDER}.{EventAction.UPDATED}"
    CUSTOM_MODEL_PROVIDER_DELETED = f"{EventResource.CUSTOM_MODEL_PROVIDER}.{EventAction.DELETED}"
    SANDBOX_CONFIG_CREATED = f"{EventResource.SANDBOX_CONFIG}.{EventAction.CREATED}"
    SANDBOX_CONFIG_UPDATED = f"{EventResource.SANDBOX_CONFIG}.{EventAction.UPDATED}"
    SANDBOX_CONFIG_DELETED = f"{EventResource.SANDBOX_CONFIG}.{EventAction.DELETED}"
    DESTINATION_TEST = f"{EventResource.DESTINATION}.{EventAction.TEST}"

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
