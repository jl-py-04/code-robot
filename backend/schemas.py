"""Define the data accepted by the Code Robot API."""

from pydantic import BaseModel, ConfigDict, Field

from limits import MAX_SOURCE_CHARACTERS


class SyntaxCheckRequest(BaseModel):
    """Describe Python source text submitted for checking."""

    model_config = ConfigDict(extra="forbid")

    source: str = Field(
        strict=True,
        max_length=MAX_SOURCE_CHARACTERS,
        description="Python source code to check.",
        examples=["print('Hello, world!')"],
    )