"""Tests for the in-process MCP server mounted at ``/mcp``.

The MCP server is generated from the ``/v1`` REST API and mounted only when
``PHOENIX_ENABLE_MCP_SERVER`` is enabled. Its session-manager lifespan must start
during app startup, and its tool surface must mirror the ``/v1`` routes.
"""

from __future__ import annotations

import contextlib
from contextlib import AsyncExitStack
from typing import TYPE_CHECKING, Any, AsyncIterator

import httpx2
import pytest
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from pydantic import SecretStr

from phoenix.server.app import create_app
from phoenix.server.bearer_auth import INTERNAL_PRINCIPAL_SCOPE_KEY, PhoenixUser
from phoenix.server.mcp.skills import (
    MCP_SKILLS_ROOT,
    PXI_PUBLIC_SKILLS_ROOT,
    PXI_SKILLS_ROOT,
    load_skills,
)
from phoenix.server.mcp_server import (
    MCP_MOUNT_PATH,
    MountPathNormalizer,
    create_phoenix_mcp_app,
)
from phoenix.server.types import (
    AccessTokenAttributes,
    AccessTokenClaims,
    AccessTokenId,
    DbSessionFactory,
    RefreshTokenId,
    UserId,
)
from phoenix.version import __version__ as phoenix_version
from tests.unit.conftest import (
    TestBulkInserter,
    patch_dml_event_handler,
    patch_grpc_server,
)

if TYPE_CHECKING:
    from starlette.types import ASGIApp, Message, Receive, Scope, Send


def _unused_db() -> DbSessionFactory:
    """A session factory for tests that must never reach the database.

    Cheaper than the `db` fixture, which builds an engine, a connection and a
    savepoint per test -- and stricter: these tests assert mounting and
    code-mode validation, so a session here would mean the test had started
    measuring something else. Raising says so at the point it happens.
    """

    def _never(*_: object, **__: object) -> Any:
        raise AssertionError("this test must not open a database session")

    return DbSessionFactory(db=_never, dialect="sqlite")


async def test_base_mcp_app_does_not_require_a_monty_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: False)

    mcp_app, sandbox = create_phoenix_mcp_app(FastAPI(), db=_unused_db())

    assert sandbox is None
    async with LifespanManager(mcp_app):
        pass


async def test_mcp_server_advertises_the_phoenix_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The advertised server identity is the Phoenix build, not the FastMCP library.

    FastMCP defaults an unset version to its own, which tells a client nothing
    about the server it reached.
    """
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: False)
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport

    mcp_app, _ = create_phoenix_mcp_app(FastAPI(), db=_unused_db())

    def _factory(
        headers: dict[str, str] | None = None,
        timeout: httpx2.Timeout | None = None,
        auth: httpx2.Auth | None = None,
        # fastmcp passes this beyond the McpHttpClientFactory protocol.
        follow_redirects: bool = True,
    ) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=mcp_app),
            base_url="http://testserver",
            headers=headers,
            follow_redirects=follow_redirects,
        )

    # The app is built with ``http_app(path="/")``, so it answers at its own root.
    transport = StreamableHttpTransport(
        url="http://testserver/",
        httpx_client_factory=_factory,
    )
    async with LifespanManager(mcp_app), Client(transport) as client:
        assert client.server_info is not None
        assert client.server_info.version == phoenix_version


async def test_mcp_server_advertises_no_change_notifications(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phoenix never sends list-changed or resource-updated notifications.

    Advertising them would have a client hold a ``subscriptions/listen`` stream
    open that never carries an event.
    """
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: False)
    import fastmcp
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport

    mcp_app, _ = create_phoenix_mcp_app(FastAPI(), db=_unused_db())

    def _factory(
        headers: dict[str, str] | None = None,
        timeout: httpx2.Timeout | None = None,
        auth: httpx2.Auth | None = None,
        follow_redirects: bool = True,
    ) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=mcp_app),
            base_url="http://testserver",
            headers=headers,
            follow_redirects=follow_redirects,
        )

    transport = StreamableHttpTransport(url="http://testserver/", httpx_client_factory=_factory)
    async with LifespanManager(mcp_app), Client(transport) as client:
        capabilities = client.server_capabilities
    assert capabilities is not None
    assert capabilities.tools is not None and not capabilities.tools.list_changed
    assert capabilities.prompts is not None and not capabilities.prompts.list_changed
    assert capabilities.resources is not None
    assert not capabilities.resources.list_changed
    assert not capabilities.resources.subscribe
    assert fastmcp.settings.enable_subscriptions_listen, "other servers keep the default"


async def test_the_mount_serves_the_mcp_skills_and_not_the_agents_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: False)
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport

    mcp_app, _ = create_phoenix_mcp_app(FastAPI(), db=_unused_db())

    def _factory(
        headers: dict[str, str] | None = None,
        timeout: httpx2.Timeout | None = None,
        auth: httpx2.Auth | None = None,
        follow_redirects: bool = True,
    ) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=mcp_app),
            base_url="http://testserver",
            headers=headers,
            follow_redirects=follow_redirects,
        )

    transport = StreamableHttpTransport(url="http://testserver/", httpx_client_factory=_factory)
    async with LifespanManager(mcp_app), Client(transport) as client:
        instructions = client.instructions
        tool_names = {tool.name for tool in await client.list_tools()}

    assert instructions is not None
    for skill in load_skills((MCP_SKILLS_ROOT,)):
        assert f"<name>{skill.name}</name>" in instructions
    for skill in load_skills((PXI_SKILLS_ROOT,)):
        assert f"<name>{skill.name}</name>" not in instructions
    assert {"load_skill", "load_skill_reference"} <= tool_names


@pytest.mark.real_agent_mcp_server
async def test_the_agents_own_server_adds_the_pxi_skills(
    db: DbSessionFactory,
) -> None:
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )

    instructions = app.state.pxi_mcp_server.instructions
    assert "<name>phoenix-graphql</name>" in instructions
    public = {skill.name for skill in load_skills((PXI_PUBLIC_SKILLS_ROOT,))}
    for name in public:
        assert f"<name>{name}</name>" in instructions
    for skill in load_skills((MCP_SKILLS_ROOT,)):
        if skill.name not in public:
            assert f"<name>{skill.name}</name>" not in instructions


async def test_fixture_app_does_not_generate_the_openapi_document(app: FastAPI) -> None:
    """Generating the document costs about half a second per app; the suite-wide
    stubs keep it off every fixture app, so the derived servers are absent."""
    assert app.openapi_schema is None
    assert app.state.mcp_http_app is None
    assert app.state.pxi_mcp_server is None


def test_code_mode_requires_a_monty_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: True)

    with pytest.raises(ValueError, match="Monty runtime is required when MCP code mode is enabled"):
        create_phoenix_mcp_app(FastAPI(), db=_unused_db())


async def test_shared_monty_runtime_is_torn_down_after_the_mcp_server_drains(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Workers must outlive the MCP server, not the other way round.

    The MCP session manager is what owns in-flight ``execute`` calls, so closing
    the sandbox first would pull the workers out from under requests that are
    still running. Shutdown has to unwind MCP first, then the sandbox.
    """
    monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: True)
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: True)
    order: list[str] = []

    async with AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )

        real_mcp_app = app.state.mcp_http_app
        real_sandbox = app.state.mcp_code_mode_sandbox
        assert real_sandbox is not None, "code mode should have built a sandbox provider"
        real_runtime = app.state.sandbox_runtime.monty
        assert real_sandbox._runtime is real_runtime

        class _RecordingMcpApp:
            """Wraps the MCP app so its lifespan exit is observable."""

            def __init__(self, inner: Any) -> None:
                self._inner = inner

            @contextlib.asynccontextmanager
            async def lifespan(self, scope_app: Any) -> AsyncIterator[None]:
                async with self._inner.lifespan(scope_app):
                    yield
                order.append("mcp_lifespan_exited")

        real_close = real_runtime.aclose

        async def recording_close() -> None:
            order.append("runtime_closed")
            await real_close()

        app.state.mcp_http_app = _RecordingMcpApp(real_mcp_app)
        monkeypatch.setattr(real_runtime, "aclose", recording_close)

        await stack.enter_async_context(LifespanManager(app))

    assert order == ["mcp_lifespan_exited", "runtime_closed"], (
        f"shared runtime must close after the MCP server drains, got {order}"
    )


async def test_app_starts_up_when_monty_runtime_probe_raises(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failing probe for the optional Monty runtime must not abort startup."""
    monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: True)
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: True)

    async with AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )
        assert app.state.mcp_code_mode_sandbox is not None

        async def exploding_probe() -> bool:
            raise RuntimeError("startup probe blew up")

        monkeypatch.setattr(app.state.sandbox_runtime.monty, "probe_runtime", exploding_probe)
        # Lifespan startup must not raise even though the check does.
        await stack.enter_async_context(LifespanManager(app))


async def test_monty_runtime_is_probed_for_evaluators_when_code_mode_is_disabled(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: True)
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: False)
    monkeypatch.setattr(
        "phoenix.server.app.get_env_allowed_sandbox_providers",
        lambda: frozenset({"MONTY"}),
    )

    async with AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )
        assert app.state.mcp_code_mode_sandbox is None
        probe_calls = 0

        async def record_probe() -> bool:
            nonlocal probe_calls
            probe_calls += 1
            return True

        monkeypatch.setattr(app.state.sandbox_runtime.monty, "probe_runtime", record_probe)
        await stack.enter_async_context(LifespanManager(app))

    assert probe_calls == 1


async def test_mcp_server_not_mounted_by_default(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without the env flag, no MCP app is built or mounted."""
    monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: False)
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )
        assert app.state.mcp_http_app is None
        assert not any(getattr(r, "path", None) == MCP_MOUNT_PATH for r in app.routes)


@pytest.mark.real_agent_mcp_server
class TestAgentMCPServerIsIndependentOfTheMount:
    """The agent's server shares the mount's derivation but not its lifetime or
    configuration."""

    @staticmethod
    async def _create_app(db: DbSessionFactory) -> FastAPI:
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(patch_dml_event_handler())
            await stack.enter_async_context(patch_grpc_server())
            return create_app(
                db=db,
                authentication_enabled=False,
                serve_ui=False,
                bulk_inserter_factory=TestBulkInserter,
            )
        raise AssertionError("unreachable")

    async def test_built_even_when_the_mount_is_disabled(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: False)

        app = await self._create_app(db)

        assert app.state.mcp_http_app is None
        assert app.state.pxi_mcp_server is not None

    async def test_absent_when_the_assistant_is_disabled(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The tools follow the assistant, not the mount."""
        monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: True)
        monkeypatch.setattr("phoenix.server.app.get_env_disable_agent_assistant", lambda: True)

        app = await self._create_app(db)

        assert app.state.pxi_mcp_server is None

    @pytest.mark.parametrize("agent_code_mode", [True, False])
    async def test_code_mode_follows_its_own_setting(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch, agent_code_mode: bool
    ) -> None:
        """PHOENIX_AGENTS_ENABLE_MCP_CODE_MODE decides; the mount's setting does not."""
        monkeypatch.setenv(
            "PHOENIX_AGENTS_ENABLE_MCP_CODE_MODE", "true" if agent_code_mode else "false"
        )
        monkeypatch.setenv("PHOENIX_ENABLE_MCP_CODE_MODE", "false" if agent_code_mode else "true")
        monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: False)

        app = await self._create_app(db)

        assert app.state.pxi_mcp_server is not None
        assert (app.state.pxi_mcp_sandbox is not None) is agent_code_mode

    async def test_surface_is_read_only_except_note_creation(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Through the server ``create_app`` wires, so the read-only derivation is
        the one sessions get. Code mode hides the derived tools behind
        ``execute``; the ``list_tools`` discovery tool is the view of that catalog,
        checked against every operation in the OpenAPI document.
        """
        import json

        from fastmcp import Client

        monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: False)

        app = await self._create_app(db)
        assert app.state.pxi_mcp_server is not None
        async with Client(app.state.pxi_mcp_server) as client:
            result = await client.call_tool("list_tools", {"detail": "full"})
        catalog = {tool["name"] for tool in json.loads(result.structured_content["result"])}

        note_creates = {"createSpanNote", "createTraceNote", "createSessionNote"}
        reads: set[str] = set()
        writes: set[str] = set()
        for operations in app.openapi()["paths"].values():
            for method, operation in operations.items():
                (reads if method == "get" else writes).add(operation["operationId"])
        assert note_creates <= writes
        assert reads | note_creates <= catalog
        assert catalog.isdisjoint(writes - note_creates), catalog & writes


async def test_mcp_code_mode_replaces_tool_surface(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With PHOENIX_ENABLE_MCP_CODE_MODE on, clients see only the discovery meta-tools and
    ``execute``; the generated /v1 tools are reachable through the sandbox's
    ``call_tool`` rather than tools/list."""
    monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: True)
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: True)
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )
        await stack.enter_async_context(LifespanManager(app))

        import httpx2
        from fastmcp import Client
        from fastmcp.client.transports import StreamableHttpTransport

        def _factory(
            headers: dict[str, str] | None = None,
            timeout: httpx2.Timeout | None = None,
            auth: httpx2.Auth | None = None,
            # fastmcp passes this beyond the McpHttpClientFactory protocol.
            follow_redirects: bool = True,
        ) -> httpx2.AsyncClient:
            return httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app),
                base_url="http://testserver",
                headers=headers,
                follow_redirects=follow_redirects,
            )

        transport = StreamableHttpTransport(
            url=f"http://testserver{MCP_MOUNT_PATH}",
            httpx_client_factory=_factory,
        )
        async with Client(transport) as client:
            tools = {t.name: t for t in await client.list_tools()}
            assert set(tools) == {
                "search",
                "get_schema",
                "tags",
                "list_tools",
                "execute",
                "load_skill",
                "load_skill_reference",
            }

            # Discovery tools are reads and say so; execute can invoke mutating
            # tools, so it stays unannotated (treated as possibly destructive).
            for name in ("search", "get_schema", "tags", "list_tools"):
                assert tools[name].annotations is not None, f"{name} is missing annotations"
                assert tools[name].annotations.read_only_hint is True
            assert tools["execute"].annotations is None

            # Discovery browses the REST router tags.
            tags_result = await client.call_tool("tags", {})
            assert "projects" in tags_result.content[0].text

            # The sandbox reaches the generated /v1 tools via call_tool.
            result = await client.call_tool(
                "execute",
                {"code": 'return await call_tool("getProjects", {})'},
            )
            assert "data" in result.content[0].text

            # Code that faults the sandbox interpreter must not take the server
            # with it. Running the sandbox in this process makes this request
            # kill Phoenix outright, so the assertion that matters is that the
            # server is still answering afterwards.
            with pytest.raises(Exception):
                await client.call_tool(
                    "execute",
                    {
                        "code": (
                            "import json\n"
                            "x = [1]\n"
                            "i = 0\n"
                            "while i < 30000:\n"
                            "    x = [x]\n"
                            "    i = i + 1\n"
                            "return json.dumps(x)\n"
                        )
                    },
                )
            survived = await client.call_tool("execute", {"code": "return 123 * 456"})
            assert "56088" in survived.content[0].text


async def test_mcp_server_mounts_and_lifespan_starts(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With the flag on, the MCP app is mounted, its lifespan starts, and its
    tools are generated from the /v1 REST routes."""
    monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: True)
    monkeypatch.setattr("phoenix.server.app.get_env_disable_agent_assistant", lambda: False)
    # Code mode is the default and replaces the per-endpoint surface; pin it off
    # so the generated tools are the ones under test.
    monkeypatch.setattr("phoenix.server.mcp_server.get_env_mcp_code_mode", lambda: False)
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )
        # Startup must enter the MCP session-manager lifespan without error.
        await stack.enter_async_context(LifespanManager(app))

        import httpx2
        from fastmcp import Client
        from fastmcp.client.transports import StreamableHttpTransport

        def _factory(
            headers: dict[str, str] | None = None,
            timeout: httpx2.Timeout | None = None,
            auth: httpx2.Auth | None = None,
            # fastmcp passes this beyond the McpHttpClientFactory protocol.
            follow_redirects: bool = True,
        ) -> httpx2.AsyncClient:
            return httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app),
                base_url="http://testserver",
                headers=headers,
                follow_redirects=follow_redirects,
            )

        transport = StreamableHttpTransport(
            url=f"http://testserver{MCP_MOUNT_PATH}",
            httpx_client_factory=_factory,
        )
        async with Client(transport) as client:
            assert app.state.mcp_http_app is not None
            assert any(getattr(r, "path", None) == MCP_MOUNT_PATH for r in app.routes)

            tools = {t.name: t for t in await client.list_tools()}
            assert tools, "expected MCP tools generated from the /v1 REST API"

            for name in ("createAgentSession", "patchAgentSession"):
                schema = tools[name].input_schema
                assert "title" not in schema.get("required", [])
                title = schema["properties"]["title"]
                assert title["type"] == "string"
                assert "title" not in title

            get_schema = tools["getAgentSession"].output_schema
            list_schema = tools["listAgentSessions"].output_schema
            assert get_schema is not None and list_schema is not None
            for session in (
                get_schema["properties"]["data"],
                list_schema["properties"]["data"]["items"],
            ):
                assert "title" in session["required"]
                title = session["properties"]["title"]
                assert title["type"] == "string"
                assert "title" not in title

            # Every tool advertises its read/write nature so a client can gate calls.
            for name, tool in tools.items():
                assert tool.annotations is not None, f"{name} is missing tool annotations"
                assert tool.annotations.read_only_hint is not None, (
                    f"{name} does not declare whether it is read-only"
                )
            # Read endpoints (GET) are marked read-only; mutating ones are not.
            span_reads = [
                t
                for n, t in tools.items()
                if "span" in n.lower() and t.annotations and t.annotations.read_only_hint
            ]
            assert span_reads, "expected at least one read-only span tool"


class TestMountPathNormalizer:
    """The bare mount path must be rewritten to the mount root, including when
    the deployment runs under a root path (PHOENIX_HOST_ROOT_PATH): the scope
    path is then ``/<root>/mcp``, and comparing against the literal ``/mcp``
    would let the request fall through to the SPA catch-all (405 for POST)."""

    @staticmethod
    async def _receive() -> Message:
        return {"type": "http.request"}

    @staticmethod
    async def _send(message: Message) -> None:
        return None

    @pytest.mark.parametrize("root_path", ["", "/phoenix"], ids=["no-root-path", "root-path"])
    async def test_bare_mount_path_is_rewritten_to_the_mount_root(self, root_path: str) -> None:
        seen: dict[str, object] = {}

        async def inner(scope: Scope, receive: Receive, send: Send) -> None:
            seen.update(scope)

        bare = f"{root_path}{MCP_MOUNT_PATH}"
        scope: Scope = {
            "type": "http",
            "method": "POST",
            "path": bare,
            "raw_path": bare.encode(),
            "root_path": root_path,
            "headers": [],
        }
        await MountPathNormalizer(inner)(scope, self._receive, self._send)

        assert seen["path"] == f"{bare}/"
        assert seen["raw_path"] == f"{bare}/".encode()
        # The rewrite must copy the scope, not mutate the caller's.
        assert scope["path"] == bare

    @pytest.mark.parametrize(
        "path,root_path",
        [
            ("/mcp/tools", ""),
            ("/phoenix/mcp/tools", "/phoenix"),
            ("/mcpx", ""),
            ("/mcp", "/phoenix"),  # bare /mcp is not the mount when a root path is set
        ],
    )
    async def test_other_paths_pass_through_unchanged(self, path: str, root_path: str) -> None:
        seen: dict[str, object] = {}

        async def inner(scope: Scope, receive: Receive, send: Send) -> None:
            seen.update(scope)

        scope: Scope = {
            "type": "http",
            "method": "POST",
            "path": path,
            "raw_path": path.encode(),
            "root_path": root_path,
            "headers": [],
        }
        await MountPathNormalizer(inner)(scope, self._receive, self._send)

        assert seen["path"] == path


class TestMcpCors:
    """Browser-based MCP clients call /mcp directly, cross-origin, with a bearer
    token — which is not an ambient credential — so the endpoint answers any
    origin and exposes the headers the client must read: the session id and the
    401 challenge that bootstraps its OAuth flow."""

    @pytest.fixture
    async def app_with_auth(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
    ) -> AsyncIterator[ASGIApp]:
        monkeypatch.setattr("phoenix.server.app.get_env_enable_mcp_server", lambda: True)
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(patch_dml_event_handler())
            await stack.enter_async_context(patch_grpc_server())
            app = create_app(
                db=db,
                authentication_enabled=True,
                serve_ui=False,
                bulk_inserter_factory=TestBulkInserter,
                secret=SecretStr("test-secret-at-least-32-chars-long!!"),
            )
            manager = await stack.enter_async_context(LifespanManager(app))
            yield manager.app

    async def test_preflight_allows_any_origin(self, app_with_auth: ASGIApp) -> None:
        client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app_with_auth), base_url="http://test"
        )
        resp = await client.options(
            MCP_MOUNT_PATH,
            headers={
                "Origin": "http://localhost:54321",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization, content-type, mcp-session-id",
            },
        )
        assert resp.status_code == 200
        assert resp.headers["access-control-allow-origin"] == "*"
        assert (
            resp.headers["access-control-allow-headers"]
            == "authorization, content-type, mcp-session-id"
        )
        assert "access-control-allow-credentials" not in resp.headers

    async def test_unauthenticated_challenge_is_readable_cross_origin(
        self, app_with_auth: ASGIApp
    ) -> None:
        client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app_with_auth), base_url="http://test"
        )
        resp = await client.post(
            f"{MCP_MOUNT_PATH}/",
            headers={
                "Origin": "http://localhost:54321",
                "Accept": "application/json, text/event-stream",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        )
        assert resp.status_code == 401
        assert resp.headers["access-control-allow-origin"] == "*"
        exposed = resp.headers["access-control-expose-headers"]
        assert "WWW-Authenticate" in exposed
        assert "Mcp-Session-Id" in exposed


class TestInternalIdentityDispatch:
    """The MCP→/v1 hop authenticates by principal passing, not token replay."""

    @staticmethod
    def _phoenix_user() -> PhoenixUser:
        user_id = UserId(1)
        claims = AccessTokenClaims(
            subject=user_id,
            token_id=AccessTokenId(1),
            attributes=AccessTokenAttributes(
                user_role="MEMBER",
                refresh_token_id=RefreshTokenId(1),
            ),
        )
        return PhoenixUser(user_id, claims)

    @staticmethod
    async def _receive() -> dict[str, Any]:
        return {}

    @staticmethod
    async def _send(message: Any) -> None:
        return None

    async def test_stamps_the_mcp_callers_principal_onto_the_internal_scope(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from starlette.requests import Request

        from phoenix.server import mcp_server
        from phoenix.server.mcp_server import _InternalIdentityDispatch

        principal = self._phoenix_user()
        mcp_request = Request({"type": "http", "headers": [], "user": principal})
        monkeypatch.setattr(mcp_server, "get_http_request", lambda: mcp_request)

        seen: list[dict[str, object]] = []

        async def inner(scope: Any, receive: Any, send: Any) -> None:
            seen.append(scope)

        original_scope: dict[str, object] = {"type": "http", "headers": []}
        await _InternalIdentityDispatch(inner)(original_scope, self._receive, self._send)

        assert seen[0][INTERNAL_PRINCIPAL_SCOPE_KEY] is principal
        # The caller's scope object is never mutated — the stamp is a copy.
        assert INTERNAL_PRINCIPAL_SCOPE_KEY not in original_scope

    async def test_no_live_mcp_request_means_no_principal_is_stamped(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from phoenix.server import mcp_server
        from phoenix.server.mcp_server import _InternalIdentityDispatch

        def raise_no_request() -> None:
            raise RuntimeError("No active HTTP request found.")

        monkeypatch.setattr(mcp_server, "get_http_request", raise_no_request)

        seen: list[dict[str, object]] = []

        async def inner(scope: Any, receive: Any, send: Any) -> None:
            seen.append(scope)

        await _InternalIdentityDispatch(inner)(
            {"type": "http", "headers": []}, self._receive, self._send
        )

        assert INTERNAL_PRINCIPAL_SCOPE_KEY not in seen[0]
