"""os_helper: Model Context Protocol (MCP) surface.

A thin adapter that exposes the FastAPI app from :mod:`os_helper.api` as MCP
tools, so any MCP-aware host (an agent runtime, an IDE integration, a custom
shell) can call the safe os_helper utilities (hardware info, hashing, ASCII
normalization, size/time formatting, URL check, config loading) as first-class
tools. Uses `fastmcp` (https://github.com/tadata-org/fastmcp): one
wrapper publishes the whole existing HTTP surface, so the routes are never
duplicated.

Install the extra to pull in ``fastmcp``::

    pip install "os-helper[mcp]"

Then run the server (HTTP API + MCP endpoint at ``/mcp``)::

    os-helper-mcp                 # console entry point
    python -m os_helper.mcp       # equivalent

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

try:
    from fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover - exercised only without the extra
    _msg = 'The MCP surface needs the [mcp] extra: pip install "os-helper[mcp]"'
    # Run as the console script, a traceback would bury this one useful line;
    # a library import keeps the ImportError its callers catch.
    if os.path.basename(sys.argv[0]).startswith("os-helper-mcp"):
        raise SystemExit(_msg) from None
    raise ImportError(_msg) from exc

# Reuse the exact same FastAPI app: MCP is a thin wrapper on top, no new routes.
from os_helper.api import app

# Publish the HTTP endpoints (hardware / hash / ascii / misc / config) as MCP tools.
mcp = FastMCP.from_fastapi(
    app=app,
    name="os-helper",
    instructions=(
        "os-helper MCP tools: OS/hardware detection, hashing, ASCII "
        "normalization, size/time formatting, URL reachability, and config "
        "loading — the safe, side-effect-free subset of os_helper, entirely "
        "on the local machine."
    ),
)
_mcp_app = mcp.http_app(path="/mcp", json_response=True)
_orig_lifespan = app.router.lifespan_context


@asynccontextmanager
async def _mcp_lifespan(target_app: Any) -> AsyncIterator[None]:
    """Run the API's own lifespan and FastMCP's together, the MCP one inside.

    FastMCP's session manager only starts in its app's lifespan, which a mounted
    sub-app never gets: without this wrapper ``/mcp`` has no session manager
    to serve its requests.
    """
    async with _orig_lifespan(target_app), _mcp_app.lifespan(target_app):
        yield


app.router.lifespan_context = _mcp_lifespan
for _route in _mcp_app.routes:
    app.router.routes.append(_route)


def main(argv: list[str] | None = None) -> None:
    """Console entry point (``os-helper-mcp``): serve the API + MCP endpoint.

    Boots the FastAPI app (now serving both the plain HTTP routes and the
    ``/mcp`` MCP endpoint) with uvicorn in a single worker. Local-first: binds
    to loopback by default (override with ``--host`` / ``--port`` or
    ``OS_HELPER_HOST`` / ``OS_HELPER_PORT``). A click command, so ``--help``
    answers instead of starting the server.
    """
    import click

    @click.command(context_settings={"help_option_names": ["-h", "--help"]})
    @click.option("--host", envvar="OS_HELPER_HOST", default="127.0.0.1", show_default=True)
    @click.option("--port", envvar="OS_HELPER_PORT", default=8010, type=int, show_default=True)
    def serve(host: str, port: int) -> None:
        """Serve the os-helper HTTP API with its MCP endpoint at /mcp."""
        import uvicorn

        click.echo(f"OS Helper API + MCP -> http://{host}:{port}  (MCP at /mcp)")
        uvicorn.run(app, host=host, port=port, workers=1)

    serve.main(args=argv, prog_name="os-helper-mcp")


if __name__ == "__main__":  # pragma: no cover
    main()
