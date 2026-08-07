from starlette.routing import Route, WebSocketRoute
from starlette.applications import Starlette

import anvyl.tools  # noqa: F401 — trigger @tool

from anvyl.transport.ws import mcp_ws
from anvyl.transport.http import mcp

app = Starlette(
    routes=[
        Route(path="/mcp", endpoint=mcp, methods=["POST"]),
        WebSocketRoute(path="/ws", endpoint=mcp_ws),
    ]
)
