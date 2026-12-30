import asyncio
import contextlib
import os
import threading
from asyncio import AbstractEventLoop
from copy import copy
from dataclasses import fields
from datetime import datetime, timezone
from functools import partial
from importlib.metadata import version
from random import getrandbits
from secrets import token_hex
from types import FunctionType
from typing import (
    Any,
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
    Iterator,
    Literal,
    Optional,
    Union,
)

import aiosqlite
import freezegun
import httpx2
import pytest
import sqlalchemy
import sqlean
import strawberry
from _pytest.config import Config
from _pytest.fixtures import SubRequest
from _pytest.tmpdir import TempPathFactory
from asgi_lifespan import LifespanManager
from faker import Faker
from fastapi import APIRouter, FastAPI
from fastapi import routing as fastapi_routing
from fastapi._compat import v2 as fastapi_v2
from fastapi.dependencies.models import Dependant
from pydantic import SecretStr, TypeAdapter
from pydantic_ai import RunContext
from pytest import FixtureRequest
from pytest_postgresql.janitor import DatabaseJanitor
from sqlalchemy import URL, StaticPool, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import Dialect
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, create_async_engine
from starlette.types import ASGIApp
from strawberry.extensions import SchemaExtension

from phoenix.config import (
    ENV_PHOENIX_ADMIN_SECRET,
    ENV_PHOENIX_SECRET,
    ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_LOG_COLLECTOR_GRPC_ENDPOINT,
    ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_LOG_COLLECTOR_HTTP_ENDPOINT,
    ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_TRACE_COLLECTOR_GRPC_ENDPOINT,
    ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_TRACE_COLLECTOR_HTTP_ENDPOINT,
    ENV_PHOENIX_WEBHOOKS_ENABLED,
)
from phoenix.db import models
from phoenix.db.bulk_inserter import BulkInserter
from phoenix.db.engines import (
    _dumps as _json_serializer,
)
from phoenix.db.engines import (
    aio_postgresql_engine,
    aio_sqlite_engine,
    configure_sqlite_transactions,
    set_sqlite_pragma,
)
from phoenix.db.facilitator import Facilitator
from phoenix.db.insertion.helpers import DataManipulation
from phoenix.db.types.annotation_configs import (
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    OptimizationDirection,
    OutputConfigType,
)
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptChatTemplate,
    PromptMessage,
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
    PromptTemplateFormat,
    PromptTemplateType,
    PromptToolChoiceOneOrMore,
    PromptToolFunction,
    PromptToolFunctionDefinition,
    PromptTools,
)
from phoenix.server import app as server_app
from phoenix.server.agents.capabilities import MintlifyDocsMCPServer
from phoenix.server.api.schema import build_graphql_schema
from phoenix.server.app import _db, create_app
from phoenix.server.deliveries.worker import DeliveryWorker
from phoenix.server.dml_event import DmlEvent
from phoenix.server.dml_event_handler import DmlEventHandler
from phoenix.server.encryption import EncryptionService
from phoenix.server.grpc_server import GrpcServer
from phoenix.server.online_eval.consumer import EvaluationConsumer
from phoenix.server.online_eval.span_producer import SpanEvaluationProducer
from phoenix.server.online_eval.sweeping_producer import SweepingEvaluationProducer
from phoenix.server.redaction import Redactor
from phoenix.server.sandbox import SANDBOX_ADAPTER_METADATA
from phoenix.server.sandbox.sync import sync_languages, sync_sandbox_providers
from phoenix.server.types import DbSessionFactory
from phoenix.trace.schemas import Span
from tests.unit.graphql import AsyncGraphQLClient
from tests.unit.vcr import CustomVCR


def pytest_configure(config: Config) -> None:
    # freeze_time() touches every attribute of every loaded module; daytona_sdk
    # answers by importing submodules whose pydantic models then fail to build
    # against FakeDatetime, and the exception leaves the patch half-applied.
    freezegun.configure(extend_ignore_list=["daytona_sdk", "daytona_api_client"])
    config.addinivalue_line(
        "markers",
        "postgres_only: mark a test as requiring PostgreSQL (skipped under --db sqlite)",
    )
    config.addinivalue_line(
        "markers",
        "real_monty_runtime_probe: run the real Monty runtime startup probe "
        "(spawns a worker subprocess)",
    )
    config.addinivalue_line(
        "markers",
        "real_agent_mcp_server: derive the agent's MCP server from the OpenAPI document",
    )
    config.addinivalue_line(
        "markers",
        "real_docs_mcp_server: build the real docs MCP toolset, which opens an HTTPS MCP "
        "session to the Mintlify host during lifespan startup",
    )
    config.addinivalue_line(
        "markers",
        "real_agent_session_sweeper: run the app's agent-session sweeper loop",
    )
    config.addinivalue_line(
        "markers",
        "real_cleanup_worker: run the app's background cleanup worker loop",
    )
    config.addinivalue_line(
        "markers",
        "seeded_model_costs: sync the model cost manifest into the database during app startup",
    )
    config.addinivalue_line(
        "markers",
        "real_model_cost_fetcher: run the app's model cost manifest fetcher loop, which "
        "downloads the manifest from GitHub unless the test patches the download",
    )
    config.addinivalue_line(
        "markers",
        "real_key_derivation: derive the encryption key with the real PBKDF2 "
        "rounds instead of the memoized ones",
    )
    config.addinivalue_line(
        "markers",
        "pristine_db: give the test an empty database instead of one carrying the rows the "
        "app seeds at startup",
    )
    config.addinivalue_line(
        "markers",
        "real_graphql_schema_build: build a fresh GraphQL schema for the app instead of "
        "reusing the worker's memoized one",
    )
    config.addinivalue_line(
        "markers",
        "real_app_routers: build the app's routers fresh instead of reusing the worker's "
        "memoized ones",
    )
    config.addinivalue_line(
        "markers",
        "real_fastapi_type_adapters: build fresh pydantic TypeAdapters for the app's routes "
        "instead of reusing the worker's memoized ones",
    )
    config.addinivalue_line(
        "markers",
        "real_fastapi_dependants: analyze every route's dependencies fresh instead of reusing "
        "the worker's memoized analysis",
    )


@pytest.fixture(autouse=True)
def _stub_code_mode_startup_check(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """The code-mode startup check spawns a worker subprocess, and MCP plus code
    mode default on — so every app-lifespan test would pay that spawn inside
    asgi_lifespan's 5s startup budget. Stubbed suite-wide; tests exercising the
    check itself opt back in with ``@pytest.mark.real_monty_runtime_probe``."""
    if request.node.get_closest_marker("real_monty_runtime_probe"):
        return

    async def _skip(self: Any) -> bool:
        return True

    monkeypatch.setattr("phoenix.server.monty_runtime.MontyRuntime.probe_runtime", _skip)


@pytest.fixture(autouse=True)
def _stub_agent_mcp_server(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Deriving the agent's MCP server generates the OpenAPI document, about
    half a second per app. Stubbed suite-wide; tests that need the real server
    opt in with ``@pytest.mark.real_agent_mcp_server``."""
    if request.node.get_closest_marker("real_agent_mcp_server"):
        return

    monkeypatch.setattr(
        "phoenix.server.app.build_phoenix_mcp_server", lambda *_, **__: (None, None)
    )


@pytest.fixture(autouse=True)
def _mcp_mount_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Building the ``/mcp`` mount derives a FastMCP server from the app's
    OpenAPI document, about half a second per app. Off suite-wide; the MCP
    tests patch ``get_env_enable_mcp_server`` on, which wins over the env var."""
    monkeypatch.setenv("PHOENIX_ENABLE_MCP_SERVER", "false")


@pytest.fixture(autouse=True)
def _server_instrumentation_env_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate unit tests from ambient ``PHOENIX_SERVER_INSTRUMENTATION_*`` env vars.

    Developers running the local Grafana/Tempo/Loki stack often have these set
    in their shell; leaving them set would attach real OTLP exporters and root
    log handlers during unrelated unit tests. Tests that exercise env-driven
    telemetry explicitly set them via ``monkeypatch.setenv`` after this runs.
    """
    for env_var in (
        ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_TRACE_COLLECTOR_HTTP_ENDPOINT,
        ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_TRACE_COLLECTOR_GRPC_ENDPOINT,
        ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_LOG_COLLECTOR_HTTP_ENDPOINT,
        ENV_PHOENIX_SERVER_INSTRUMENTATION_OTLP_LOG_COLLECTOR_GRPC_ENDPOINT,
    ):
        monkeypatch.delenv(env_var, raising=False)


class OfflineDocsMCPServer(MintlifyDocsMCPServer):
    """``MintlifyDocsMCPServer`` with the MCP transport short-circuited.

    Overrides ``get_tools`` to return an empty tool dict and the async
    context-manager protocol to no-op, so neither app startup nor an agent
    run opens an HTTP session to the Mintlify endpoint.
    """

    async def get_tools(self, ctx: RunContext[Any]) -> dict[str, Any]:
        return {}

    async def __aenter__(self) -> "OfflineDocsMCPServer":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.fixture(autouse=True)
def _stub_docs_mcp_server(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """The agent assistant and external resources default on, so every app
    builds the docs MCP toolset and lifespan startup opens an HTTPS MCP session
    to the Mintlify host: a network round trip per app, bounded only by the
    client's init deadline. Stubbed suite-wide with the offline toolset; tests
    that need the real transport opt in with ``@pytest.mark.real_docs_mcp_server``."""
    if request.node.get_closest_marker("real_docs_mcp_server"):
        return

    monkeypatch.setattr("phoenix.server.app.MintlifyDocsMCPServer", OfflineDocsMCPServer)


@pytest.fixture(autouse=True)
def _stub_wasm_prefetch(monkeypatch: pytest.MonkeyPatch) -> None:
    """The app lifespan pre-fetches the sandbox WASM binary through a cache
    directory shared by every xdist worker, with a network download on a miss
    -- contention and I/O that do not fit inside asgi_lifespan's 5s startup
    budget. Stubbed suite-wide; the download tests call it directly."""

    async def _skip() -> None:
        return None

    monkeypatch.setattr("phoenix.server.app.prefetch_wasm_binary_if_needed", _skip)


@pytest.fixture(autouse=True)
def _agent_session_sweeper_off(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """The app's agent-session sweeper makes its first pass concurrently with
    the test body, so a test that seeds a session past its retention cannot
    know whether the pass has already reaped it. Off suite-wide; the sweeper
    tests call ``_sweep`` on their own instance, and a test that needs the
    loop opts in with ``@pytest.mark.real_agent_session_sweeper``."""
    if request.node.get_closest_marker("real_agent_session_sweeper"):
        return

    async def _idle(self: Any) -> None:
        return None

    monkeypatch.setattr(
        "phoenix.server.daemons.agent_session_sweeper.AgentSessionSweeper._run", _idle
    )


@pytest.fixture(autouse=True)
def _cleanup_worker_off(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """The app's cleanup worker drains tombstoned bindings and projects in the
    background, racing tests that inspect tombstones or share SQLite's single
    savepoint connection. Off suite-wide; tests that exercise the live daemon
    loop opt in with ``@pytest.mark.real_cleanup_worker``."""
    if request.node.get_closest_marker("real_cleanup_worker"):
        return

    async def _idle(self: Any) -> None:
        return None

    monkeypatch.setattr(
        "phoenix.server.daemons.cleanup_worker.CleanupWorker._run",
        _idle,
    )


@pytest.fixture
def recorded_dml_events(monkeypatch: pytest.MonkeyPatch) -> list[DmlEvent]:
    """The ``DmlEvent`` values the app puts on its event handler during a test."""
    events: list[DmlEvent] = []
    original_put = DmlEventHandler.put

    def spy_put(self: DmlEventHandler, event: DmlEvent) -> None:
        events.append(event)
        original_put(self, event)

    monkeypatch.setattr(DmlEventHandler, "put", spy_put)
    return events


@pytest.fixture(autouse=True)
def _stub_model_cost_seeding(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """App startup syncs the model cost manifest, hundreds of built-in models
    with their token prices, through the ORM, and each test's database then
    discards the rows. Stubbed suite-wide; tests that read built-in models or
    prices through the app opt in with ``@pytest.mark.seeded_model_costs``,
    which leaves the real step in the Facilitator so the rows exist before the
    model store's first fetch is scheduled."""
    if request.node.get_closest_marker("seeded_model_costs"):
        return

    async def _skip(db: DbSessionFactory) -> None:
        return None

    monkeypatch.setattr("phoenix.db.facilitator._ensure_model_costs", _skip)


@pytest.fixture(autouse=True)
def _model_cost_fetcher_off(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """The app's model cost manifest fetcher downloads the manifest from GitHub
    after startup. Off suite-wide so tests make no network calls; the fetcher
    tests drive it on their own instance, and a test that needs the loop opts
    in with ``@pytest.mark.real_model_cost_fetcher``."""
    if request.node.get_closest_marker("real_model_cost_fetcher"):
        return

    async def _idle(self: Any) -> None:
        return None

    monkeypatch.setattr(
        "phoenix.server.daemons.model_cost_manifest_fetcher.ModelCostManifestFetcher._run",
        _idle,
    )


_DERIVE_ENCRYPTION_KEY = EncryptionService._derive_encryption_key
_MEMOIZED_ENCRYPTION_KEYS: dict[str, bytes] = {}


def _memoized_encryption_key(secret: Optional[SecretStr]) -> bytes:
    plaintext = secret.get_secret_value() if secret is not None else ""
    if plaintext not in _MEMOIZED_ENCRYPTION_KEYS:
        _MEMOIZED_ENCRYPTION_KEYS[plaintext] = _DERIVE_ENCRYPTION_KEY(secret)
    return _MEMOIZED_ENCRYPTION_KEYS[plaintext]


@pytest.fixture(autouse=True)
def _memoized_key_derivation(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Memoize deterministic PBKDF2 derivation per worker to avoid repeated key stretching.

    Tests of key derivation must opt out with ``@pytest.mark.real_key_derivation``.
    """
    if request.node.get_closest_marker("real_key_derivation"):
        return

    monkeypatch.setattr(
        EncryptionService, "_derive_encryption_key", staticmethod(_memoized_encryption_key)
    )


_GraphQLExtensions = Iterable[Union[type[SchemaExtension], Callable[[], SchemaExtension]]]
_MEMOIZED_GRAPHQL_SCHEMAS: dict[tuple[Any, ...], strawberry.Schema] = {}


def _graphql_extension_key(extension: Any) -> object:
    # Extension classes identify themselves. The app passes its other
    # extensions as lambdas built fresh per app; two such lambdas are
    # equivalent when they share code, defaults, and captured values.
    if isinstance(extension, type):
        return extension
    code = getattr(extension, "__code__", None)
    if code is None:
        return extension
    captured = tuple(cell.cell_contents for cell in (extension.__closure__ or ()))
    return (code, extension.__defaults__, captured)


def _memoized_graphql_schema(extensions: Optional[_GraphQLExtensions] = None) -> strawberry.Schema:
    extension_list = list(extensions or ())
    key = tuple(_graphql_extension_key(extension) for extension in extension_list)
    try:
        schema = _MEMOIZED_GRAPHQL_SCHEMAS.get(key)
    except TypeError:
        return build_graphql_schema(extension_list)
    if schema is None:
        schema = _MEMOIZED_GRAPHQL_SCHEMAS[key] = build_graphql_schema(extension_list)
    return schema


@pytest.fixture(autouse=True)
def _memoized_graphql_schema_build(
    request: FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Building the Strawberry schema converts every type, field, and enum of
    the API into GraphQL core objects, a full pass over the API per app. The
    schema is a pure function of the extension list, so the worker memoizes
    it per list: every app after the worker's first reuses the same schema
    object. A test that needs its own schema opts out with
    ``@pytest.mark.real_graphql_schema_build``."""
    if request.node.get_closest_marker("real_graphql_schema_build"):
        return

    monkeypatch.setattr("phoenix.server.app.build_graphql_schema", _memoized_graphql_schema)


_BUILD_FASTAPI_TYPE_ADAPTER = fastapi_v2.ModelField.__post_init__
_MEMOIZED_FASTAPI_TYPE_ADAPTERS: dict[tuple[Any, ...], TypeAdapter[Any]] = {}
# A few annotations FastAPI rebuilds per app never compare equal, so the
# cache is bounded rather than left to grow with every app in the worker.
_FASTAPI_TYPE_ADAPTER_CACHE_LIMIT = 4096
# Everything on a pydantic FieldInfo that can change the adapter it yields.
_FIELD_INFO_ATTRIBUTES = (
    "default",
    "default_factory",
    "alias",
    "alias_priority",
    "validation_alias",
    "serialization_alias",
    "title",
    "field_title_generator",
    "description",
    "examples",
    "exclude",
    "exclude_if",
    "discriminator",
    "deprecated",
    "json_schema_extra",
    "frozen",
    "validate_default",
    "repr",
    "init",
    "init_var",
    "kw_only",
)


def _by_value_or_repr(value: Any) -> str | tuple[type, object]:
    # Hashable values key by type and equality, which for classes and
    # callables is identity, so same-named types and same-named factories
    # stay apart and 0, 0.0, and False do not collide. Unhashable values
    # such as lists and dicts key by repr.
    try:
        hash(value)
    except TypeError:
        return repr(value)
    return (type(value), value)


def _fastapi_type_adapter_key(field: fastapi_v2.ModelField) -> tuple[Any, ...]:
    info = field.field_info
    return (
        field.mode,
        _by_value_or_repr(info.annotation),
        repr(info.metadata),
        *(_by_value_or_repr(getattr(info, name, None)) for name in _FIELD_INFO_ATTRIBUTES),
        repr(field.config),
    )


def _memoized_fastapi_model_field_post_init(self: fastapi_v2.ModelField) -> None:
    key = _fastapi_type_adapter_key(self)
    adapter = _MEMOIZED_FASTAPI_TYPE_ADAPTERS.get(key)
    if adapter is None:
        _BUILD_FASTAPI_TYPE_ADAPTER(self)
        if len(_MEMOIZED_FASTAPI_TYPE_ADAPTERS) < _FASTAPI_TYPE_ADAPTER_CACHE_LIMIT:
            _MEMOIZED_FASTAPI_TYPE_ADAPTERS[key] = self._type_adapter
    else:
        self._type_adapter = adapter


@pytest.fixture(autouse=True)
def _memoized_fastapi_type_adapters(
    request: FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """FastAPI rebuilds every route for each app that includes its router, and
    each route's parameters and response model become ModelFields whose
    ``__post_init__`` builds a pydantic TypeAdapter, a core schema generated
    per field per app. An adapter is a pure function of the field's mode,
    annotation, FieldInfo, and config, and is stateless once built, so the
    worker memoizes them: every app after the worker's first reuses them. A
    test that needs fresh adapters opts out with
    ``@pytest.mark.real_fastapi_type_adapters``."""
    if request.node.get_closest_marker("real_fastapi_type_adapters"):
        return

    monkeypatch.setattr(
        fastapi_v2.ModelField, "__post_init__", _memoized_fastapi_model_field_post_init
    )


# The auth router is left out: its builder reads environment flags at
# construction, so it is not a function of its arguments alone.
_ROUTER_BUILDER_NAMES = (
    "create_v1_router",
    "create_client_errors_router",
    "create_agents_router",
    "create_legacy_agents_router",
)
_REAL_ROUTER_BUILDERS: dict[str, Callable[..., APIRouter]] = {
    name: getattr(server_app, name) for name in _ROUTER_BUILDER_NAMES
}
_MEMOIZED_ROUTERS: dict[tuple[Any, ...], APIRouter] = {}


def _memoized_router_builder(name: str) -> Callable[..., APIRouter]:
    build = _REAL_ROUTER_BUILDERS[name]

    def memoized(*args: Any, **kwargs: Any) -> APIRouter:
        key = (name, args, tuple(sorted(kwargs.items())))
        router = _MEMOIZED_ROUTERS.get(key)
        if router is None:
            router = _MEMOIZED_ROUTERS[key] = build(*args, **kwargs)
        return router

    return memoized


@pytest.fixture(autouse=True)
def _memoized_app_routers(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """``create_app`` builds the v1, agents, and legacy-agents routers per
    app from a flag, and building a router registers every route, inspecting
    its signature and modelling its fields before the app even includes it.
    Each of those routers is a pure function of its flag, and including one
    records it on the app without mutating it, so the worker memoizes each
    builder per argument list: every app after the worker's first reuses the
    routers. A test that needs its own routers opts out with
    ``@pytest.mark.real_app_routers``."""
    if request.node.get_closest_marker("real_app_routers"):
        return

    for name in _ROUTER_BUILDER_NAMES:
        monkeypatch.setattr(server_app, name, _memoized_router_builder(name))


# The name route registration resolves at call time; looked up through the
# module so a FastAPI release that drops it fails here, at import.
_BUILD_FASTAPI_DEPENDANT: Callable[..., Dependant] = vars(fastapi_routing)["get_dependant"]
_MEMOIZED_FASTAPI_DEPENDANTS: dict[tuple[Any, ...], Dependant] = {}
_FASTAPI_DEPENDANT_CACHE_LIMIT = 4096
# The list-valued fields of a Dependant. FastAPI inserts a route's own
# dependencies into the list it gets back, so a memoized dependant is handed
# out as a copy whose lists are its own.
_DEPENDANT_LIST_FIELDS = tuple(
    field.name for field in fields(Dependant) if field.default_factory is list
)


class _ByIdentity:
    """A dictionary key that stands for one object, compared by identity, so
    two callables that happen to compare equal do not share an entry."""

    __slots__ = ("obj",)

    def __init__(self, obj: Any) -> None:
        self.obj = obj

    def __hash__(self) -> int:
        return id(self.obj)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _ByIdentity) and other.obj is self.obj


_SHARED_ROUTER_ENDPOINT_IDS: dict[int, set[int]] = {}


def _shared_router_endpoint_ids() -> set[int]:
    """The identities of every endpoint on a memoized router, recomputed when
    a router is added to the memo."""
    count = len(_MEMOIZED_ROUTERS)
    if count not in _SHARED_ROUTER_ENDPOINT_IDS:
        ids: set[int] = set()

        def walk(routes: Iterable[Any]) -> None:
            for route in routes:
                nested = getattr(route, "original_router", None)
                if nested is not None:
                    walk(nested.routes)
                elif (endpoint := getattr(route, "endpoint", None)) is not None:
                    ids.add(id(endpoint))

        for router in _MEMOIZED_ROUTERS.values():
            walk(router.routes)
        _SHARED_ROUTER_ENDPOINT_IDS.clear()
        _SHARED_ROUTER_ENDPOINT_IDS[count] = ids
    return _SHARED_ROUTER_ENDPOINT_IDS[count]


def _is_memoizable_endpoint(call: Callable[..., Any]) -> bool:
    # An endpoint recurs across apps when it is a function defined at module
    # or class level, or when it belongs to a router the worker shares. A
    # function created per app, such as the handlers a GraphQL router builds
    # for each instance, is new every time, and caching its analysis would
    # only retain the app it closes over.
    if isinstance(call, FunctionType) and "<locals>" not in call.__qualname__:
        return True
    return id(call) in _shared_router_endpoint_ids()


def _memoized_fastapi_dependant(
    *,
    path: str,
    call: Callable[..., Any],
    name: Optional[str] = None,
    own_oauth_scopes: Optional[list[str]] = None,
    parent_oauth_scopes: Optional[list[str]] = None,
    use_cache: bool = True,
    scope: Optional[Literal["function", "request"]] = None,
) -> Dependant:
    build = partial(
        _BUILD_FASTAPI_DEPENDANT,
        path=path,
        call=call,
        name=name,
        own_oauth_scopes=own_oauth_scopes,
        parent_oauth_scopes=parent_oauth_scopes,
        use_cache=use_cache,
        scope=scope,
    )
    if not _is_memoizable_endpoint(call):
        return build()
    key = (
        path,
        _ByIdentity(call),
        name,
        tuple(own_oauth_scopes or ()),
        tuple(parent_oauth_scopes or ()),
        use_cache,
        scope,
    )
    dependant = _MEMOIZED_FASTAPI_DEPENDANTS.get(key)
    if dependant is None:
        dependant = build()
        if len(_MEMOIZED_FASTAPI_DEPENDANTS) < _FASTAPI_DEPENDANT_CACHE_LIMIT:
            _MEMOIZED_FASTAPI_DEPENDANTS[key] = dependant
    handed_out = copy(dependant)
    for list_field in _DEPENDANT_LIST_FIELDS:
        setattr(handed_out, list_field, list(getattr(dependant, list_field)))
    return handed_out


@pytest.fixture(autouse=True)
def _memoized_fastapi_dependants(request: FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Registering a route has FastAPI analyze the endpoint's dependencies:
    it inspects the signature, classifies every parameter, and models each
    one, recursively through sub-dependencies. With the type adapters memoized
    this analysis is what remains of route registration, and FastAPI repeats
    it for every app that includes the route. The analysis is a pure function
    of the endpoint, path, and scopes, so the worker memoizes it for
    endpoints defined at module or class level and hands each app a copy with
    its own lists. A test that needs the app's routes analyzed fresh opts out
    with ``@pytest.mark.real_fastapi_dependants``."""
    if request.node.get_closest_marker("real_fastapi_dependants"):
        return

    monkeypatch.setattr(fastapi_routing, "get_dependant", _memoized_fastapi_dependant)


@pytest.fixture(autouse=True)
def _widened_app_lifespan_budgets(monkeypatch: pytest.MonkeyPatch) -> None:
    """asgi_lifespan's default five-second budgets are routinely exceeded by
    app startup under full worker contention: setups measure eight seconds and
    more at the tail of the suite. Several test modules construct
    LifespanManager directly, so the default is widened once here; explicit
    arguments still win, and the per-test timeout bounds a genuine hang."""
    original = LifespanManager.__init__

    def widened(self: Any, app: Any, *args: Any, **kwargs: Any) -> None:
        if not args:
            kwargs.setdefault("startup_timeout", 30)
            kwargs.setdefault("shutdown_timeout", 30)
        original(self, app, *args, **kwargs)

    monkeypatch.setattr(LifespanManager, "__init__", widened)


def pytest_collection_modifyitems(config: Config, items: list[Any]) -> None:
    db = config.getoption("--db")
    if db == "sqlite":
        skip_marker = pytest.mark.skip(reason="Skipping Postgres tests (--db sqlite)")
        for item in items:
            if item.get_closest_marker("postgres_only") is not None:
                item.add_marker(skip_marker)
                continue
            if "dialect" in item.fixturenames:
                if "postgresql" in item.callspec.params.values():
                    item.add_marker(skip_marker)
    elif db == "postgresql":
        skip_marker = pytest.mark.skip(reason="Skipping SQLite tests (--db postgresql)")
        for item in items:
            if "dialect" in item.fixturenames:
                if "sqlite" in item.callspec.params.values():
                    item.add_marker(skip_marker)


@pytest.fixture
def pydantic_version() -> Literal["v1", "v2"]:
    raw_version = version("pydantic")
    major_version = int(raw_version.split(".")[0])
    if major_version == 1:
        return "v1"
    if major_version == 2:
        return "v2"
    raise ValueError(f"Cannot parse pydantic version: {raw_version}")


@pytest.fixture
def openai_api_key(monkeypatch: pytest.MonkeyPatch) -> str:
    api_key = "sk-0123456789"
    monkeypatch.setenv("OPENAI_API_KEY", api_key)
    return api_key


@pytest.fixture
def anthropic_api_key(monkeypatch: pytest.MonkeyPatch) -> str:
    api_key = "sk-0123456789"
    monkeypatch.setenv("ANTHROPIC_API_KEY", api_key)
    return api_key


def _start_high_volume_ids_at_int_min(connection: sqlalchemy.Connection) -> None:
    # PostgreSQL deployments start these ids just above the INT4 minimum (revision
    # 8bdef5900d66), so tests must not assume the ids are positive.
    first_id = models.SPAN_ROWID_FLOOR + 1
    for table_name in ("traces", "spans", "project_sessions"):
        connection.execute(
            sqlalchemy.text(
                f"ALTER SEQUENCE {table_name}_id_seq"
                f" MINVALUE {first_id} START WITH {first_id} RESTART"
            )
        )


@pytest.fixture(scope="session")
def _postgresql_template_db(postgresql_proc: Any) -> Iterator[str]:
    """Create a template database with the full schema once per session.

    Per-test databases are cloned from this template via CREATE DATABASE ... TEMPLATE,
    which is a fast file-copy at the PG level (~5ms) instead of running create_all DDL
    (~30-44ms) per test.
    """

    template_name = f"phoenix_template_{os.getpid()}"
    janitor = DatabaseJanitor(
        user=postgresql_proc.user,
        host=postgresql_proc.host,
        port=postgresql_proc.port,
        version=postgresql_proc.version,
        dbname=template_name,
        password=postgresql_proc.password or None,
    )
    janitor.init()
    sync_url = URL.create(
        "postgresql+psycopg",
        username=postgresql_proc.user,
        password=postgresql_proc.password or None,
        host=postgresql_proc.host,
        port=postgresql_proc.port,
        database=template_name,
    )
    sync_engine = sqlalchemy.create_engine(sync_url)
    models.Base.metadata.create_all(sync_engine)
    with sync_engine.begin() as connection:
        _start_high_volume_ids_at_int_min(connection)
    sync_engine.dispose()
    async_url = URL.create(
        "postgresql+asyncpg",
        username=postgresql_proc.user,
        password=postgresql_proc.password or None,
        host=postgresql_proc.host,
        port=postgresql_proc.port,
        database=template_name,
    )
    _seed_template_database(lambda: aio_postgresql_engine(async_url, migrate=False), "postgresql")
    yield template_name
    janitor.drop()


@pytest.fixture(scope="function")
async def postgresql_engine(
    request: SubRequest,
    postgresql_proc: Any,
    _postgresql_template_db: str,
) -> AsyncIterator[AsyncEngine]:
    # A pristine database is created from scratch with the schema only,
    # instead of cloned from the seeded template.
    pristine = request.node.get_closest_marker("pristine_db") is not None
    dbname = f"phoenix_test_{os.getpid()}_{token_hex(4)}"
    janitor = DatabaseJanitor(
        user=postgresql_proc.user,
        host=postgresql_proc.host,
        port=postgresql_proc.port,
        version=postgresql_proc.version,
        dbname=dbname,
        password=postgresql_proc.password or None,
        template_dbname=None if pristine else _postgresql_template_db,
    )
    janitor.init()
    url = URL.create(
        "postgresql+asyncpg",
        username=postgresql_proc.user,
        password=postgresql_proc.password or None,
        host=postgresql_proc.host,
        port=postgresql_proc.port,
        database=dbname,
    )
    engine = aio_postgresql_engine(url, migrate=False)
    if pristine:
        async with engine.begin() as conn:
            await conn.run_sync(models.Base.metadata.create_all)
            await conn.run_sync(_start_high_volume_ids_at_int_min)
    yield engine
    await engine.dispose()
    janitor.drop()


@pytest.fixture(params=["sqlite", "postgresql"])
def dialect(request: SubRequest) -> str:
    return str(request.param)


@pytest.fixture
def sqlalchemy_dialect(dialect: str) -> Dialect:
    if dialect == "sqlite":
        return sqlite.dialect()
    elif dialect == "postgresql":
        return postgresql.dialect()  # type: ignore[no-untyped-call]
    else:
        raise ValueError(f"Unsupported dialect: {dialect}")


def _seed_template_database(make_engine: Callable[[], AsyncEngine], dialect: str) -> None:
    """Run the app's startup seeding once against a template database, so the
    Facilitator every app runs at startup finds its rows already in place and
    each of its steps is a read or a delete that matches nothing. The model
    cost manifest is left out: the suite stubs that step, and a test opts into
    it per app.

    The seeding runs on its own thread with its own event loop, because the
    template fixtures are synchronous and pytest-asyncio owns the calling
    thread's loop."""

    async def skip_model_costs(db: DbSessionFactory) -> None:
        return None

    async def seed() -> None:
        engine = make_engine()
        try:
            db = DbSessionFactory(db=_db(engine), dialect=dialect)
            with pytest.MonkeyPatch.context() as mp:
                mp.setattr("phoenix.db.facilitator._ensure_model_costs", skip_model_costs)
                await Facilitator(db=db)()
        finally:
            await engine.dispose()

    failure: list[BaseException] = []

    def run() -> None:
        try:
            asyncio.run(seed())
        except BaseException as exc:
            failure.append(exc)

    thread = threading.Thread(target=run, name=f"seed-{dialect}-template")
    thread.start()
    thread.join()
    if failure:
        raise failure[0]


def _named_memory_sqlite_engine(uri: str) -> AsyncEngine:
    """An async engine on a named shared-cache in-memory SQLite database."""

    def async_creator() -> aiosqlite.Connection:
        conn = aiosqlite.Connection(
            lambda: sqlean.connect(uri, uri=True),
            iter_chunk_size=64,
        )
        # aiosqlite>=0.22 moved the worker to Connection._thread; SQLAlchemy's
        # aiosqlite dialect daemonizes it only when it creates the connection
        # itself, not when an async_creator is used.
        conn._thread.daemon = True
        return conn

    engine = create_async_engine(
        url="sqlite+aiosqlite://",
        async_creator=async_creator,
        poolclass=StaticPool,
        json_serializer=_json_serializer,
    )
    sqlalchemy.event.listen(engine.sync_engine, "connect", set_sqlite_pragma)
    configure_sqlite_transactions(engine)
    return engine


@pytest.fixture(scope="session")
def _sqlite_schema_db() -> Iterator[str]:
    """Create and seed the schema once per session in a named in-memory
    SQLite database."""
    db_name = f"phoenix_test_{os.getpid()}"
    uri = f"file:{db_name}?mode=memory&cache=shared"
    # Keeper connection keeps the named in-memory DB alive for the session
    keeper = sqlean.connect(uri, uri=True)
    sync_engine = sqlalchemy.create_engine(
        "sqlite://",
        creator=lambda: sqlean.connect(uri, uri=True),
    )
    models.Base.metadata.create_all(sync_engine)
    _seed_template_database(lambda: _named_memory_sqlite_engine(uri), "sqlite")
    yield db_name
    sync_engine.dispose()
    keeper.close()


@pytest.fixture(scope="function")
async def sqlite_engine(
    request: SubRequest,
    tmp_path_factory: TempPathFactory,
    _sqlite_schema_db: str,
) -> AsyncIterator[AsyncEngine]:
    config = request.config
    if config.getoption("--sqlite-on-disk"):
        # Fall back to per-test DB for on-disk debugging
        url = URL.create("sqlite+aiosqlite")
        db_file = tmp_path_factory.mktemp("sqlite") / f"_{token_hex(8)}.db"
        print(f"SQLite file: {db_file}")
        url = url.set(database=str(db_file))
        engine = aio_sqlite_engine(url, migrate=False)
        async with engine.begin() as conn:
            await conn.run_sync(models.Base.metadata.drop_all)
            await conn.run_sync(models.Base.metadata.create_all)
        if not request.node.get_closest_marker("pristine_db"):
            _seed_template_database(lambda: aio_sqlite_engine(url, migrate=False), "sqlite")
        yield engine
        await engine.dispose()
    elif request.node.get_closest_marker("pristine_db"):
        # A private, unseeded database: the schema only.
        uri = f"file:phoenix_pristine_{os.getpid()}_{token_hex(4)}?mode=memory&cache=shared"
        keeper = sqlean.connect(uri, uri=True)
        sync_engine = sqlalchemy.create_engine(
            "sqlite://", creator=lambda: sqlean.connect(uri, uri=True)
        )
        models.Base.metadata.create_all(sync_engine)
        engine = _named_memory_sqlite_engine(uri)
        yield engine
        await engine.dispose()
        sync_engine.dispose()
        keeper.close()
    else:
        db_name = _sqlite_schema_db
        uri = f"file:{db_name}?mode=memory&cache=shared"
        engine = _named_memory_sqlite_engine(uri)
        yield engine
        await engine.dispose()


@pytest.fixture(scope="function")
async def _sqlite_test_conn(
    sqlite_engine: AsyncEngine,
) -> AsyncIterator[AsyncConnection]:
    """Open a connection with a SAVEPOINT so each test's data is rolled back."""
    conn = await sqlite_engine.connect()
    txn = await conn.begin()
    await conn.begin_nested()
    yield conn
    # Roll back the outer transaction to undo all data changes, including
    # any nested SAVEPOINTs that may have been released or rolled back during the test.
    # Wrap in try/except because error-path tests may leave the connection in a
    # closed or otherwise unusable state.
    try:
        if txn.is_active:
            await txn.rollback()
    except Exception:
        pass
    try:
        await conn.close()
    except Exception:
        pass


def _serialized(
    factory: Callable[[], contextlib.AbstractAsyncContextManager[AsyncSession]],
) -> Callable[[], contextlib.AbstractAsyncContextManager[AsyncSession]]:
    """Give sessions exclusive use of the connection these fixtures share.

    Tests bind every session to one `AsyncConnection` held open under a
    transaction and savepoint, so a test rolls back wholesale. Concurrent
    sessions would then interleave transaction boundaries on a connection none
    of them owns, and one rollback would remove a savepoint another still
    needs.

    Production shares nothing: its pool hands out a connection per checkout, so
    the serialisation belongs to the fixture that creates the sharing.
    """
    lock = asyncio.Lock()

    @contextlib.asynccontextmanager
    async def serialized() -> AsyncIterator[AsyncSession]:
        async with lock:
            async with factory() as session:
                yield session

    return serialized


@pytest.fixture(scope="function")
def db(
    request: SubRequest,
    dialect: str,
) -> DbSessionFactory:
    if dialect == "sqlite":
        conn = request.getfixturevalue("_sqlite_test_conn")
        return DbSessionFactory(db=_serialized(_db(conn)), dialect=dialect)
    elif dialect == "postgresql":
        engine = request.getfixturevalue("postgresql_engine")
        return DbSessionFactory(db=_db(engine), dialect=dialect)
    else:
        raise ValueError(f"Unknown db fixture: {dialect}")


@pytest.fixture
async def synced_builtin_evaluators(db: DbSessionFactory) -> None:
    """Ensure builtin evaluators are synced to the database.

    Tests that directly create DatasetEvaluators referencing builtin evaluators
    should use this fixture to ensure the builtin evaluators exist in the database.
    """
    from phoenix.server.evaluators.services.builtin_sync import sync_builtin_evaluators

    await sync_builtin_evaluators(db)


@pytest.fixture
async def project(db: DbSessionFactory) -> None:
    project = models.Project(name="test_project")
    async with db() as session:
        session.add(project)


@pytest.fixture
async def app(
    db: DbSessionFactory,
) -> AsyncIterator[FastAPI]:
    async with contextlib.AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_online_eval_daemons())
        await stack.enter_async_context(patch_grpc_server())
        yield create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
        )


@pytest.fixture
async def asgi_app(app: FastAPI) -> AsyncIterator[ASGIApp]:
    async with LifespanManager(app) as manager:
        yield manager.app


@pytest.fixture
def redactor(app: FastAPI, asgi_app: ASGIApp) -> Redactor:
    assert asgi_app is not None
    redactor = getattr(app.state, "redactor", None)
    assert isinstance(redactor, Redactor)
    return redactor


@pytest.fixture
def httpx_client(
    asgi_app: ASGIApp,
) -> httpx2.AsyncClient:
    asgi_transport = httpx2.ASGITransport(app=asgi_app)
    return httpx2.AsyncClient(transport=asgi_transport, base_url="http://test")


@pytest.fixture
def webhooks_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Turns webhooks on in an app built after it, so request it with `usefixtures`.

    The app's delivery worker does not start: it would resolve and dial the receivers' hosts.
    Tests of the worker drive it directly with a fake network."""
    monkeypatch.setenv(ENV_PHOENIX_WEBHOOKS_ENABLED, "true")
    for name in ("__aenter__", "__aexit__"):
        monkeypatch.setattr(DeliveryWorker, name, _no_op)


@pytest.fixture
async def auth_app(db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FastAPI]:
    """An app with authentication enabled and an admin secret set; `admin_secret_client` runs it."""
    secret = token_hex(32)
    monkeypatch.setenv(ENV_PHOENIX_SECRET, secret)
    monkeypatch.setenv(ENV_PHOENIX_ADMIN_SECRET, token_hex(32))
    async with contextlib.AsyncExitStack() as stack:
        await stack.enter_async_context(patch_dml_event_handler())
        await stack.enter_async_context(patch_online_eval_daemons())
        await stack.enter_async_context(patch_grpc_server())
        yield create_app(
            db=db,
            authentication_enabled=True,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
            secret=SecretStr(secret),
        )


@pytest.fixture
async def admin_secret_client(auth_app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    """A client of the running `auth_app` that authenticates with the admin secret."""
    async with LifespanManager(auth_app) as manager:
        yield httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=manager.app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {os.environ[ENV_PHOENIX_ADMIN_SECRET]}"},
        )


@pytest.fixture
def gql_client(httpx_client: httpx2.AsyncClient) -> Iterator[AsyncGraphQLClient]:
    yield AsyncGraphQLClient(httpx_client)


@pytest.fixture
def acall(loop: AbstractEventLoop) -> Callable[..., Awaitable[Any]]:
    return lambda f, *_, **__: loop.run_in_executor(None, partial(f, *_, **__))


@contextlib.asynccontextmanager
async def patch_grpc_server() -> AsyncIterator[None]:
    cls = GrpcServer
    original = cls.__init__
    name = original.__name__
    changes = {"disabled": True}
    setattr(cls, name, lambda *_, **__: original(*_, **{**__, **changes}))
    yield
    setattr(cls, name, original)


class TestBulkInserter(BulkInserter):
    __test__ = False

    async def __aenter__(
        self,
    ) -> tuple[
        Callable[..., Awaitable[None]],
        Callable[[Span, str], Awaitable[None]],
        Callable[[DataManipulation], None],
    ]:
        if self._spans:
            await self._insert_spans(len(self._spans))
        # Return the overridden methods
        return (
            self._enqueue_annotations_immediate,
            self._queue_span_immediate,
            self._enqueue_operation_immediate,
        )

    async def __aexit__(self, *args: Any) -> None:
        # No background tasks to cancel
        pass

    async def _enqueue_annotations_immediate(self, *items: Any) -> None:
        # Process items immediately
        await self._queue_inserters.enqueue(*items)
        async for event in self._queue_inserters.insert():
            self._event_queue.put(event)

    def _enqueue_operation_immediate(self, operation: DataManipulation) -> None:
        raise NotImplementedError

    async def _queue_span_immediate(self, span: Span, project_name: str) -> None:
        self._spans.append((span, project_name))
        await self._insert_spans(1)


@contextlib.asynccontextmanager
async def patch_dml_event_handler() -> AsyncIterator[None]:
    """Run the app without the DML event daemon or the caches it invalidates.

    The daemon answers writes by querying the database from a background task.
    Tests bind every session to one connection under a savepoint, so a query
    cancelled at shutdown invalidates the connection the test still needs.
    Events still reach ``put`` for tests that assert on them. Without the
    daemon the summary caches would never invalidate, so they are dropped and
    every read goes to the database.
    """
    cls = DmlEventHandler
    originals = {name: getattr(cls, name) for name in ("__aenter__", "__aexit__")}
    for name in originals:
        setattr(cls, name, _no_op)
    cache_name = "CacheForDataLoaders"
    cache_factory = getattr(server_app, cache_name)
    setattr(server_app, cache_name, lambda: None)
    try:
        yield
    finally:
        for name, original in originals.items():
            setattr(cls, name, original)
        setattr(server_app, cache_name, cache_factory)


async def _no_op(*_: Any, **__: Any) -> None:
    pass


@contextlib.asynccontextmanager
async def patch_online_eval_daemons() -> AsyncIterator[None]:
    """Run the app without its online-evaluation producers and consumers.

    Like the DML event daemon, they query the database from background tasks, and a
    query cancelled at shutdown invalidates the one connection a test's sessions
    share. Tests of the daemons themselves drive them directly instead.
    """
    classes = (SpanEvaluationProducer, EvaluationConsumer, SweepingEvaluationProducer)
    names = ("__aenter__", "__aexit__")
    # All three inherit both methods from DaemonTask; shadowing them per class
    # leaves every other daemon running as before.
    for cls in classes:
        for name in names:
            setattr(cls, name, _no_op)
    try:
        yield
    finally:
        for cls in classes:
            for name in names:
                delattr(cls, name)


@pytest.fixture
def fake() -> Faker:
    return Faker()


@pytest.fixture
def rand_span_id() -> Iterator[str]:
    def _(seen: set[str]) -> Iterator[str]:
        while True:
            span_id = getrandbits(64).to_bytes(8, "big").hex()
            if span_id not in seen:
                seen.add(span_id)
                yield span_id

    return _(set())


@pytest.fixture
def rand_trace_id() -> Iterator[str]:
    def _(seen: set[str]) -> Iterator[str]:
        while True:
            span_id = getrandbits(128).to_bytes(16, "big").hex()
            if span_id not in seen:
                seen.add(span_id)
                yield span_id

    return _(set())


@pytest.fixture
def custom_vcr(request: FixtureRequest) -> CustomVCR:
    return CustomVCR(request)


@pytest.fixture
async def empty_dataset(db: DbSessionFactory) -> None:
    """
    A dataset with three versions, where two examples are added, patched, then deleted
    """
    async with db() as session:
        dataset = models.Dataset(
            id=1,
            name="empty dataset",
            description="emptied after two revisions",
            metadata_={},
        )
        session.add(dataset)
        await session.flush()

        dataset_version_1 = models.DatasetVersion(
            id=1,
            dataset_id=1,
            description="data gets added",
            metadata_={"info": "gotta get some test data somewhere"},
        )
        session.add(dataset_version_1)
        await session.flush()

        example_1 = models.DatasetExample(
            id=1,
            dataset_id=1,
        )
        session.add(example_1)
        await session.flush()

        example_2 = models.DatasetExample(
            id=2,
            dataset_id=1,
        )
        session.add(example_2)
        await session.flush()

        example_1_revision_1 = models.DatasetExampleRevision(
            id=1,
            dataset_example_id=1,
            dataset_version_id=1,
            input={"in": "foo"},
            output={"out": "bar"},
            metadata_={"info": "first revision"},
            revision_kind="CREATE",
        )
        session.add(example_1_revision_1)
        await session.flush()

        example_2_revision_1 = models.DatasetExampleRevision(
            id=2,
            dataset_example_id=2,
            dataset_version_id=1,
            input={"in": "foofoo"},
            output={"out": "barbar"},
            metadata_={"info": "first revision"},
            revision_kind="CREATE",
        )
        session.add(example_2_revision_1)
        await session.flush()

        dataset_version_2 = models.DatasetVersion(
            id=2,
            dataset_id=1,
            description="data gets patched",
            metadata_={"info": "all caps patch"},
        )
        session.add(dataset_version_2)
        await session.flush()

        example_1_revision_2 = models.DatasetExampleRevision(
            id=3,
            dataset_example_id=1,
            dataset_version_id=2,
            input={"in": "FOO"},
            output={"out": "BAR"},
            metadata_={"info": "all caps revision"},
            revision_kind="PATCH",
        )
        session.add(example_1_revision_2)
        await session.flush()

        example_2_revision_2 = models.DatasetExampleRevision(
            id=4,
            dataset_example_id=2,
            dataset_version_id=2,
            input={"in": "FOOFOO"},
            output={"out": "BARBAR"},
            metadata_={"info": "all caps revision"},
            revision_kind="PATCH",
        )
        session.add(example_2_revision_2)
        await session.flush()

        dataset_version_3 = models.DatasetVersion(
            id=3,
            dataset_id=1,
            description="data gets deleted",
            metadata_={"info": "all gone"},
        )
        session.add(dataset_version_3)
        await session.flush()

        example_1_revision_3 = models.DatasetExampleRevision(
            id=5,
            dataset_example_id=1,
            dataset_version_id=3,
            input={},
            output={},
            metadata_={"info": "all caps revision"},
            revision_kind="DELETE",
        )
        session.add(example_1_revision_3)
        await session.flush()

        example_2_revision_3 = models.DatasetExampleRevision(
            id=6,
            dataset_example_id=2,
            dataset_version_id=3,
            input={},
            output={},
            metadata_={"info": "all caps revision"},
            revision_kind="DELETE",
        )
        session.add(example_2_revision_3)
        await session.flush()


@pytest.fixture
async def correctness_llm_evaluator(db: DbSessionFactory) -> models.LLMEvaluator:
    """
    An LLM evaluator that assesses correctness.
    """
    async with db() as session:
        evaluator_name = Identifier("correctness-evaluator")
        prompt = models.Prompt(
            name=Identifier("correctness-prompt"),
            description="Prompt for correctness evaluation",
            prompt_versions=[
                models.PromptVersion(
                    template_type=PromptTemplateType.CHAT,
                    template_format=PromptTemplateFormat.MUSTACHE,
                    template=PromptChatTemplate(
                        type="chat",
                        messages=[
                            PromptMessage(
                                role="system",
                                content="You are an evaluator that assesses the correctness of outputs.",
                            ),
                            PromptMessage(
                                role="user",
                                content="Input: {{input}}\n\nOutput: {{output}}\n\nIs this output correct?",
                            ),
                        ],
                    ),
                    invocation_parameters=PromptOpenAIInvocationParameters(
                        type="openai", openai=PromptOpenAIInvocationParametersContent()
                    ),
                    tools=PromptTools(
                        type="tools",
                        tools=[
                            PromptToolFunction(
                                type="function",
                                function=PromptToolFunctionDefinition(
                                    name="correctness",
                                    description="evaluates the correctness of the output",
                                    parameters={
                                        "type": "object",
                                        "properties": {
                                            "label": {
                                                "type": "string",
                                                "enum": ["correct", "incorrect"],
                                                "description": "correctness",
                                            },
                                        },
                                        "required": ["label"],
                                    },
                                ),
                            )
                        ],
                        tool_choice=PromptToolChoiceOneOrMore(type="one_or_more"),
                    ),
                    response_format=None,
                    model_provider=ModelProvider.OPENAI,
                    model_name="gpt-4o",
                    metadata_={},
                )
            ],
        )
        llm_evaluator = models.LLMEvaluator(
            name=evaluator_name,
            description="evaluates the correctness of the output",
            kind="LLM",
            output_configs=[
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name="correctness",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    description="correctness evaluation",
                    values=[
                        CategoricalAnnotationValue(label="correct", score=1.0),
                        CategoricalAnnotationValue(label="incorrect", score=0.0),
                    ],
                )
            ],
            prompt=prompt,
        )
        session.add(llm_evaluator)
        await session.flush()
        return llm_evaluator


@pytest.fixture
async def assign_correctness_llm_evaluator_to_dataset(
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> Callable[[int], Awaitable[models.DatasetEvaluators]]:
    """
    Factory fixture to assign the correctness LLM evaluator to a dataset.
    Reuses the correctness_llm_evaluator fixture.
    """

    async def _assign_correctness_llm_evaluator_to_dataset(
        dataset_id: int,
    ) -> models.DatasetEvaluators:
        dataset_evaluator = models.DatasetEvaluators(
            dataset_id=dataset_id,
            evaluator_id=correctness_llm_evaluator.id,
            name=correctness_llm_evaluator.name,
            input_mapping=InputMapping(
                literal_mapping={},
                path_mapping={"input": "$.input", "output": "$.output"},
            ),
            output_configs=None,
            project=models.Project(
                name="correctness-evaluator-project",
                description="Project for llm evaluator",
            ),
        )
        async with db() as session:
            session.add(dataset_evaluator)
        return dataset_evaluator

    return _assign_correctness_llm_evaluator_to_dataset


@pytest.fixture
async def assign_exact_match_builtin_evaluator_to_dataset(
    db: DbSessionFactory,
    synced_builtin_evaluators: None,
) -> Callable[..., Awaitable[models.DatasetEvaluators]]:
    async def _assign_exact_match_builtin_evaluator_to_dataset(
        dataset_id: int,
        *,
        name: Optional[Identifier] = None,
        input_mapping: Optional[InputMapping] = None,
        output_configs: Optional[list[OutputConfigType]] = None,
    ) -> models.DatasetEvaluators:
        async with db() as session:
            # Look up the builtin evaluator ID by key from the database
            exact_match_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(
                    models.BuiltinEvaluator.key == "exact_match"
                )
            )
            assert exact_match_id is not None, "ExactMatch builtin evaluator not found in database"

            resolved_name = name if name is not None else Identifier(root="exact-match")
            resolved_mapping = (
                input_mapping
                if input_mapping is not None
                else InputMapping(
                    literal_mapping={"expected": "France"},
                    path_mapping={"actual": "$.output.messages[0].content"},
                )
            )
            resolved_output_configs = output_configs
            if resolved_output_configs is None:
                resolved_output_configs = [
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="exact-match",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="true", score=1.0),
                            CategoricalAnnotationValue(label="false", score=0.0),
                        ],
                    ),
                ]

            dataset_evaluator = models.DatasetEvaluators(
                dataset_id=dataset_id,
                evaluator_id=exact_match_id,
                name=resolved_name,
                input_mapping=resolved_mapping,
                output_configs=resolved_output_configs,
                project=models.Project(
                    name="exact-match-evaluator-project",
                    description="Project for builtin evaluator",
                ),
            )
            session.add(dataset_evaluator)
        return dataset_evaluator

    return _assign_exact_match_builtin_evaluator_to_dataset


@pytest.fixture
async def single_example_dataset(db: DbSessionFactory) -> models.Dataset:
    """
    A dataset with a single example.
    """
    async with db() as session:
        dataset = models.Dataset(name="single-example-dataset", metadata_={})
        session.add(dataset)
        await session.flush()

        version = models.DatasetVersion(dataset_id=dataset.id, metadata_={})
        session.add(version)
        await session.flush()

        example = models.DatasetExample(
            dataset_id=dataset.id,
            created_at=datetime(year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc),
        )
        session.add(example)
        await session.flush()

        revision = models.DatasetExampleRevision(
            dataset_example_id=example.id,
            dataset_version_id=version.id,
            input={"city": "Paris"},
            output={"country": "France"},
            metadata_={},
            revision_kind="CREATE",
        )
        session.add(revision)
        await session.flush()

    return dataset


@pytest.fixture
async def seed_languages(db: DbSessionFactory) -> None:
    async with db() as session:
        await sync_languages(session)


@pytest.fixture
async def seed_sandbox_providers(
    db: DbSessionFactory,
    seed_languages: None,
) -> None:
    async with db() as session:
        await sync_sandbox_providers(session, SANDBOX_ADAPTER_METADATA)


@pytest.fixture
async def sandbox_config(
    db: DbSessionFactory,
    seed_sandbox_providers: None,
) -> models.SandboxConfig:
    async with db() as session:
        provider = await session.scalar(
            select(models.SandboxProvider).where(models.SandboxProvider.backend_type == "WASM")
        )
        assert provider is not None, (
            "WASM sandbox provider not found; ensure seed_sandbox_providers ran"
        )
        config = models.SandboxConfig(
            backend_type=provider.backend_type,
            language="PYTHON",
            name=Identifier("test-sandbox-config"),
            description="Fixture sandbox config for tests",
            config={},
            timeout=30,
        )
        session.add(config)
        await session.flush()
        return config
