from typing import Any

from pydantic import BaseModel, ConfigDict, ModelWrapValidatorHandler, model_validator


class DBBaseModel(BaseModel):
    """
    A base Pydantic model suitable for use with JSON columns in the database.
    """

    model_config = ConfigDict(
        extra="forbid",  # disallow extra attributes
        validate_assignment=True,
    )

    @model_validator(mode="wrap")
    @classmethod
    def _drop_undefined_values(cls, data: Any, handler: ModelWrapValidatorHandler[Any]) -> Any:
        # A validator rather than an ``__init__`` override, so nested models drop them too
        # and per-call validation settings such as ``extra`` reach them. An assignment
        # passes the model instance rather than a dict, so its UNDEFINED defaults stay.
        if isinstance(data, dict):
            data = {key: value for key, value in data.items() if value is not UNDEFINED}
        return handler(data)

    def model_dump(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        return super().model_dump(*args, exclude_unset=True, by_alias=True, **kwargs)


class Undefined:
    """
    A singleton class that represents an unset or undefined value. Needed since Pydantic
    can't natively distinguish between an undefined value and a value that is set to
    None.
    """

    _instance: "Undefined"

    def __new__(cls) -> Any:
        if not hasattr(cls, "_instance"):
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        # Pydantic embeds this in "Default value ... is not JSON serializable"
        # when generating the OpenAPI schema. The default object address made
        # every emission textually unique, so pytest could not deduplicate them
        # and one warning appeared once per worker per route model.
        return "UNDEFINED"

    def __bool__(self) -> bool:
        return False


UNDEFINED: Any = Undefined()
