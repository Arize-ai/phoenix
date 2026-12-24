from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, RootModel


class WebhookDestinationConfig(BaseModel):
    model_config = ConfigDict(frozen=True)
    type: Literal["webhook"]
    url: str
    signing_secret: str


DestinationConfigType = Annotated[
    Union[WebhookDestinationConfig],
    Field(discriminator="type"),
]


class DestinationConfig(RootModel[DestinationConfigType]):
    root: DestinationConfigType
