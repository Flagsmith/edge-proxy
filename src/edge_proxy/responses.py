import typing

import pydantic_core
from fastapi.responses import JSONResponse


class FastJSONResponse(JSONResponse):
    """
    JSON response rendered by pydantic-core's Rust serialiser.
    """

    def render(self, content: typing.Any) -> bytes:
        return pydantic_core.to_json(content, inf_nan_mode="null")
