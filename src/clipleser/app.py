"""HTTP entry point.

Only /health exists so far. /mcp must not be added before OAuth protects it (docs/KONZEPT.md).
"""

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


app = Starlette(routes=[Route("/health", health, methods=["GET"])])
