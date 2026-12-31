"""What all three counters have in common: the lock, the address and the logbook."""

from typing import Any
from urllib.parse import urlsplit

from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings

from desk import watch
from desk.db import pool
from desk.passes import Lock, caller
from desk.settings import settings


def counter(name: str, instructions: str) -> MCPServer:
    here = settings().url(name)
    auth = {"issuer_url": here, "resource_server_url": here, "validate_token_resource": True}
    return MCPServer(
        name,
        version=settings().version,
        instructions=instructions,
        log_level="WARNING",
        token_verifier=Lock(name),
        auth=AuthSettings.model_validate(auth | {"required_scopes": []}),
    )


def note(name: str, tool: str, scope: str) -> dict[str, Any]:
    """Check the pass, write down who's doing what, and give back the words on the pass."""
    who = caller(scope)
    with pool(name).connection() as db:
        db.execute(
            "INSERT INTO logbook (counter, tool, who, ticket, account) VALUES (%s, %s, %s, %s, %s)",
            (name, tool, who["sub"], who["ticket"], who["account"]),
        )
    return who


def run(mcp: MCPServer) -> None:
    here = urlsplit(settings().url(mcp.name))
    watch.start(mcp.name)
    mcp.run(
        transport="streamable-http",
        host=settings().listen,
        port=here.port or 80,
        transport_security=TransportSecuritySettings(allowed_hosts=[here.netloc]),
    )
