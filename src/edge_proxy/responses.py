import typing

import pydantic_core
from fastapi.responses import JSONResponse


class FastJSONResponse(JSONResponse):
    """
    JSON response rendered by pydantic-core's Rust serialiser.

    Drop-in replacement for `ORJSONResponse` (orjson has unpatched
    critical vulnerabilities, see
    https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/).
    """

    def render(self, content: typing.Any) -> bytes:
        return pydantic_core.to_json(content)
