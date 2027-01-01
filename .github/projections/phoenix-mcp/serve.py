"""Expose the default Phoenix /mcp catalog over stdio for Projections."""

from typing import NoReturn

from phoenix.server.app import create_app
from phoenix.server.types import DbSessionFactory


def reject_database_access() -> NoReturn:
    raise RuntimeError("Listing MCP capabilities must not open a database session")


if __name__ == "__main__":
    app = create_app(
        db=DbSessionFactory(db=reject_database_access, dialect="sqlite"),
        authentication_enabled=False,
        serve_ui=False,
    )
    app.state.mcp_http_app.state.fastmcp_server.run(transport="stdio", show_banner=False)
