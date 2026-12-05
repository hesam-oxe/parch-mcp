# SPDX-License-Identifier: AGPL-3.0-or-later

"""Optional HTTP transports (SSE and Streamable HTTP).

The stdio entry point remains the default.  HTTP is provided by the MCP SDK's
Starlette/Uvicorn integration and is intended for local or trusted-network use;
put an authenticating reverse proxy in front of it for remote deployment.
"""

from __future__ import annotations

import os

from .server import configure_logging, mcp


def run_http(
    *,
    host: str | None = None,
    port: int | None = None,
    transport: str | None = None,
) -> None:
    """Run the server over SSE or Streamable HTTP."""

    host = host or os.environ.get("PARCH_OPS_HTTP_HOST", "127.0.0.1")
    port = port if port is not None else int(os.environ.get("PARCH_OPS_HTTP_PORT", "8000"))
    transport = transport or os.environ.get("PARCH_OPS_HTTP_TRANSPORT", "streamable-http")
    configure_logging(os.environ.get("PARCH_OPS_LOG_LEVEL", "INFO"))

    if transport == "sse":
        mcp.run(
            "sse",
            host=host,
            port=port,
            sse_path=os.environ.get("PARCH_OPS_SSE_PATH", "/sse"),
            message_path=os.environ.get("PARCH_OPS_SSE_MESSAGE_PATH", "/messages/"),
        )
        return
    if transport == "streamable-http":
        mcp.run(
            "streamable-http",
            host=host,
            port=port,
            streamable_http_path=os.environ.get("PARCH_OPS_HTTP_PATH", "/mcp"),
            stateless_http=os.environ.get("PARCH_OPS_STATELESS_HTTP", "").lower() in {"1", "true", "yes"},
        )
        return
    raise ValueError(f"unsupported HTTP transport {transport!r}; use 'sse' or 'streamable-http'")
