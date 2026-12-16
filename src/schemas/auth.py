from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TokenRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        hide_input_in_errors=True,
    )

    username: str = Field(
        min_length=1,
        max_length=64,
        strict=True,
    )

    password: str = Field(
        min_length=1,
        max_length=128,
        strict=True,
        repr=False,
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"]
