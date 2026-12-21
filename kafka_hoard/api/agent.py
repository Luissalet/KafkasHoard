"""/api/agent/* — the bridge used by mcp_server.py (Bearer token from <DATA_DIR>/mcp-token). The routes come from the shared agent kit.

An assistant says why for every write (``reason``), its writes are journaled and a whole session can be undone (``POST /api/agent/undo``,
hooks in ``agent_undo.py``). The web UI is not an agent: it calls ``/api/ui/call`` and needs no reason."""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from ..agent_tools import AGENT_INSTRUCTIONS, LINK_HEALTH, TOOLS, call_tool, tool_catalog
from ..errors import KafkaError
from ..hoard_link.agentkit import make_agent_router
from ..hoard_link.tokens import bearer_of, check_bearer, lookup_agent_token
from .deps import services

#: arguments whose value is a secret although the key does not say so (the journal masks by key name and by pattern only)
_SECRET_VALUES = {"secret_set": "value"}


def _call(name: str, arguments: dict[str, Any], request: Request) -> Any:
    try:
        return call_tool(services(request), name, arguments)
    finally:
        field = _SECRET_VALUES.get(name)
        if field and arguments.get(field):
            arguments[field] = "***"          # the router summarises this dict for the journal after the call


async def route_link_health(request: Request, call_next):
    """Keep the read-only link probe independent of the agent audit and skills."""
    if request.method != "POST" or request.url.path != "/api/agent/call":
        return await call_next(request)
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type and content_type != "application/json" and not (
        content_type.startswith("application/") and content_type.endswith("+json")
    ):
        return await call_next(request)
    try:
        body = await request.json()
    except ValueError:
        return await call_next(request)
    if not isinstance(body, dict) or body.get("name") != LINK_HEALTH:
        return await call_next(request)

    header = request.headers.get("authorization")
    if not check_bearer(header, services(request).token):
        token = bearer_of(header)
        if not token or lookup_agent_token(request.app.state.config.data_dir, token) is None:
            return JSONResponse({"error": "Invalid MCP token.", "code": "unauthorized"}, status_code=401)
    if body.get("arguments") not in (None, {}):
        return JSONResponse({"error": "Link health takes no arguments.", "code": "invalid_arguments"}, status_code=400)
    return JSONResponse(_call(LINK_HEALTH, {}, request))


agent_router = lambda proposals=None: make_agent_router(  # noqa: E731
    tools_fn=tool_catalog,
    call_fn=_call,
    token_fn=lambda request: services(request).token,
    instructions=AGENT_INSTRUCTIONS,
    app_name="kafka",
    error_types=(KafkaError,),
    reasons=True,                                          # an agent says why for every write; the web UI is not an agent and is exempt
    data_dir=lambda request: services(request).config.data_dir,
    tools=TOOLS,
    ctx_fn=lambda request: services(request),
    proposals=proposals,
)
