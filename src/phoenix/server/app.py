import asyncio
import contextlib
import importlib
import json
import logging
import mimetypes
import os
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import cached_property, partial
from pathlib import Path
from types import MethodType
from typing import (
    TYPE_CHECKING,
    Any,
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
    NamedTuple,
    Optional,
    Protocol,
    Sequence,
    TypedDict,
    Union,
    cast,
)
from urllib.parse import urlparse

import grpc
import strawberry
from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.telemetry import TelemetryConfig
from fastapi.utils import is_body_allowed_for_status_code
from grpc.aio import ServerInterceptor
from grpc_interceptor import AsyncServerInterceptor
from opentelemetry import trace as otel_trace
from pydantic import SecretStr
from pydantic_ai.mcp import MCPToolset
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from starlette.datastructures import URL
from starlette.datastructures import State as StarletteState
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates
from starlette.types import ASGIApp, Receive, Scope, Send, StatefulLifespan
from strawberry.extensions import MaxAliasesLimiter, QueryDepthLimiter, SchemaExtension
from strawberry.fastapi import GraphQLRouter
from strawberry.subscriptions import MULTIPART_SUBSCRIPTION_PROTOCOL
from typing_extensions import TypeAlias, override

from phoenix.config import (
    DEFAULT_PROJECT_NAME,
    ENV_PHOENIX_CSRF_TRUSTED_ORIGINS,
    ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS,
    SERVER_DIR,
    OAuth2ClientConfig,
    get_env_agents_mcp_code_mode,
    get_env_allow_external_resources,
    get_env_allowed_providers,
    get_env_allowed_sandbox_providers,
    get_env_csrf_trusted_origins,
    get_env_database_allocated_storage_capacity_gibibytes,
    get_env_database_usage_insertion_blocking_threshold_percentage,
    get_env_disable_agent_assistant,
    get_env_enable_mcp_server,
    get_env_enable_oauth2_authorization_server,
    get_env_fastapi_middleware_paths,
    get_env_gql_extension_paths,
    get_env_grpc_interceptor_paths,
    get_env_grpc_port,
    get_env_host,
    get_env_host_root_path,
    get_env_max_spans_queue_size,
    get_env_mcp_code_mode,
    get_env_model_cost_manifest_url,
    get_env_online_eval_max_evaluator_concurrency,
    get_env_phoenix_agents_disable_bash,
    get_env_port,
    get_env_support_email,
    get_env_webhooks_allowed_hosts,
    get_env_webhooks_enabled,
    verify_server_environment_variables,
)
from phoenix.db import models
from phoenix.db.bulk_inserter import BulkInserter
from phoenix.db.facilitator import Facilitator
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.insertion.types import AnnotationPrecursor
from phoenix.server.agents.capabilities import MintlifyDocsMCPServer
from phoenix.server.api.auth_messages import AUTH_ERROR_MESSAGES, AuthErrorCode
from phoenix.server.api.context import Context, build_context
from phoenix.server.api.dataloaders import CacheForDataLoaders
from phoenix.server.api.dataloaders.batch import install_cancellation_tracking_batch
from phoenix.server.api.events.recorder import EventRecorder
from phoenix.server.api.extensions.node_limit import GraphQLNodeLimitExtension
from phoenix.server.api.redaction import RedactingOpenTelemetryExtension
from phoenix.server.api.routers import (
    AgentSessionConflict,
    agent_session_conflict_handler,
    create_agents_router,
    create_auth_router,
    create_client_errors_router,
    create_legacy_agents_router,
    create_v1_router,
    oauth2_as_router,
    oauth2_as_well_known_router,
    oauth2_router,
)
from phoenix.server.api.routers.auth_md import (
    mcp_protected_resource_metadata,
    protected_resource_metadata,
)
from phoenix.server.api.routers.auth_md import router as auth_md_router
from phoenix.server.api.routers.oauth2_authorization_server import (
    authorization_server_enabled,
    authorization_server_metadata,
)
from phoenix.server.api.routers.v1 import REST_API_VERSION
from phoenix.server.api.schema import build_graphql_schema
from phoenix.server.authorization import insufficient_storage_message
from phoenix.server.bearer_auth import BearerTokenAuthBackend, PhoenixUser, is_authenticated
from phoenix.server.cost_tracking.span_cost_calculator import SpanCostCalculator
from phoenix.server.daemons.agent_session_sweeper import AgentSessionSweeper
from phoenix.server.daemons.cleanup_worker import CleanupWorker
from phoenix.server.daemons.db_disk_usage_monitor import DbDiskUsageMonitor
from phoenix.server.daemons.experiment_runner import ExperimentRunner
from phoenix.server.daemons.experiment_sweeper import ExperimentSweeper
from phoenix.server.daemons.generative_model_store import GenerativeModelStore
from phoenix.server.daemons.model_cost_manifest_fetcher import ModelCostManifestFetcher
from phoenix.server.daemons.system_settings import SystemSettings
from phoenix.server.deliveries.senders.webhook import WebhookSender
from phoenix.server.deliveries.url_guard import AllowedHost
from phoenix.server.deliveries.worker import DeliveryWorker
from phoenix.server.deployment_secret import (
    OAUTH2_LOGIN_CONTEXT_KEY_PURPOSE,
    REDACTION_KEY_PURPOSE,
    TOKEN_SIGNING_KEY_PURPOSE,
    derive_deployment_key,
    load_deployment_seed,
)
from phoenix.server.dml_event import DmlEvent
from phoenix.server.dml_event_handler import DmlEventHandler
from phoenix.server.email.types import EmailSender
from phoenix.server.encryption import EncryptionService
from phoenix.server.grpc_server import GrpcServer
from phoenix.server.jwt_store import JwtStore
from phoenix.server.lifecycle import raise_cleanup_errors
from phoenix.server.mcp.skills import (
    PXI_SKILLS_ROOTS,
    load_external_skills,
    load_skills,
    merge_skills,
)
from phoenix.server.mcp_server import (
    MCP_MOUNT_PATH,
    BearerAuthGuard,
    MountPathNormalizer,
    build_phoenix_mcp_server,
    create_phoenix_mcp_app,
)
from phoenix.server.middleware.anonymous_cors import (
    AnonymousCorsMiddleware,
    AnonymousPaths,
    anonymous_paths,
)
from phoenix.server.middleware.client_disconnect import ClientDisconnectMiddleware
from phoenix.server.middleware.gzip import GZipMiddleware
from phoenix.server.middleware.js_sandbox_worker_csp import JSSandboxWorkerCSPMiddleware
from phoenix.server.monty_runtime import MontyRuntime
from phoenix.server.oauth2 import OAuth2Clients
from phoenix.server.oauth2_authorization_server import public_origin
from phoenix.server.online_eval.consumer import MAX_DB_CONCURRENCY as ONLINE_EVAL_MAX_DB_CONCURRENCY
from phoenix.server.online_eval.consumer import EvaluationConsumer
from phoenix.server.online_eval.span_producer import SpanEvaluationProducer
from phoenix.server.online_eval.sweeping_producer import (
    SessionEvaluationProducer,
    TraceEvaluationProducer,
)
from phoenix.server.prometheus import (
    ONLINE_EVAL_EVALUATOR_CONCURRENCY_LIMIT,
    SPAN_QUEUE_REJECTIONS,
)
from phoenix.server.redaction import Redactor, current_redactor
from phoenix.server.retention import TraceDataSweeper
from phoenix.server.sandbox._download import prefetch_wasm_binary_if_needed
from phoenix.server.sandbox.session_manager import SandboxSessionManager
from phoenix.server.sandbox.types import SandboxRuntimeContext
from phoenix.server.settings.registry import SETTINGS_REGISTRY
from phoenix.server.telemetry import (
    LifespanServerTelemetry,
    ServerTelemetry,
    bind_server_span,
    report_instrumentation_failure,
)
from phoenix.server.types import (
    CanGetLastUpdatedAt,
    CanPutItem,
    DaemonTask,
    DbSessionFactory,
    LastUpdatedAt,
    TokenStore,
)
from phoenix.server.utils import get_root_path, prepend_root_path
from phoenix.settings import Settings
from phoenix.trace.fixtures import (
    TracesFixture,
    get_annotation_precursors_from_fixture,
    get_dataset_fixtures,
    get_trace_fixture_by_name,
    load_example_traces,
    remap_precursor_ids,
    reset_fixture_span_ids_and_timestamps,
    send_dataset_fixtures,
)
from phoenix.trace.otel import decode_otlp_span, encode_span_to_otlp
from phoenix.trace.schemas import Span
from phoenix.tracers import Tracer
from phoenix.utilities.client import PHOENIX_SERVER_VERSION_HEADER
from phoenix.version import __version__ as phoenix_version

if TYPE_CHECKING:
    from opentelemetry._logs import LoggerProvider
    from opentelemetry.trace import TracerProvider

    from phoenix.config import LDAPConfig

# Fix incorrect MIME types on Windows where the registry may have wrong entries.
# See: https://github.com/python/cpython/issues/88141
# Using text/javascript per RFC 9239: https://www.rfc-editor.org/rfc/rfc9239
mimetypes.add_type("text/javascript", ".js", strict=True)
mimetypes.add_type("text/javascript", ".mjs", strict=True)

logger = logging.getLogger(__name__)

router = APIRouter()

templates = Jinja2Templates(directory=SERVER_DIR / "templates")
_RESERVED_OAUTH2_IDP_NAMES = frozenset({"authorize", "token", "revoke", "register", "consent"})

"""
Threshold (in minutes) to determine if database is booted up for the first time.

Used to assess whether the `default` project was created recently.
If so, demo data is automatically ingested upon initial boot up to populate the database.
"""
NEW_DB_AGE_THRESHOLD_MINUTES = 2

ProjectName: TypeAlias = str
_Callback: TypeAlias = Callable[[], Union[None, Awaitable[None]]]
_WelcomeMessage: TypeAlias = Callable[[SystemSettings], str]


def import_object_from_file(file_path: str, object_name: str) -> Any:
    """Import an object (class or function) from a Python file."""
    try:
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"File '{file_path}' does not exist.")
        module_name = f"custom_module_{hash(file_path)}"
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None:
            raise ImportError(f"Could not load spec for '{file_path}'")
        module = importlib.util.module_from_spec(spec)
        loader = spec.loader
        if loader is None:
            raise ImportError(f"No loader found for '{file_path}'")
        loader.exec_module(module)
        try:
            return getattr(module, object_name)
        except AttributeError:
            raise ImportError(f"Module '{file_path}' does not have an object '{object_name}'.")
    except Exception as e:
        raise ImportError(f"Could not import '{object_name}' from '{file_path}': {e}")


class OAuth2Idp(TypedDict):
    name: str
    displayName: str


class AppConfig(NamedTuple):
    is_development: bool
    web_manifest_path: Path
    authentication_enabled: bool
    """ Whether authentication is enabled """
    auth_error_messages: dict[AuthErrorCode, str]
    """ Mapping of auth error codes to user-friendly messages """
    oauth2_idps: Sequence[OAuth2Idp]
    password_reset_email_enabled: bool = False
    """ Whether password reset emails can be sent """
    basic_auth_disabled: bool = False
    ldap_enabled: bool = False
    """ Whether LDAP authentication is configured """
    ldap_manual_user_creation_enabled: bool = False
    """ Whether manual LDAP user creation is allowed (False when LDAP disabled or no email attr) """
    auto_login_idp_name: Optional[str] = None
    fullstory_org: Optional[str] = None
    """ FullStory organization ID for web analytics tracking """
    scarf_sh_pixel_id: Optional[str] = None
    """ Scarf.sh pixel ID for open-source analytics and usage """
    reo_client_id: Optional[str] = None
    """ Reo.dev client ID for developer analytics """
    management_url: Optional[str] = None
    """ URL for a phoenix management interface, only visible to management users """
    support_email: Optional[str] = None
    """ Support email address for user assistance """
    has_db_threshold: bool = False
    """ Whether the database has a threshold for usage """
    allow_external_resources: bool = True
    """ Whether to allow external resources like Google Fonts in the web interface """
    agent_assistant_disabled: bool = False
    """ Whether the agent assistant feature is disabled at the deployment level"""
    agent_bash_disabled: bool = False
    """ Whether the server-side bash tool (subagents) is disabled at the deployment level"""
    mcp_server_enabled: bool = False
    """ Whether the in-process MCP server is mounted at /mcp """
    mcp_code_mode_enabled: bool = False
    """ Whether the MCP server presents the code-mode tool surface """
    dev_vite_port: int = 5173
    """ Port the Vite dev server runs on. Only used in development mode. """


class Static(StaticFiles):
    "Static file serving with a fallback to index.html"

    _app_config: AppConfig

    def __init__(self, *, app_config: AppConfig, **kwargs: Any):
        self._app_config = app_config
        super().__init__(**kwargs)

    @cached_property
    def _web_manifest(self) -> dict[str, Any]:
        try:
            with open(self._app_config.web_manifest_path, "r") as f:
                return cast(dict[str, Any], json.load(f))
        except FileNotFoundError as e:
            if self._app_config.is_development:
                return {}
            raise e

    async def get_response(self, path: str, scope: Scope) -> Response:
        # Redirect to the oauth2 login page if basic auth is disabled and auto_login is enabled
        # TODO: this needs to be refactored to be cleaner
        if (
            path == "login"
            and self._app_config.basic_auth_disabled
            and self._app_config.auto_login_idp_name
        ):
            redirect_path = prepend_root_path(
                scope, f"oauth2/{self._app_config.auto_login_idp_name}/login"
            )
            url = URL(redirect_path).include_query_params(**Request(scope).query_params)
            return RedirectResponse(url=url)
        try:
            response = await super().get_response(path, scope)
        except HTTPException as e:
            if e.status_code != 404:
                raise e
            # Never mask a missing well-known document with index.html: RFC 8615
            # consumers (OAuth/OIDC discovery, MCP clients) probe several
            # /.well-known/ URLs and rely on a 404 to move to the next candidate;
            # a 200 with HTML reads as a malformed discovery document instead.
            if path == ".well-known" or path.startswith(".well-known/"):
                raise e
            # Fallback to the index.html
            request = Request(scope)
            response = templates.TemplateResponse(
                request=request,
                name="index.html",
                context={
                    "basename": get_root_path(scope),
                    "platform_version": phoenix_version,
                    "is_development": self._app_config.is_development,
                    "vite_port": self._app_config.dev_vite_port,
                    "manifest": self._web_manifest,
                    "authentication_enabled": self._app_config.authentication_enabled,
                    "oauth2_idps": self._app_config.oauth2_idps,
                    "password_reset_email_enabled": self._app_config.password_reset_email_enabled,
                    "basic_auth_disabled": self._app_config.basic_auth_disabled,
                    "ldap_enabled": self._app_config.ldap_enabled,
                    "ldap_manual_user_creation_enabled": self._app_config.ldap_manual_user_creation_enabled,  # noqa: E501
                    "auto_login_idp_name": self._app_config.auto_login_idp_name,
                    "fullstory_org": self._app_config.fullstory_org,
                    "scarf_sh_pixel_id": self._app_config.scarf_sh_pixel_id,
                    "reo_client_id": self._app_config.reo_client_id,
                    "management_url": self._app_config.management_url,
                    "support_email": self._app_config.support_email,
                    "has_db_threshold": self._app_config.has_db_threshold,
                    "allow_external_resources": self._app_config.allow_external_resources,
                    "agent_assistant_disabled": self._app_config.agent_assistant_disabled,
                    "agent_bash_disabled": self._app_config.agent_bash_disabled,
                    "mcp_server_enabled": self._app_config.mcp_server_enabled,
                    "mcp_code_mode_enabled": self._app_config.mcp_code_mode_enabled,
                    "auth_error_messages": self._app_config.auth_error_messages,
                },
            )
        except Exception as e:
            raise e
        return response


class RequestOriginHostnameValidator(BaseHTTPMiddleware):
    def __init__(
        self,
        *args: Any,
        trusted_hostnames: list[str],
        anonymous_paths: AnonymousPaths,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._trusted_hostnames = trusted_hostnames
        self._anonymous_paths = anonymous_paths

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        # The anonymous OAuth/MCP surfaces are deliberately open to arbitrary
        # browser origins (see AnonymousCorsMiddleware): they honor no cookies,
        # so an origin check protects nothing there and would 401 exactly the
        # requests whose preflights the CORS layer approved. Cookie-honoring
        # endpoints (/oauth2/authorize, the consent decision) are not in the set.
        if self._anonymous_paths.matches(request.scope):
            return await call_next(request)
        headers = request.headers
        for key in "origin", "referer":
            if not (url := headers.get(key)):
                continue
            if urlparse(url).hostname not in self._trusted_hostnames:
                return Response(f"untrusted {key}", status_code=401)
        return await call_next(request)


class HeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        from phoenix.version import __version__ as phoenix_version

        response = await call_next(request)
        response.headers["x-colab-notebook-cache-control"] = "no-cache"
        response.headers[PHOENIX_SERVER_VERSION_HEADER] = phoenix_version
        return response


class RedactorMiddleware(BaseHTTPMiddleware):
    """Binds the per-app Redactor to the `current_redactor` ContextVar."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        token = current_redactor.set(request.app.state.redactor)
        try:
            return await call_next(request)
        finally:
            current_redactor.reset(token)


class ServerSpanContextMiddleware:
    """Bind FastAPI's active HTTP/WebSocket server span into Phoenix's server-span ContextVar.

    Must remain ahead of auth and route middlewares in ``create_app``: FastAPI's
    ``NativeTelemetry`` wraps ``super().__call__`` outside ``user_middleware``, so
    the request's ``SERVER`` span is already active here and is captured before
    any downstream middleware or route handler detaches OpenTelemetry's Context.
    """

    def __init__(self, app: ASGIApp, tracer_provider: Optional["TracerProvider"]) -> None:
        self._app = app
        self._tracer_provider = tracer_provider

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self._app(scope, receive, send)
            return
        with bind_server_span(otel_trace.get_current_span(), self._tracer_provider):
            await self._app(scope, receive, send)


def user_fastapi_middlewares() -> list[Middleware]:
    paths = get_env_fastapi_middleware_paths()
    middlewares = []
    for file_path, object_name in paths:
        middleware_class = import_object_from_file(file_path, object_name)
        if not issubclass(middleware_class, BaseHTTPMiddleware):
            raise TypeError(f"{middleware_class} is not a subclass of BaseHTTPMiddleware")
        middlewares.append(Middleware(middleware_class))
    return middlewares


def user_gql_extensions() -> list[type[SchemaExtension]]:
    paths = get_env_gql_extension_paths()
    extensions = []
    for file_path, object_name in paths:
        extension_class = import_object_from_file(file_path, object_name)
        if not issubclass(extension_class, SchemaExtension):
            raise TypeError(f"{extension_class} is not a subclass of SchemaExtension")
        extensions.append(extension_class)
    return extensions


def user_grpc_interceptors() -> list[ServerInterceptor]:
    paths = get_env_grpc_interceptor_paths()
    interceptors: list[ServerInterceptor] = []
    for file_path, object_name in paths:
        interceptor_class = import_object_from_file(file_path, object_name)
        if not issubclass(interceptor_class, ServerInterceptor):
            raise TypeError(f"{interceptor_class} is not a subclass of ServerInterceptor")
        interceptors.append(interceptor_class)
    return interceptors


ProjectRowId: TypeAlias = int


@router.get("/arize_phoenix_version")
async def version() -> PlainTextResponse:
    return PlainTextResponse(f"{phoenix_version}")


def _db(engine: AsyncEngine) -> Callable[[], AbstractAsyncContextManager[AsyncSession]]:
    Session = async_sessionmaker(engine, expire_on_commit=False)

    @contextlib.asynccontextmanager
    async def factory() -> AsyncIterator[AsyncSession]:
        async with Session.begin() as session:
            yield session

    return factory


@dataclass(frozen=True)
class ScaffolderConfig:
    db: DbSessionFactory
    tracing_fixture_names: Iterable[str] = field(default_factory=list)
    force_fixture_ingestion: bool = False
    scaffold_datasets: bool = False
    phoenix_url: str = f"http://{get_env_host()}:{get_env_port()}"


class Scaffolder(DaemonTask):
    def __init__(
        self,
        config: ScaffolderConfig,
        enqueue_span: Callable[[Span, ProjectName], Awaitable[None]],
        enqueue_annotations: Callable[..., Awaitable[None]],
    ) -> None:
        super().__init__()
        self._db = config.db
        self._enqueue_span = enqueue_span
        self._enqueue_annotations = enqueue_annotations
        self._tracing_fixtures = [
            get_trace_fixture_by_name(name) for name in set(config.tracing_fixture_names)
        ]
        self._force_fixture_ingestion = config.force_fixture_ingestion
        self._scaffold_datasets = config.scaffold_datasets
        self._phoenix_url = config.phoenix_url

    async def __aenter__(self) -> None:
        if not self._tracing_fixtures:
            return
        await self.start()

    async def _run(self) -> None:
        """
        Main entry point for Scaffolder.
        Determines whether to load fixtures and handles them.
        """
        if await self._should_load_fixtures():
            logger.info("Loading trace fixtures...")
            await self._handle_tracing_fixtures()
            logger.info("Finished loading fixtures.")
        else:
            logger.info("DB is not new, avoid loading demo fixtures.")

    async def _should_load_fixtures(self) -> bool:
        if self._force_fixture_ingestion:
            return True

        async with self._db() as session:
            created_at = await session.scalar(
                select(models.Project.created_at).where(
                    models.Project.name == "default",
                    models.Project.deleted_at.is_(None),
                )
            )
        if created_at is None:
            return False

        is_new_db = datetime.now(timezone.utc) - created_at < timedelta(
            minutes=NEW_DB_AGE_THRESHOLD_MINUTES
        )
        return is_new_db

    async def _handle_tracing_fixtures(self) -> None:
        """
        Main handler for processing trace fixtures. Process each fixture by
        loading its trace dataframe, gettting and processings its
        spans and evals, and queuing.
        """
        loop = asyncio.get_running_loop()
        for fixture in self._tracing_fixtures:
            try:
                trace_ds = await loop.run_in_executor(None, load_example_traces, fixture.name)

                fixture_spans, trace_id_mapping, span_id_mapping = await loop.run_in_executor(
                    None,
                    reset_fixture_span_ids_and_timestamps,
                    [
                        # Apply `encode` here because legacy jsonl files contains UUIDs as strings.
                        # `encode` removes the hyphens in the UUIDs.
                        decode_otlp_span(encode_span_to_otlp(span))
                        for span in trace_ds.to_spans()
                    ],
                )

                # Ingest dataset fixtures
                if self._scaffold_datasets:
                    await self._handle_dataset_fixtures(fixture)

                project_name = fixture.project_name or fixture.name
                logger.info(f"Loading '{project_name}' fixtures...")
                for span in fixture_spans:
                    await self._enqueue_span(span, project_name)

                for eval_name, precursors_batch in get_annotation_precursors_from_fixture(
                    fixture.name
                ):
                    remapped = [
                        remap_precursor_ids(
                            p,
                            trace_id_mapping=trace_id_mapping,
                            span_id_mapping=span_id_mapping,
                        )
                        for p in precursors_batch
                    ]
                    for precursor in remapped:
                        await self._enqueue_annotations(precursor)
                    logger.info(
                        "Enqueued %s eval annotations for '%s'",
                        len(remapped),
                        eval_name,
                    )

            except FileNotFoundError:
                logger.warning(f"Fixture file not found for '{fixture.name}'")
            except ValueError as e:
                logger.error(f"Error processing fixture '{fixture.name}': {e}")
            except Exception as e:
                logger.error(f"Unexpected error processing fixture '{fixture.name}': {e}")

    async def _handle_dataset_fixtures(self, fixture: TracesFixture) -> None:
        loop = asyncio.get_running_loop()
        try:
            dataset_fixtures = await loop.run_in_executor(None, get_dataset_fixtures, fixture.name)
            await loop.run_in_executor(
                None,
                send_dataset_fixtures,
                self._phoenix_url,
                dataset_fixtures,
            )
        except Exception as e:
            logger.error(f"Error processing dataset fixture: {e}")


class _CapacityIndicator(Protocol):
    @property
    def is_full(self) -> bool: ...


class CapacityInterceptor(AsyncServerInterceptor):
    def __init__(self, indicator: _CapacityIndicator) -> None:
        self._indicator = indicator

    @override
    async def intercept(
        self,
        method: Callable[[Any, grpc.aio.ServicerContext], Awaitable[Any]],
        request_or_iterator: Any,
        context: grpc.aio.ServicerContext,
        method_name: str,
    ) -> Any:
        if self._indicator.is_full:
            SPAN_QUEUE_REJECTIONS.inc()
            # OTLP clients treat RESOURCE_EXHAUSTED without RetryInfo as non-retryable,
            # and the spec names UNAVAILABLE as the backpressure signal.
            context.set_code(grpc.StatusCode.UNAVAILABLE)
            context.set_details("Server is at capacity and cannot process more requests")
            return

        return await method(request_or_iterator, context)


def _lifespan(
    *,
    db: DbSessionFactory,
    bulk_inserter: BulkInserter,
    dml_event_handler: DmlEventHandler,
    event_recorder: EventRecorder,
    trace_data_sweeper: Optional[TraceDataSweeper],
    agent_session_sweeper: AgentSessionSweeper,
    experiment_sweeper: ExperimentSweeper,
    generative_model_store: GenerativeModelStore,
    model_cost_manifest_fetcher: Optional[ModelCostManifestFetcher],
    system_settings: SystemSettings,
    db_disk_usage_monitor: DbDiskUsageMonitor,
    experiment_runner: ExperimentRunner,
    sandbox_session_manager: SandboxSessionManager,
    sandbox_runtime: SandboxRuntimeContext,
    online_eval_span_producer: Optional[SpanEvaluationProducer] = None,
    online_eval_consumer: Optional[EvaluationConsumer] = None,
    online_eval_session_consumer: Optional[EvaluationConsumer] = None,
    online_eval_trace_consumer: Optional[EvaluationConsumer] = None,
    online_eval_session_producer: Optional[SessionEvaluationProducer] = None,
    online_eval_trace_producer: Optional[TraceEvaluationProducer] = None,
    cleanup_worker: Optional[CleanupWorker] = None,
    delivery_worker: Optional[DeliveryWorker] = None,
    token_store: Optional[TokenStore] = None,
    tracer_provider: Optional["TracerProvider"] = None,
    lifespan_telemetry: Optional[LifespanServerTelemetry] = None,
    enable_prometheus: bool = False,
    startup_callbacks: Iterable[_Callback] = (),
    shutdown_callbacks: Iterable[_Callback] = (),
    read_only: bool = False,
    grpc_port: Optional[int] = None,
    grpc_host: str,
    initial_annotation_precursors: Iterable[AnnotationPrecursor] = (),
    scaffolder_config: Optional[ScaffolderConfig] = None,
    grpc_interceptors: Iterable[ServerInterceptor] = (),
    welcome_message: Optional[_WelcomeMessage] = None,
    docs_mcp_server: Optional[MCPToolset[Any]] = None,
    secret: Optional[SecretStr] = None,
) -> StatefulLifespan[FastAPI]:
    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[dict[str, Any]]:
        cancelled = False
        primary_exc: Optional[BaseException] = None
        entered_telemetry: Optional[ServerTelemetry] = None
        try:
            if lifespan_telemetry is not None:
                entered_telemetry = lifespan_telemetry.enter()
                if entered_telemetry.tracer_provider is not None:
                    # Direct ``create_app`` callers own their engines; discover them
                    # through session binds. Opening a session issues no SQL.
                    seen_engines: set[int] = set()
                    for open_session in (db, db.read):
                        try:
                            async with open_session() as session:
                                bind: Any = session.bind
                            engine = bind if isinstance(bind, AsyncEngine) else bind.engine
                            if id(engine) not in seen_engines:
                                seen_engines.add(id(engine))
                                entered_telemetry.instrument_engine(engine)
                        except Exception:
                            report_instrumentation_failure("create_app engine probe")
            seed = await load_deployment_seed(db)
            effective_secret = secret or SecretStr("")
            app.state.redactor = Redactor(
                derive_deployment_key(
                    seed=seed,
                    secret=effective_secret,
                    purpose=REDACTION_KEY_PURPOSE,
                )
            )
            app.state.oauth2_login_context_key = derive_deployment_key(
                seed=seed,
                secret=effective_secret,
                purpose=OAUTH2_LOGIN_CONTEXT_KEY_PURPOSE,
            )
            if isinstance(token_store, JwtStore):
                if secret:
                    token_store.set_signing_key(
                        secret.get_secret_value(), require_stored_hash=False
                    )
                else:
                    token_store.set_signing_key(
                        derive_deployment_key(
                            seed=seed, secret=SecretStr(""), purpose=TOKEN_SIGNING_KEY_PURPOSE
                        ),
                        require_stored_hash=True,
                    )
            resolved_grpc_port = get_env_grpc_port() if grpc_port is None else grpc_port
            for callback in startup_callbacks:
                if isinstance((res := callback()), Awaitable):
                    await res
            await system_settings.bootstrap()
            async with AsyncExitStack() as stack:
                (
                    enqueue_annotations,
                    enqueue_span,
                    enqueue_operation,
                ) = await stack.enter_async_context(bulk_inserter)
                interceptors = [
                    CapacityInterceptor(bulk_inserter),
                    *user_grpc_interceptors(),
                    *grpc_interceptors,
                ]
                grpc_server = GrpcServer(
                    enqueue_span,
                    port=resolved_grpc_port,
                    host=grpc_host,
                    disabled=read_only,
                    tracer_provider=tracer_provider,
                    enable_prometheus=enable_prometheus,
                    token_store=token_store,
                    interceptors=interceptors,
                )
                await stack.enter_async_context(grpc_server)
                await stack.enter_async_context(dml_event_handler)
                for precursor in initial_annotation_precursors:
                    await enqueue_annotations(precursor)
                if trace_data_sweeper:
                    await stack.enter_async_context(trace_data_sweeper)
                await stack.enter_async_context(agent_session_sweeper)
                await stack.enter_async_context(experiment_sweeper)
                await stack.enter_async_context(generative_model_store)
                if model_cost_manifest_fetcher:
                    await stack.enter_async_context(model_cost_manifest_fetcher)
                await stack.enter_async_context(system_settings)
                await stack.enter_async_context(db_disk_usage_monitor)
                await stack.enter_async_context(sandbox_runtime.monty)
                # ``sandbox_session_manager`` must enter before ``experiment_runner``
                # so ``AsyncExitStack`` tears them down in reverse and the runner
                # (which consumes the manager) stops first. If the runner outlived
                # its manager, any ``acquire`` it issued after the manager's
                # shutdown snapshot would leak a provider session past the daemon.
                await stack.enter_async_context(sandbox_session_manager)
                await stack.enter_async_context(experiment_runner)
                if online_eval_consumer is not None:
                    await stack.enter_async_context(online_eval_consumer)
                if online_eval_session_consumer is not None:
                    await stack.enter_async_context(online_eval_session_consumer)
                if online_eval_trace_consumer is not None:
                    await stack.enter_async_context(online_eval_trace_consumer)
                if online_eval_span_producer is not None:
                    await stack.enter_async_context(online_eval_span_producer)
                if online_eval_session_producer is not None:
                    await stack.enter_async_context(online_eval_session_producer)
                if online_eval_trace_producer is not None:
                    await stack.enter_async_context(online_eval_trace_producer)
                if cleanup_worker is not None:
                    await stack.enter_async_context(cleanup_worker)
                if delivery_worker is not None:
                    await stack.enter_async_context(delivery_worker)
                if docs_mcp_server is not None:
                    # The docs MCP server connects to an external host during
                    # startup. Never let its initialization (which can hang until a
                    # deadline when egress is blocked) abort server startup; degrade
                    # to the assistant running without docs tools instead.
                    try:
                        await stack.enter_async_context(docs_mcp_server)
                    except Exception:
                        logger.warning(
                            "Failed to initialize docs MCP server; "
                            "continuing without docs capability.",
                            exc_info=True,
                        )
                # Probe the shared runtime once when any consumer can use it.
                # Failure is non-fatal because Monty is an optional server feature.
                mounted_mcp_code_mode = (
                    getattr(app.state, "mcp_code_mode_sandbox", None) is not None
                )
                agent_mcp_code_mode = getattr(app.state, "pxi_mcp_sandbox", None) is not None
                monty_allowed_by_config = "MONTY" in get_env_allowed_sandbox_providers()
                if mounted_mcp_code_mode or agent_mcp_code_mode or monty_allowed_by_config:
                    try:
                        await sandbox_runtime.monty.probe_runtime()
                    except Exception:
                        logger.warning(
                            "Monty runtime startup probe failed; continuing startup.",
                            exc_info=True,
                        )
                # Start the mounted MCP server's session manager (set in create_app).
                if (mcp_http_app := getattr(app.state, "mcp_http_app", None)) is not None:
                    await stack.enter_async_context(mcp_http_app.lifespan(app))
                if scaffolder_config:
                    scaffolder = Scaffolder(
                        config=scaffolder_config,
                        enqueue_span=enqueue_span,
                        enqueue_annotations=enqueue_annotations,
                    )
                    await stack.enter_async_context(scaffolder)
                if isinstance(token_store, AbstractAsyncContextManager):
                    await stack.enter_async_context(token_store)
                _warn_if_missing_aioboto3()
                if welcome_message:
                    # The banner is cosmetic and renders after migrations have run and
                    # ports are bound, so a defect in it must not abort a started server.
                    try:
                        print(welcome_message(system_settings), flush=True)
                    except Exception:
                        logger.exception("Failed to render the startup banner")
                lifespan_state: dict[str, Any] = {
                    "event_queue": dml_event_handler,
                    "event_recorder": event_recorder,
                    "enqueue_annotations": enqueue_annotations,
                    "enqueue_span": enqueue_span,
                    "enqueue_operation": enqueue_operation,
                    "experiment_runner": experiment_runner,
                }
                # Read by the in-process MCP dispatch, which has no server to copy
                # the yielded state into its request scopes.
                app.state.lifespan_state = lifespan_state
                yield lifespan_state
        except asyncio.CancelledError as exc:
            cancelled = True
            primary_exc = exc
            raise
        except BaseException as exc:
            primary_exc = exc
            raise
        finally:
            shutdown_errors: list[Exception] = []
            try:
                if not cancelled:
                    for callback in shutdown_callbacks:
                        try:
                            if isinstance((res := callback()), Awaitable):
                                await res
                        except Exception as exc:
                            shutdown_errors.append(exc)
                            logger.exception("Error while running server shutdown callback")
            except asyncio.CancelledError as cancel_exc:
                cancelled = True
                if primary_exc is None:
                    primary_exc = cancel_exc
                raise
            finally:
                if lifespan_telemetry is not None and entered_telemetry is not None:
                    try:
                        if cancelled:
                            lifespan_telemetry.exit(entered_telemetry, flush=False)
                        else:
                            await asyncio.to_thread(
                                partial(lifespan_telemetry.exit, entered_telemetry, flush=True)
                            )
                    except Exception as exc:
                        shutdown_errors.append(exc)
                        logger.exception("Error while closing app-owned server telemetry")
                if shutdown_errors:
                    if primary_exc is not None:
                        for err in shutdown_errors:
                            primary_exc.add_note(f"Server shutdown callback also failed: {err!r}")
                    else:
                        raise_cleanup_errors(
                            "One or more server shutdown callbacks failed", shutdown_errors
                        )

    return lifespan


@router.get("/healthz")
async def check_healthz(_: Request) -> PlainTextResponse:
    return PlainTextResponse("OK")


@router.get("/readyz")
async def check_readyz(request: Request) -> JSONResponse:
    try:
        async with request.app.state.db() as session:
            await session.execute(select(1))
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        raise HTTPException(status_code=503, detail="database unreachable")
    return JSONResponse({})


def create_graphql_router(
    *,
    graphql_schema: strawberry.Schema,
    db: DbSessionFactory,
    system_settings: SystemSettings,
    last_updated_at: CanGetLastUpdatedAt,
    authentication_enabled: bool,
    span_cost_calculator: SpanCostCalculator,
    experiment_runner: ExperimentRunner,
    sandbox_session_manager: SandboxSessionManager,
    sandbox_runtime: SandboxRuntimeContext,
    encrypt: Callable[[bytes], bytes],
    decrypt: Callable[[bytes], bytes],
    cache_for_dataloaders: Optional[CacheForDataLoaders] = None,
    event_queue: CanPutItem[DmlEvent],
    event_recorder: EventRecorder,
    webhooks_allowed_hosts: Sequence[AllowedHost],
    read_only: bool = False,
    secret: Optional[SecretStr] = None,
    token_store: Optional[TokenStore] = None,
    email_sender: Optional[EmailSender] = None,
) -> GraphQLRouter[Context, None]:
    """Creates the GraphQL router.

    Args:
        graphql_schema (strawberry.Schema): The GraphQL schema.
        db (DbSessionFactory): The database session factory pointing to a SQL database.
        last_updated_at (CanGetLastUpdatedAt): How to get the last updated timestamp for updates.
        authentication_enabled (bool): Whether authentication is enabled.
        span_cost_calculator (SpanCostCalculator): The span cost calculator for calculating costs.
        event_queue (CanPutItem[DmlEvent]): The event queue for DML events.
        event_recorder (EventRecorder): Records events for destinations.
        webhooks_allowed_hosts (Sequence[AllowedHost]): The hosts in
            PHOENIX_WEBHOOKS_ALLOWED_HOSTS, which webhooks may send to though they are not public.
        cache_for_dataloaders (Optional[CacheForDataLoaders], optional): GraphQL data loaders.
        read_only (bool, optional): Marks the app as read-only. Defaults to False.
        secret (Optional[Secret], optional): The application secret for auth. Defaults to None.
        token_store (Optional[TokenStore], optional): The token store for auth. Defaults to None.
        email_sender (Optional[EmailSender], optional): The email sender. Defaults to None.

    Returns:
        GraphQLRouter: The router mounted at /graphql
    """

    allowed_provider_names = get_env_allowed_providers()

    def get_context() -> Context:
        return build_context(
            db=db,
            settings=system_settings,
            span_cost_calculator=span_cost_calculator,
            experiment_runner=experiment_runner,
            sandbox_session_manager=sandbox_session_manager,
            sandbox_runtime=sandbox_runtime,
            encrypt=encrypt,
            decrypt=decrypt,
            cache_for_dataloaders=cache_for_dataloaders,
            last_updated_at=last_updated_at,
            event_queue=event_queue,
            event_recorder=event_recorder,
            webhooks_allowed_hosts=webhooks_allowed_hosts,
            allowed_provider_names=allowed_provider_names,
            read_only=read_only,
            auth_enabled=authentication_enabled,
            secret=secret,
            token_store=token_store,
            email_sender=email_sender,
        )

    router = GraphQLRouter(
        graphql_schema,
        graphql_ide="graphiql",
        context_getter=get_context,
        include_in_schema=False,
        prefix="/graphql",
        dependencies=(Depends(is_authenticated),) if authentication_enabled else (),
        subscription_protocols=[MULTIPART_SUBSCRIPTION_PROTOCOL],
    )
    return router


async def plain_text_http_exception_handler(request: Request, exc: HTTPException) -> Response:
    """
    Overrides the default handler for HTTPExceptions to return a plain text
    response instead of a JSON response. For the original source code, see
    https://github.com/tiangolo/fastapi/blob/d3cdd3bbd14109f3b268df7ca496e24bb64593aa/fastapi/exception_handlers.py#L11
    """
    headers = dict(getattr(exc, "headers", None) or {})
    if exc.status_code == 401 and getattr(request.app.state, "authentication_enabled", False):
        # public_origin, not request.base_url: behind a proxy that does not
        # rewrite forwarded headers the latter names the internal host. The
        # challenge must name the same document the discovery routes serve,
        # honoring PHOENIX_ROOT_URL and the configured root path.
        prm_url = f"{public_origin(request)}/.well-known/oauth-protected-resource"
        headers.setdefault(
            "WWW-Authenticate",
            f'Bearer realm="Arize Phoenix", resource_metadata="{prm_url}"',
        )
    if not is_body_allowed_for_status_code(exc.status_code):
        return Response(status_code=exc.status_code, headers=headers)
    return PlainTextResponse(str(exc.detail), status_code=exc.status_code, headers=headers)


async def client_disconnect_handler(request: Request, exc: ClientDisconnect) -> Response:
    """
    Ends a request quietly when the client hangs up before its body is read,
    e.g. an OTLP exporter timing out mid-upload or a browser cancelling a
    GraphQL request. Nobody is left to receive the response, so this only keeps
    the disconnect from surfacing as an unhandled exception and a 500.
    """
    logger.debug("Client disconnected before the request body was read: %s", request.url.path)
    # 499 (Client Closed Request) is the nginx convention for this case.
    return Response(status_code=499)


class _HasDbStatus(Protocol):
    @property
    def should_not_insert_or_update(self) -> bool: ...


class DbDiskUsageInterceptor(AsyncServerInterceptor):
    def __init__(self, db: _HasDbStatus) -> None:
        self._db = db

    @override
    async def intercept(
        self,
        method: Callable[[Any, grpc.aio.ServicerContext], Awaitable[Any]],
        request_or_iterator: Any,
        context: grpc.aio.ServicerContext,
        method_name: str,
    ) -> Any:
        if (
            method_name.endswith("trace.v1.TraceService/Export")
            and self._db.should_not_insert_or_update
        ):
            await context.abort(
                grpc.StatusCode.RESOURCE_EXHAUSTED,
                insufficient_storage_message(),
            )
        return await method(request_or_iterator, context)


def create_app(
    db: DbSessionFactory,
    authentication_enabled: bool,
    debug: bool = False,
    dev: bool = False,
    dev_vite_port: int = 5173,
    read_only: bool = False,
    grpc_port: Optional[int] = None,
    grpc_host: Optional[str] = None,
    enable_prometheus: bool = False,
    initial_spans: Optional[Iterable[Union[Span, tuple[Span, str]]]] = None,
    initial_annotation_precursors: Optional[Iterable[AnnotationPrecursor]] = None,
    serve_ui: bool = True,
    startup_callbacks: Iterable[_Callback] = (),
    shutdown_callbacks: Iterable[_Callback] = (),
    secret: Optional[SecretStr] = None,
    password_reset_token_expiry: Optional[timedelta] = None,
    access_token_expiry: Optional[timedelta] = None,
    refresh_token_expiry: Optional[timedelta] = None,
    scaffolder_config: Optional[ScaffolderConfig] = None,
    email_sender: Optional[EmailSender] = None,
    oauth2_client_configs: Optional[list[OAuth2ClientConfig]] = None,
    ldap_config: Optional["LDAPConfig"] = None,
    basic_auth_disabled: bool = False,
    bulk_inserter_factory: Optional[Callable[..., BulkInserter]] = None,
    allowed_origins: Optional[list[str]] = None,
    management_url: Optional[str] = None,
    welcome_message: Optional[_WelcomeMessage] = None,
    *,
    server_telemetry: Optional[ServerTelemetry] = None,
) -> FastAPI:
    """Create the Phoenix FastAPI application.

    Callers that also instrument database engines pass a shared ``ServerTelemetry``
    whose lifecycle they own; direct callers that omit ``server_telemetry`` get
    lifespan-scoped telemetry configured from ``PHOENIX_SERVER_INSTRUMENTATION_OTLP_*``
    on each lifespan entry.
    """
    if grpc_host is None:
        grpc_host = get_env_host()
    verify_server_environment_variables()
    install_cancellation_tracking_batch()
    _validate_oauth2_idp_names(oauth2_client_configs or [])
    bulk_inserter_factory = bulk_inserter_factory or BulkInserter
    startup_callbacks_list: list[_Callback] = list(startup_callbacks)
    shutdown_callbacks_list: list[_Callback] = list(shutdown_callbacks)
    startup_callbacks_list.append(Facilitator(db=db))
    startup_callbacks_list.append(prefetch_wasm_binary_if_needed)
    initial_batch_of_spans: Iterable[tuple[Span, str]] = (
        ()
        if initial_spans is None
        else (
            ((item, DEFAULT_PROJECT_NAME) if isinstance(item, Span) else item)
            for item in initial_spans
        )
    )
    startup_annotation_precursors = (
        () if initial_annotation_precursors is None else initial_annotation_precursors
    )
    cache_for_dataloaders = (
        CacheForDataLoaders() if db.dialect is SupportedSQLDialect.SQLITE else None
    )
    last_updated_at = LastUpdatedAt()
    lifespan_telemetry: Optional[LifespanServerTelemetry] = None
    tracer_provider: Optional["TracerProvider"]
    logger_provider: Optional["LoggerProvider"]
    if server_telemetry is not None:
        tracer_provider = server_telemetry.tracer_provider
        logger_provider = server_telemetry.logger_provider
    else:
        lifespan_telemetry = LifespanServerTelemetry()
        tracer_provider = lifespan_telemetry.tracer_provider
        logger_provider = lifespan_telemetry.logger_provider
    # Resolved before the middleware stack: the anonymous-surface path set feeds
    # both the CSRF origin validator below and AnonymousCorsMiddleware at the end
    # of this function, and it depends on whether the MCP endpoint is mounted
    # (the mount itself happens after the routers).
    mcp_mount_path: Optional[str] = None
    if get_env_enable_mcp_server():
        mcp_mount_path = MCP_MOUNT_PATH
    anonymous_surfaces = anonymous_paths(mcp_mount_path)
    middlewares: list[Middleware] = []
    if tracer_provider is not None:
        middlewares.append(Middleware(ServerSpanContextMiddleware, tracer_provider=tracer_provider))
    middlewares.extend([Middleware(HeadersMiddleware), Middleware(RedactorMiddleware)])
    middlewares.extend(user_fastapi_middlewares())
    if origins := get_env_csrf_trusted_origins():
        trusted_hostnames = [h for o in origins if o and (h := urlparse(o).hostname)]
        middlewares.append(
            Middleware(
                RequestOriginHostnameValidator,
                trusted_hostnames=trusted_hostnames,
                anonymous_paths=anonymous_surfaces,
            )
        )
    elif email_sender or oauth2_client_configs:
        logger.warning(
            "CSRF protection can be enabled by listing trusted origins via "
            f"the `{ENV_PHOENIX_CSRF_TRUSTED_ORIGINS}` environment variable. "
            "This is recommended when setting up OAuth2 clients or sending "
            "password reset emails."
        )
    if authentication_enabled:
        token_store = JwtStore(db)
        middlewares.append(
            Middleware(
                AuthenticationMiddleware,
                backend=BearerTokenAuthBackend(token_store),
            )
        )
    else:
        token_store = None
    dml_event_handler = DmlEventHandler(
        db=db,
        cache_for_dataloaders=cache_for_dataloaders,
        last_updated_at=last_updated_at,
    )
    webhooks_enabled = get_env_webhooks_enabled()
    webhooks_allowed_hosts = get_env_webhooks_allowed_hosts() if webhooks_enabled else []
    event_recorder = EventRecorder(enabled=webhooks_enabled)
    trace_data_sweeper = TraceDataSweeper(
        db=db,
        dml_event_handler=dml_event_handler,
    )
    system_settings = SystemSettings(db=db, registry=SETTINGS_REGISTRY)
    agent_session_sweeper = AgentSessionSweeper(db, settings=system_settings)
    generative_model_store = GenerativeModelStore(db)
    # A read-only server leaves the built-in prices to the server that writes.
    model_cost_manifest_url = None if read_only else get_env_model_cost_manifest_url()
    model_cost_manifest_fetcher = (
        ModelCostManifestFetcher(db, model_cost_manifest_url) if model_cost_manifest_url else None
    )
    span_cost_calculator = SpanCostCalculator(generative_model_store)
    bulk_inserter = bulk_inserter_factory(
        db,
        span_cost_calculator=span_cost_calculator,
        event_queue=dml_event_handler,
        initial_batch_of_spans=initial_batch_of_spans,
        max_spans_queue_size=get_env_max_spans_queue_size(),
    )
    graphql_schema_extensions: list[Union[type[SchemaExtension], Callable[[], SchemaExtension]]] = [
        lambda: QueryDepthLimiter(max_depth=20),
        lambda: MaxAliasesLimiter(max_alias_count=50),
        GraphQLNodeLimitExtension,
    ]
    graphql_schema_extensions.extend(user_gql_extensions())

    if tracer_provider is not None:
        graphql_schema_extensions.append(
            partial(RedactingOpenTelemetryExtension, tracer_provider=tracer_provider)
        )
    encryption_service = EncryptionService(secret=secret)
    sandbox_runtime = SandboxRuntimeContext(monty=MontyRuntime())
    sandbox_session_manager = SandboxSessionManager()
    experiment_runner = ExperimentRunner(
        db,
        decrypt=encryption_service.decrypt,
        tracer_factory=lambda: Tracer(span_cost_calculator=span_cost_calculator),
        sandbox_session_manager=sandbox_session_manager,
        sandbox_runtime=sandbox_runtime,
    )
    online_eval_span_producer: Optional[SpanEvaluationProducer] = None
    online_eval_consumer: Optional[EvaluationConsumer] = None
    online_eval_session_consumer: Optional[EvaluationConsumer] = None
    online_eval_trace_consumer: Optional[EvaluationConsumer] = None
    online_eval_session_producer: Optional[SessionEvaluationProducer] = None
    online_eval_trace_producer: Optional[TraceEvaluationProducer] = None
    if not read_only:
        max_evaluator_concurrency = get_env_online_eval_max_evaluator_concurrency()
        if enable_prometheus:
            ONLINE_EVAL_EVALUATOR_CONCURRENCY_LIMIT.set(max_evaluator_concurrency)
        evaluator_semaphore = asyncio.Semaphore(max_evaluator_concurrency)
        db_semaphore = asyncio.Semaphore(ONLINE_EVAL_MAX_DB_CONCURRENCY)
        online_eval_span_producer = SpanEvaluationProducer(db)
        online_eval_consumer = EvaluationConsumer(
            db,
            decrypt=encryption_service.decrypt,
            sandbox_session_manager=sandbox_session_manager,
            sandbox_runtime=sandbox_runtime,
            event_queue=dml_event_handler,
            evaluator_semaphore=evaluator_semaphore,
            db_semaphore=db_semaphore,
            tracer_factory=lambda: Tracer(span_cost_calculator=span_cost_calculator),
        )
        online_eval_session_consumer = EvaluationConsumer(
            db,
            decrypt=encryption_service.decrypt,
            sandbox_session_manager=sandbox_session_manager,
            sandbox_runtime=sandbox_runtime,
            event_queue=dml_event_handler,
            evaluation_target="SESSION",
            evaluator_semaphore=evaluator_semaphore,
            db_semaphore=db_semaphore,
            tracer_factory=lambda: Tracer(span_cost_calculator=span_cost_calculator),
        )
        online_eval_trace_consumer = EvaluationConsumer(
            db,
            decrypt=encryption_service.decrypt,
            sandbox_session_manager=sandbox_session_manager,
            sandbox_runtime=sandbox_runtime,
            event_queue=dml_event_handler,
            evaluation_target="TRACE",
            evaluator_semaphore=evaluator_semaphore,
            db_semaphore=db_semaphore,
            tracer_factory=lambda: Tracer(span_cost_calculator=span_cost_calculator),
        )
        online_eval_session_producer = SessionEvaluationProducer(db)
        online_eval_trace_producer = TraceEvaluationProducer(db)
    cleanup_worker: Optional[CleanupWorker] = None if read_only else CleanupWorker(db)
    delivery_worker: Optional[DeliveryWorker] = None
    if webhooks_enabled and not read_only:
        if any(
            not isinstance(allowed_host, str) and allowed_host.prefixlen == 0
            for allowed_host in webhooks_allowed_hosts
        ):
            logger.warning(
                f"`{ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS}` allows every address, so webhooks can "
                "send to any private address this server can reach."
            )
        delivery_worker = DeliveryWorker(
            db,
            decrypt=encryption_service.decrypt,
            sender=WebhookSender(allowed_hosts=webhooks_allowed_hosts),
        )
    experiment_sweeper = ExperimentSweeper(db, event_queue=dml_event_handler)
    graphql_schema = build_graphql_schema(graphql_schema_extensions)
    graphql_router = create_graphql_router(
        db=db,
        system_settings=system_settings,
        graphql_schema=graphql_schema,
        authentication_enabled=authentication_enabled,
        last_updated_at=last_updated_at,
        event_queue=dml_event_handler,
        event_recorder=event_recorder,
        webhooks_allowed_hosts=webhooks_allowed_hosts,
        cache_for_dataloaders=cache_for_dataloaders,
        read_only=read_only,
        secret=secret,
        token_store=token_store,
        email_sender=email_sender,
        span_cost_calculator=span_cost_calculator,
        experiment_runner=experiment_runner,
        sandbox_session_manager=sandbox_session_manager,
        sandbox_runtime=sandbox_runtime,
        encrypt=encryption_service.encrypt,
        decrypt=encryption_service.decrypt,
    )
    if enable_prometheus:
        from phoenix.server.prometheus import PrometheusMiddleware

        middlewares.append(Middleware(PrometheusMiddleware))
    # Innermost, so every BaseHTTPMiddleware above gets a response (see its docstring).
    middlewares.append(Middleware(ClientDisconnectMiddleware))
    grpc_interceptors: list[ServerInterceptor] = []
    grpc_interceptors.append(DbDiskUsageInterceptor(db))
    docs_mcp_server = (
        MintlifyDocsMCPServer()
        if not get_env_disable_agent_assistant() and get_env_allow_external_resources()
        else None
    )
    app = FastAPI(
        title="Arize-Phoenix REST API",
        version=REST_API_VERSION,
        lifespan=_lifespan(
            db=db,
            read_only=read_only,
            grpc_port=grpc_port,
            grpc_host=grpc_host,
            initial_annotation_precursors=startup_annotation_precursors,
            bulk_inserter=bulk_inserter,
            dml_event_handler=dml_event_handler,
            event_recorder=event_recorder,
            trace_data_sweeper=trace_data_sweeper,
            agent_session_sweeper=agent_session_sweeper,
            experiment_sweeper=experiment_sweeper,
            generative_model_store=generative_model_store,
            model_cost_manifest_fetcher=model_cost_manifest_fetcher,
            system_settings=system_settings,
            db_disk_usage_monitor=DbDiskUsageMonitor(db, email_sender),
            experiment_runner=experiment_runner,
            sandbox_session_manager=sandbox_session_manager,
            sandbox_runtime=sandbox_runtime,
            online_eval_span_producer=online_eval_span_producer,
            online_eval_consumer=online_eval_consumer,
            online_eval_session_consumer=online_eval_session_consumer,
            online_eval_trace_consumer=online_eval_trace_consumer,
            online_eval_session_producer=online_eval_session_producer,
            online_eval_trace_producer=online_eval_trace_producer,
            cleanup_worker=cleanup_worker,
            delivery_worker=delivery_worker,
            grpc_interceptors=grpc_interceptors,
            token_store=token_store,
            tracer_provider=tracer_provider,
            lifespan_telemetry=lifespan_telemetry,
            enable_prometheus=enable_prometheus,
            shutdown_callbacks=shutdown_callbacks_list,
            startup_callbacks=startup_callbacks_list,
            scaffolder_config=scaffolder_config,
            welcome_message=welcome_message,
            docs_mcp_server=docs_mcp_server,
            secret=secret,
        ),
        middleware=middlewares,
        exception_handlers={
            HTTPException: plain_text_http_exception_handler,
            AgentSessionConflict: agent_session_conflict_handler,
            ClientDisconnect: client_disconnect_handler,
        },
        debug=debug,
        telemetry=_native_telemetry_config(
            tracer_provider=tracer_provider, logger_provider=logger_provider
        ),
        swagger_ui_parameters={
            "defaultModelsExpandDepth": -1,  # hides the schema section in the Swagger UI
        },
    )
    app.include_router(create_v1_router(authentication_enabled))
    app.include_router(create_client_errors_router(authentication_enabled))
    if not get_env_disable_agent_assistant():
        app.include_router(create_legacy_agents_router(authentication_enabled))
        app.include_router(create_agents_router(authentication_enabled))
    app.include_router(router)
    app.include_router(graphql_router)
    app.include_router(auth_md_router)
    if authentication_enabled:
        app.include_router(oauth2_as_well_known_router)
        # Only register LDAP endpoint if LDAP is configured
        app.include_router(create_auth_router(ldap_enabled=ldap_config is not None))
        app.include_router(oauth2_as_router)
        app.include_router(oauth2_router)
    # RFC 8414 §3 / RFC 9728 §3.1 path-inserted well-known aliases. Under a root
    # path the issuer carries a path component, and spec-following discovery puts
    # the well-known segment between host and path — a URL at the *host root*,
    # outside the root path. Starlette matches such routes as-is (root_path is
    # only stripped when present), so registering them here makes discovery work
    # for any reverse proxy that forwards /.well-known/* to Phoenix unmodified.
    if host_root_path := get_env_host_root_path():
        app.add_api_route(
            f"/.well-known/oauth-protected-resource{host_root_path}",
            protected_resource_metadata,
            methods=["GET", "HEAD"],
            include_in_schema=False,
        )
        # The MCP PRM handler 404s by itself when the mount is disabled. The /mcp
        # literal mirrors the path-appended route in auth_md.py, whose handler
        # verifies it against the mcp_mount_path state so drift cannot be silent.
        app.add_api_route(
            f"/.well-known/oauth-protected-resource{host_root_path}/mcp",
            mcp_protected_resource_metadata,
            methods=["GET", "HEAD"],
            include_in_schema=False,
        )
        if authentication_enabled:
            for well_known in ("oauth-authorization-server", "openid-configuration"):
                app.add_api_route(
                    f"/.well-known/{well_known}{host_root_path}",
                    authorization_server_metadata,
                    methods=["GET", "HEAD"],
                    include_in_schema=False,
                    dependencies=[Depends(authorization_server_enabled)],
                )

    def _openapi() -> dict[str, Any]:
        """Generate the OpenAPI schema served to Swagger UI.

        In production, only routes under ``/v1`` are included. In dev mode,
        agent routes (``/agents``) are also exposed so they appear in Swagger UI.
        """
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            openapi_version=app.openapi_version,
            description=app.description,
            routes=app.routes,
            separate_input_output_schemas=False,
        )
        prefixes = ("/v1", "/agents") if dev else ("/v1",)
        schema["paths"] = {
            path: ops for path, ops in schema["paths"].items() if path.startswith(prefixes)
        }
        app.openapi_schema = schema
        return schema

    app.openapi = _openapi  # type: ignore[method-assign]
    external_skills = load_external_skills()
    app.state.agent_skills = merge_skills(load_skills(PXI_SKILLS_ROOTS), external_skills)
    mcp_http_app = None
    mcp_code_mode_sandbox = None
    if mcp_mount_path is not None:
        # Build after ``app.openapi`` is customized so the generated tools mirror
        # the same /v1 schema, and mount before the static UI ("/") catch-all so
        # requests to the MCP endpoint are not swallowed by it. The app's
        # lifespan (its session manager) is entered in ``_lifespan`` above.
        mcp_http_app, mcp_code_mode_sandbox = create_phoenix_mcp_app(
            app,
            monty_runtime=sandbox_runtime.monty,
            db=db,
            read_only=read_only,
            external_skills=external_skills,
        )
        # The guard reads scope["user"], so it is installed exactly when the
        # AuthenticationMiddleware that populates it is (token_store above).
        app.mount(
            mcp_mount_path,
            BearerAuthGuard(mcp_http_app) if token_store is not None else mcp_http_app,
        )
        # Starlette mounts do not match the bare mount path, which is the URL MCP
        # clients are configured with; rewrite it to the mount root before routing.
        app.add_middleware(MountPathNormalizer)
    app.state.mcp_http_app = mcp_http_app
    # FastMCP adapter backed by ``sandbox_runtime.monty``. None unless code mode
    # is enabled for the mount.
    app.state.mcp_code_mode_sandbox = mcp_code_mode_sandbox
    # Consumed by the OAuth2 authorization server (resource-indicator validation)
    # and the protected-resource metadata routes; None when the mount is disabled.
    app.state.mcp_mount_path = mcp_mount_path
    # The agent's own instance, independent of the mount and its configuration:
    # PHOENIX_AGENTS_ENABLE_MCP_CODE_MODE, not PHOENIX_ENABLE_MCP_CODE_MODE,
    # selects its code-mode surface. Read-only: mutations belong to the agent's
    # editing tools, which route approval through the user. Its sandbox takes
    # the ``agent`` admission class, capped one below the worker pool size:
    # consumers compete for workers and a loser waits at checkout, but no
    # consumer can hold them all.
    pxi_mcp_server = None
    pxi_mcp_sandbox = None
    if not get_env_disable_agent_assistant():
        pxi_mcp_server, pxi_mcp_sandbox = build_phoenix_mcp_server(
            app,
            monty_runtime=sandbox_runtime.monty,
            code_mode=get_env_agents_mcp_code_mode(),
            monty_consumer="agent",
            read_only=True,
            db=db,
            # PXI reaches GraphQL through the `phoenix-gql` shell builtin, which
            # carries the mutation policy and the approval gate. These tools
            # stand in only where the bash capability, and the builtin with it,
            # is off.
            graphql_tools=get_env_phoenix_agents_disable_bash(),
            skills_roots=PXI_SKILLS_ROOTS,
            external_skills=external_skills,
        )
    app.state.pxi_mcp_server = pxi_mcp_server
    app.state.pxi_mcp_sandbox = pxi_mcp_sandbox
    app.add_middleware(GZipMiddleware)
    static_dir = SERVER_DIR / "static"
    web_manifest_path = static_dir / ".vite" / "manifest.json"
    has_built_ui = web_manifest_path.is_file()
    if dev:
        static_dir.mkdir(parents=True, exist_ok=True)
    if serve_ui and not dev and not has_built_ui:
        logger.warning(
            "Phoenix UI is not mounted because built frontend assets are missing at %s. "
            "The package may be missing bundled UI files.",
            web_manifest_path,
        )
    if serve_ui and (dev or has_built_ui):
        oauth2_idps = [
            OAuth2Idp(name=config.idp_name, displayName=config.idp_display_name)
            for config in oauth2_client_configs or []
        ]
        auto_login_idp_name = next(
            (config.idp_name for config in (oauth2_client_configs or []) if config.auto_login), None
        )
        app.mount(
            "/",
            app=Static(
                directory=static_dir,
                app_config=AppConfig(
                    is_development=dev,
                    authentication_enabled=authentication_enabled,
                    web_manifest_path=web_manifest_path,
                    oauth2_idps=oauth2_idps,
                    password_reset_email_enabled=email_sender is not None,
                    basic_auth_disabled=basic_auth_disabled,
                    ldap_enabled=ldap_config is not None,
                    # Disable manual user creation when LDAP disabled or no email attr
                    ldap_manual_user_creation_enabled=(
                        ldap_config.attr_email is not None if ldap_config else False
                    ),
                    auto_login_idp_name=auto_login_idp_name,
                    fullstory_org=Settings.fullstory_org,
                    scarf_sh_pixel_id=Settings.scarf_sh_pixel_id,
                    reo_client_id=Settings.reo_client_id,
                    management_url=management_url,
                    support_email=get_env_support_email(),
                    has_db_threshold=bool(
                        get_env_database_allocated_storage_capacity_gibibytes()
                        and get_env_database_usage_insertion_blocking_threshold_percentage()
                    ),
                    allow_external_resources=get_env_allow_external_resources(),
                    agent_assistant_disabled=get_env_disable_agent_assistant(),
                    agent_bash_disabled=get_env_phoenix_agents_disable_bash(),
                    # The mount decision above is the source of truth for whether
                    # /mcp exists; code mode only matters when the mount is live.
                    mcp_server_enabled=mcp_mount_path is not None,
                    mcp_code_mode_enabled=mcp_mount_path is not None and get_env_mcp_code_mode(),
                    auth_error_messages=dict(AUTH_ERROR_MESSAGES) if authentication_enabled else {},
                    dev_vite_port=dev_vite_port,
                ),
            ),
            name="static",
        )
    app.state.authentication_enabled = authentication_enabled
    app.state.oauth2_authorization_server_enabled = (
        authentication_enabled and get_env_enable_oauth2_authorization_server()
    )
    app.state.read_only = read_only
    app.state.password_reset_token_expiry = password_reset_token_expiry
    app.state.access_token_expiry = access_token_expiry
    app.state.refresh_token_expiry = refresh_token_expiry
    app.state.oauth2_clients = OAuth2Clients.from_configs(oauth2_client_configs or [])
    # Cache LDAPAuthenticator to avoid re-parsing TLS config on every login
    if ldap_config:
        from phoenix.server.ldap import LDAPAuthenticator

        app.state.ldap_authenticator = LDAPAuthenticator(ldap_config)
    app.state.db = db
    app.state.system_settings = system_settings
    app.state.email_sender = email_sender
    app.state.span_cost_calculator = span_cost_calculator
    app.state.encrypt = encryption_service.encrypt
    app.state.decrypt = encryption_service.decrypt
    app.state.span_queue_is_full = lambda: bulk_inserter.is_full
    app.state.docs_mcp_server = docs_mcp_server
    app.state.sandbox_session_manager = sandbox_session_manager
    app.state.sandbox_runtime = sandbox_runtime
    app.state.online_eval_span_producer = online_eval_span_producer
    app.state.online_eval_consumer = online_eval_consumer
    app.state.online_eval_session_consumer = online_eval_session_consumer
    app.state.online_eval_trace_consumer = online_eval_trace_consumer
    app.state.online_eval_session_producer = online_eval_session_producer
    app.state.online_eval_trace_producer = online_eval_trace_producer
    app.state.experiment_runner = experiment_runner
    app.state.graphql_schema = graphql_schema
    # Snapshot the provider allow-list once at app creation so the REST and
    # GraphQL surfaces answer from the same (startup-validated) value.
    allowed_provider_names = get_env_allowed_providers()
    app.state.allowed_provider_names = allowed_provider_names
    app.state.build_graphql_context = _get_build_graphql_context_function(
        db=db,
        system_settings=system_settings,
        span_cost_calculator=span_cost_calculator,
        experiment_runner=experiment_runner,
        sandbox_session_manager=sandbox_session_manager,
        sandbox_runtime=sandbox_runtime,
        encrypt=encryption_service.encrypt,
        decrypt=encryption_service.decrypt,
        cache_for_dataloaders=cache_for_dataloaders,
        last_updated_at=last_updated_at,
        event_queue=dml_event_handler,
        event_recorder=event_recorder,
        webhooks_allowed_hosts=webhooks_allowed_hosts,
        allowed_provider_names=allowed_provider_names,
        read_only=read_only,
        authentication_enabled=authentication_enabled,
        secret=secret,
        token_store=token_store,
        email_sender=email_sender,
        app=app,
    )
    app = _add_get_token_store_method(app=app, token_store=token_store)
    if allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    # Added after (= outside) the credentialed allowlist middleware so it wins
    # on its paths: browser-based OAuth public clients fetch these anonymous
    # endpoints from origins that cannot be known in advance. The cookie-honoring
    # OAuth endpoints (/oauth2/authorize is navigated to; the consent decision
    # endpoint enforces a strict Origin check) are deliberately not listed.
    #
    # The MCP endpoint joins the set when mounted: browser-based MCP clients call
    # it directly with a bearer token, which is not an ambient credential (a
    # hostile page cannot make the browser attach it), and they must be able to
    # read the session id and the 401 challenge that bootstraps their OAuth flow.
    # The path set is shared with the CSRF origin validator, which bypasses
    # exactly these surfaces.
    app.add_middleware(
        AnonymousCorsMiddleware,
        paths=anonymous_surfaces,
        expose_headers="Mcp-Session-Id, WWW-Authenticate" if mcp_mount_path is not None else "",
    )
    # Sandboxes execute_browser_action scripts at the platform level: a worker adopts the
    # CSP of its script response, so the worker asset gets connect-src 'none'
    # (see the middleware's docstring).
    app.add_middleware(JSSandboxWorkerCSPMiddleware)
    return app


def _validate_oauth2_idp_names(oauth2_client_configs: Sequence[OAuth2ClientConfig]) -> None:
    collisions = sorted(
        config.idp_name
        for config in oauth2_client_configs
        if config.idp_name.lower() in _RESERVED_OAUTH2_IDP_NAMES
    )
    if collisions:
        names = ", ".join(collisions)
        reserved = ", ".join(sorted(_RESERVED_OAUTH2_IDP_NAMES))
        raise ValueError(
            f"OAuth2 identity provider names cannot use reserved authorization server paths: "
            f"{names}. Reserved names: {reserved}."
        )


def _native_telemetry_config(
    *,
    tracer_provider: Optional["TracerProvider"],
    logger_provider: Optional["LoggerProvider"],
) -> TelemetryConfig:
    """Configure FastAPI's native OpenTelemetry support.

    Request spans and log events go only to Phoenix's own providers (when server
    instrumentation or log export is enabled), never to global providers that a host
    process may have configured. Metrics stay off because the server exposes its
    metrics through Prometheus instead.
    """
    config: TelemetryConfig = {"metrics": False, "auto_configure": False}
    if tracer_provider is not None:
        config["tracer_provider"] = tracer_provider
    else:
        config["tracing"] = False
    if logger_provider is not None:
        config["logger_provider"] = logger_provider
    else:
        config["logs"] = False
    return config


def _add_get_token_store_method(*, app: FastAPI, token_store: Optional[JwtStore]) -> FastAPI:
    """
    Dynamically adds a `get_token_store` method to the app's `state`.
    """
    app.state._token_store = token_store

    def get_token_store(self: StarletteState) -> JwtStore:
        if (token_store := self._token_store) is None:
            raise ValueError("token store is not set on the app")
        assert isinstance(token_store, JwtStore)
        return token_store

    app.state.get_token_store = MethodType(get_token_store, app.state)
    return app


def _get_build_graphql_context_function(
    *,
    db: DbSessionFactory,
    system_settings: SystemSettings,
    span_cost_calculator: SpanCostCalculator,
    experiment_runner: ExperimentRunner,
    sandbox_session_manager: SandboxSessionManager,
    sandbox_runtime: SandboxRuntimeContext,
    encrypt: Callable[[bytes], bytes],
    decrypt: Callable[[bytes], bytes],
    cache_for_dataloaders: Optional[CacheForDataLoaders],
    last_updated_at: CanGetLastUpdatedAt,
    event_queue: CanPutItem[DmlEvent],
    event_recorder: EventRecorder,
    webhooks_allowed_hosts: Sequence[AllowedHost],
    allowed_provider_names: Optional[frozenset[str]],
    read_only: bool,
    authentication_enabled: bool,
    secret: Optional[SecretStr],
    token_store: Optional[TokenStore],
    email_sender: Optional[EmailSender],
    app: Optional[FastAPI] = None,
) -> Callable[[Optional[PhoenixUser]], Context]:
    """Factory for creating GraphQL context."""

    def build_graphql_context(user: Optional[PhoenixUser] = None) -> Context:
        scope: dict[str, Any] = {"type": "http"}
        if app is not None:
            scope["app"] = app
        if user is not None:
            scope["user"] = user
        request = Request(scope)
        return build_context(
            db=db,
            settings=system_settings,
            span_cost_calculator=span_cost_calculator,
            experiment_runner=experiment_runner,
            sandbox_session_manager=sandbox_session_manager,
            sandbox_runtime=sandbox_runtime,
            encrypt=encrypt,
            decrypt=decrypt,
            cache_for_dataloaders=cache_for_dataloaders,
            last_updated_at=last_updated_at,
            event_queue=event_queue,
            event_recorder=event_recorder,
            webhooks_allowed_hosts=webhooks_allowed_hosts,
            allowed_provider_names=allowed_provider_names,
            read_only=read_only,
            auth_enabled=authentication_enabled,
            secret=secret,
            token_store=token_store,
            email_sender=email_sender,
            request=request,
        )

    return build_graphql_context


def _warn_if_missing_aioboto3() -> None:
    """
    Check if boto3 is installed without aioboto3 and log a warning.

    This helps users who have boto3 installed but haven't migrated to
    aioboto3 for Phoenix's AWS Bedrock integration in Playground.
    """

    try:
        import aioboto3  # type: ignore[import-untyped] # noqa: F401

        return
    except ImportError:
        try:
            import boto3  # type: ignore[import-untyped] # noqa: F401

            logger.warning(
                "boto3 is installed but aioboto3 is not. To use AWS Bedrock models "
                "in Playground, install aioboto3: pip install aioboto3"
            )
        except ImportError:
            pass
