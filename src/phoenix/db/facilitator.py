from __future__ import annotations

import asyncio
import logging
import secrets
from asyncio import gather
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Optional, TypeAlias, Union

import sqlalchemy as sa
from pydantic import SecretStr
from sqlalchemy.dialects.postgresql import insert as insert_postgresql
from sqlalchemy.dialects.sqlite import insert as insert_sqlite
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.dml import ReturningDelete

from phoenix import config
from phoenix.auth import (
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    DEFAULT_SECRET_LENGTH,
    DEFAULT_SYSTEM_EMAIL,
    DEFAULT_SYSTEM_USERNAME,
    compute_password_hash,
    is_valid_password,
)
from phoenix.config import (
    LDAPConfig,
    get_env_admins,
    get_env_default_admin_initial_password,
    get_env_default_retention_policy_days,
    get_env_disable_basic_auth,
    get_env_oauth2_settings,
)
from phoenix.db import models
from phoenix.db.constants import DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID
from phoenix.db.enums import ENUM_COLUMNS
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.types.annotation_configs import (
    AnnotationType,
    CategoricalAnnotationConfig,
    CategoricalAnnotationValue,
    OptimizationDirection,
)
from phoenix.db.types.trace_retention import (
    MaxDaysRule,
    TraceRetentionCronExpression,
    TraceRetentionRule,
)
from phoenix.server.cost_tracking.apply_manifest import apply_manifest_if_newer
from phoenix.server.cost_tracking.manifest import BUNDLED_MANIFEST_PATH, parse_manifest
from phoenix.server.email.types import WelcomeEmailSender
from phoenix.server.jwt_store import end_sessions
from phoenix.server.types import DbSessionFactory

logger = logging.getLogger(__name__)

USER_FEEDBACK_ANNOTATION_NAME = "user_feedback"


class Facilitator:
    """
    Facilitates the creation of database records necessary for Phoenix to function. This includes
    ensuring that all enum values are present in their respective tables, ensuring that all user
    roles are present, and ensuring that the admin user has a password hash. These tasks will be
    carried out as callbacks at the very beginning of Starlette's lifespan process.
    """

    def __init__(
        self,
        *,
        db: DbSessionFactory,
        email_sender: Optional[WelcomeEmailSender] = None,
    ) -> None:
        self._db = db
        self._email_sender = email_sender

    async def __call__(self) -> None:
        for fn in (
            _ensure_enums,
            _ensure_user_roles,
            _ensure_project_read_policies,
            _get_system_user_id,
            partial(_ensure_admins, email_sender=self._email_sender),
            _ensure_default_project_trace_retention_policy,
            _ensure_model_costs,
            _ensure_builtin_evaluators,
            _ensure_user_feedback_annotation_config,
            _ensure_sandbox_providers,
            _ensure_oauth2_clients,
            _delete_expired_oauth2_authorization_codes,
            _delete_expired_childless_records,
        ):
            await fn(self._db)


async def _ensure_enums(db: DbSessionFactory) -> None:
    """
    Ensure that all enum values are present in their respective tables. If any values are missing,
    they will be added. If any values are present in the database but not in the enum, an error will
    be raised. This function is idempotent: it will not add duplicate values to the database.
    """
    for column in ENUM_COLUMNS:
        table = column.class_
        assert isinstance(column.type, sa.Enum)
        async with db() as session:
            existing = set(await session.scalars(sa.select(column)))
            expected = set(column.type.enums)
            if unexpected := existing - expected:
                raise ValueError(f"Unexpected values in {table.name}.{column.key}: {unexpected}")
            if not (missing := expected - existing):
                continue
            await session.execute(sa.insert(table), [{column.key: v} for v in missing])


_PolicyName: TypeAlias = str
_PolicyDescription: TypeAlias = str

_DEFAULT_PROJECT_READ_POLICIES: dict[
    models.UserRoleName, tuple[_PolicyName, _PolicyDescription]
] = {
    "ADMIN": ("Admin project read", "Lets admins read every project."),
    "SYSTEM": (
        "System project read",
        "Lets the system account, used by the admin secret, read every project.",
    ),
}


async def _ensure_project_read_policies(db: DbSessionFactory) -> None:
    """Restore project-wide read grants for admins and the admin-secret system account."""
    insert = insert_postgresql if db.dialect is SupportedSQLDialect.POSTGRESQL else insert_sqlite
    async with db() as session:
        # Databases created directly from ORM metadata lack the migration's built-in sets.
        await session.execute(
            insert(models.PermissionSet)
            .values(name="Resource Viewer", is_built_in=True)
            .on_conflict_do_nothing()
        )
        viewer_id = (
            await session.scalars(
                sa.select(models.PermissionSet.id).filter_by(
                    name="Resource Viewer", is_built_in=True
                )
            )
        ).one()
        await session.execute(
            insert(models.PermissionSetItem)
            .values(permission_set_id=viewer_id, permission="read")
            .on_conflict_do_nothing()
        )
        role_ids = {
            name: id_
            async for name, id_ in await session.stream(
                sa.select(models.UserRole.name, models.UserRole.id).where(
                    models.UserRole.name.in_(_DEFAULT_PROJECT_READ_POLICIES)
                )
            )
        }
        await session.execute(
            insert(models.AccessPolicy)
            .values(
                [
                    dict(
                        name=policy_name,
                        description=description,
                        user_role_id=role_ids[role_name],
                        permission_set_id=viewer_id,
                        resource_type=models.Project.__tablename__,
                    )
                    for role_name, (policy_name, description) in (
                        _DEFAULT_PROJECT_READ_POLICIES.items()
                    )
                    if role_name in role_ids
                ]
            )
            .on_conflict_do_nothing()
        )


async def _ensure_user_roles(db: DbSessionFactory) -> None:
    """Ensure system and admin accounts exist.

    Apply a custom initial admin password only if the existing account still requires reset
    and retains the default password. Invalidate its pending password resets and sessions.
    """
    initial_password = get_env_default_admin_initial_password()
    default_admin: Optional[models.LocalUser] = None
    async with db() as session:
        role_ids: dict[models.UserRoleName, int] = {
            name: id_
            async for name, id_ in await session.stream(
                sa.select(models.UserRole.name, models.UserRole.id)
            )
        }
        existing_roles: list[models.UserRoleName] = [
            name
            async for name in await session.stream_scalars(
                sa.select(sa.distinct(models.UserRole.name)).join_from(models.User, models.UserRole)
            )
        ]
        if (
            "SYSTEM" not in existing_roles
            and (system_role_id := role_ids.get("SYSTEM")) is not None
        ):
            system_user = models.LocalUser(
                user_role_id=system_role_id,
                username=DEFAULT_SYSTEM_USERNAME,
                email=DEFAULT_SYSTEM_EMAIL,
                reset_password=False,
                password_salt=secrets.token_bytes(DEFAULT_SECRET_LENGTH),
                password_hash=secrets.token_bytes(DEFAULT_SECRET_LENGTH),
            )
            session.add(system_user)
        if (admin_role_id := role_ids.get("ADMIN")) is not None:
            if "ADMIN" not in existing_roles:
                salt = secrets.token_bytes(DEFAULT_SECRET_LENGTH)
                compute = partial(compute_password_hash, password=initial_password, salt=salt)
                loop = asyncio.get_running_loop()
                hash_ = await loop.run_in_executor(None, compute)
                admin_user = models.LocalUser(
                    user_role_id=admin_role_id,
                    username=DEFAULT_ADMIN_USERNAME,
                    email=DEFAULT_ADMIN_EMAIL,
                    password_salt=salt,
                    password_hash=hash_,
                    reset_password=True,
                )
                session.add(admin_user)
            elif initial_password.get_secret_value() != DEFAULT_ADMIN_PASSWORD:
                default_admin = await session.scalar(
                    sa.select(models.LocalUser).where(
                        models.LocalUser.user_role_id == admin_role_id,
                        models.LocalUser.email == DEFAULT_ADMIN_EMAIL,
                        models.LocalUser.reset_password.is_(True),
                    )
                )
        await session.flush()

    if (
        default_admin is None
        or not (original_salt := default_admin.password_salt)
        or not (original_hash := default_admin.password_hash)
    ):
        return
    loop = asyncio.get_running_loop()
    has_default_password = partial(
        is_valid_password,
        password=SecretStr(DEFAULT_ADMIN_PASSWORD),
        salt=original_salt,
        password_hash=original_hash,
    )
    if not await loop.run_in_executor(None, has_default_password):
        return
    salt = secrets.token_bytes(DEFAULT_SECRET_LENGTH)
    compute = partial(compute_password_hash, password=initial_password, salt=salt)
    hash_ = await loop.run_in_executor(None, compute)
    async with db() as session:
        # A live replica may change the account while bootstrap verifies and hashes passwords.
        updated_id = await session.scalar(
            sa.update(models.LocalUser)
            .where(
                models.LocalUser.id == default_admin.id,
                models.LocalUser.user_role_id == admin_role_id,
                models.LocalUser.email == DEFAULT_ADMIN_EMAIL,
                models.LocalUser.reset_password.is_(True),
                models.LocalUser.password_salt == original_salt,
                models.LocalUser.password_hash == original_hash,
            )
            .values(password_salt=salt, password_hash=hash_)
            .returning(models.LocalUser.id)
        )
        if updated_id is not None:
            # This process's token store has not started, so local cache eviction is unnecessary.
            await session.execute(
                sa.delete(models.PasswordResetToken).where(
                    models.PasswordResetToken.user_id == updated_id
                )
            )
            await end_sessions(session, updated_id)
    if updated_id is not None:
        logger.info(
            "Applied PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD to the default admin account, "
            "which still had the default password, and ended its existing sessions"
        )


PHOENIX_CLI_OAUTH2_CLIENT_ID = "phoenix-cli"
PHOENIX_CLI_OAUTH2_CLIENT_NAME = "Phoenix CLI"
PHOENIX_CLI_OAUTH2_REDIRECT_URIS = ["http://127.0.0.1/callback"]


async def _ensure_oauth2_clients(db: DbSessionFactory) -> None:
    """Idempotently seed and reconcile the first-party Phoenix CLI OAuth2 client."""
    async with db() as session:
        existing = await session.scalar(
            sa.select(models.OAuth2Client).where(
                models.OAuth2Client.client_id == PHOENIX_CLI_OAUTH2_CLIENT_ID
            )
        )
        if existing is not None:
            if existing.redirect_uris != PHOENIX_CLI_OAUTH2_REDIRECT_URIS:
                existing.redirect_uris = list(PHOENIX_CLI_OAUTH2_REDIRECT_URIS)
            return
        session.add(
            models.OAuth2Client(
                client_id=PHOENIX_CLI_OAUTH2_CLIENT_ID,
                name=PHOENIX_CLI_OAUTH2_CLIENT_NAME,
                redirect_uris=list(PHOENIX_CLI_OAUTH2_REDIRECT_URIS),
                grant_types=["authorization_code", "refresh_token"],
                token_endpoint_auth_method="none",
                is_first_party=True,
            )
        )
        await session.flush()


async def _delete_expired_oauth2_authorization_codes(db: DbSessionFactory) -> None:
    """Remove authorization codes past their TTL so unredeemed approvals leave no residue."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        deleted_ids = (
            await session.scalars(
                sa.delete(models.OAuth2AuthorizationCode)
                .where(models.OAuth2AuthorizationCode.expires_at <= now)
                .returning(models.OAuth2AuthorizationCode.id)
            )
        ).all()
        if deleted_ids:
            logger.info("Deleted %s expired OAuth2 authorization codes", len(deleted_ids))


async def _get_system_user_id(db: DbSessionFactory) -> None:
    """
    Set the system user ID in the config. This is used to identify the system user in the database.
    """
    async with db() as session:
        system_user_id = await session.scalar(
            sa.select(models.User.id)
            .join(models.UserRole)
            .where(models.UserRole.name == "SYSTEM")
            .order_by(models.User.id)
            .limit(1)
        )
    if system_user_id is None:
        raise ValueError("System user not found in database")
    config.SYSTEM_USER_ID = system_user_id


async def _ensure_user_feedback_annotation_config(db: DbSessionFactory) -> None:
    """
    Ensure the app-owned user feedback annotation config exists.

    Existing configs named "user_feedback" are left unchanged so startup is idempotent and
    does not overwrite user data if a deployment already has a config with that name.
    """
    async with db() as session:
        existing_config_id = await session.scalar(
            sa.select(models.AnnotationConfig.id).where(
                models.AnnotationConfig.name == USER_FEEDBACK_ANNOTATION_NAME
            )
        )
        if existing_config_id is not None:
            return
        session.add(
            models.AnnotationConfig(
                name=USER_FEEDBACK_ANNOTATION_NAME,
                config=CategoricalAnnotationConfig(
                    type=AnnotationType.CATEGORICAL.value,
                    description="User feedback labels for traces.",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="positive", score=1.0),
                        CategoricalAnnotationValue(label="negative", score=0.0),
                    ],
                ),
            )
        )


async def _ensure_admins(
    db: DbSessionFactory,
    *,
    email_sender: Optional[WelcomeEmailSender] = None,
) -> None:
    """
    Ensure that all startup admin users are present in the database. If any are missing, they will
    be added. Existing records will not be modified.
    """
    if not (admins := get_env_admins()):
        return
    disable_basic_auth = get_env_disable_basic_auth()
    async with db() as session:
        existing_emails = set(
            await session.scalars(
                sa.select(models.User.email).where(models.User.email.in_(admins.keys()))
            )
        )
        admins = {
            email: username for email, username in admins.items() if email not in existing_emails
        }
        if not admins:
            return
        existing_usernames = set(
            await session.scalars(
                sa.select(models.User.username).where(models.User.username.in_(admins.values()))
            )
        )
        admins = {
            email: username
            for email, username in admins.items()
            if username not in existing_usernames
        }
        if not admins:
            return
        admin_role_id = await session.scalar(sa.select(models.UserRole.id).filter_by(name="ADMIN"))
        assert admin_role_id is not None, "Admin role not found in database"

        # Determine which auth method to use for admin users
        # Priority: LOCAL (if enabled) > LDAP (if configured and no OAuth2) > OAuth2
        # Use try/except to handle invalid configurations gracefully
        try:
            ldap_config = LDAPConfig.from_env()
        except Exception:
            ldap_config = None
        try:
            oauth2_configs = get_env_oauth2_settings()
        except Exception:
            oauth2_configs = []
        use_ldap = disable_basic_auth and ldap_config is not None and not oauth2_configs

        user: models.User
        for email, username in admins.items():
            if not disable_basic_auth:
                user = models.LocalUser(
                    email=email,
                    username=username,
                    password_salt=secrets.token_bytes(DEFAULT_SECRET_LENGTH),
                    password_hash=secrets.token_bytes(DEFAULT_SECRET_LENGTH),
                )
            elif use_ldap:
                user = models.LDAPUser(
                    email=email,
                    username=username,
                )
            else:
                user = models.OAuth2User(
                    email=email,
                    username=username,
                )
            user.user_role_id = admin_role_id
            session.add(user)
        await session.flush()
    if email_sender is None:
        return
    for exc in await gather(
        *(email_sender.send_welcome_email(email, username) for email, username in admins.items()),
        return_exceptions=True,
    ):
        if isinstance(exc, Exception):
            logger.error("Failed to send welcome email (%s)", type(exc).__name__)


_CHILDLESS_RECORD_DELETION_GRACE_PERIOD_DAYS = 1


def _stmt_to_delete_expired_childless_records(
    table: type[models.HasId],
    foreign_key: Union[InstrumentedAttribute[int], InstrumentedAttribute[Optional[int]]],
) -> ReturningDelete[tuple[int]]:
    """
    Creates a SQLAlchemy DELETE statement to permanently remove childless records.

    Args:
        table: The table model class that has a deleted_at column
        foreign_key: The foreign key attribute to check for child relationships

    Returns:
        A DELETE statement that removes childless records marked for deletion more than
        _CHILDLESS_RECORD_DELETION_GRACE_PERIOD_DAYS days ago
    """  # noqa: E501
    if not hasattr(table, "deleted_at"):
        raise TypeError("Table must have a 'deleted_at' column")
    cutoff_time = datetime.now(timezone.utc) - timedelta(
        days=_CHILDLESS_RECORD_DELETION_GRACE_PERIOD_DAYS
    )
    return (
        sa.delete(table)
        .where(table.deleted_at.isnot(None))
        .where(table.deleted_at < cutoff_time)
        .where(~sa.exists().where(table.id == foreign_key))
        .returning(table.id)
    )


async def _delete_expired_childless_records_on_generative_models(
    db: DbSessionFactory,
) -> None:
    """
    Permanently deletes childless GenerativeModel records that have been marked for deletion.

    This function removes GenerativeModel records that:
    - Have been marked for deletion (deleted_at is not NULL)
    - Were marked more than 1 day ago (grace period expired)
    - Have no associated SpanCost records (childless)

    This cleanup is necessary to remove orphaned records that may have been left behind
    due to previous migrations or deletions.
    """  # noqa: E501
    stmt = _stmt_to_delete_expired_childless_records(
        models.GenerativeModel,
        models.SpanCost.model_id,
    )
    async with db() as session:
        result = (await session.scalars(stmt)).all()
    if result:
        logger.info(f"Permanently deleted {len(result)} expired childless GenerativeModel records")
    else:
        logger.debug("No expired childless GenerativeModel records found for permanent deletion")


async def _delete_expired_childless_records(
    db: DbSessionFactory,
) -> None:
    """
    Permanently deletes childless records across all relevant tables.

    This function runs the deletion process for all table types that support soft deletion,
    handling any exceptions that occur during the process. Only records that have been
    marked for deletion for more than the grace period (1 day) are permanently removed.
    """  # noqa: E501
    exceptions = await gather(
        _delete_expired_childless_records_on_generative_models(db),
        return_exceptions=True,
    )
    for exc in exceptions:
        if isinstance(exc, Exception):
            logger.error(f"Failed to delete childless records: {exc}")


async def _ensure_default_project_trace_retention_policy(db: DbSessionFactory) -> None:
    """
    Ensures the default trace retention policy (id=1) exists in the database. Default policy
    applies to all projects without a specific policy (i.e. foreign key is null).

    This function checks for the presence of the default trace retention policy and
    creates it if missing. The default trace retention policy:

        - Has ID=0
        - Is named "Default"
        - Runs every Sunday at midnight UTC (cron: "0 0 * * 0")
        - Retains traces indefinitely

    If the default policy already exists, this function makes no changes.

    Args:
        db (DbSessionFactory): An async SQLAlchemy session factory.

    Returns:
        None
    """
    assert DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID == 0
    async with db() as session:
        if await session.scalar(
            sa.select(
                sa.exists().where(
                    models.ProjectTraceRetentionPolicy.id
                    == DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID
                )
            )
        ):
            return
        cron_expression = TraceRetentionCronExpression(root="0 0 * * 0")
        rule = TraceRetentionRule(
            root=MaxDaysRule(max_days=get_env_default_retention_policy_days())
        )
        await session.execute(
            sa.insert(models.ProjectTraceRetentionPolicy),
            [
                {
                    "id": DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID,
                    "name": "Default",
                    "cron_expression": cron_expression,
                    "rule": rule,
                }
            ],
        )


_COST_MODEL_MANIFEST: Path = BUNDLED_MANIFEST_PATH


async def _ensure_model_costs(db: DbSessionFactory) -> None:
    """Apply bundled model prices unless the database has an equal or newer manifest."""
    # Prices are estimates, so a failure here must not stop the server from starting. The
    # prices already in the database stay in use, and the next startup or fetch tries again.
    try:
        manifest = parse_manifest(_COST_MODEL_MANIFEST.read_bytes())
        applied = await apply_manifest_if_newer(db, manifest)
    except Exception:
        logger.warning("Failed to apply the bundled model cost manifest at startup", exc_info=True)
        return
    if applied:
        logger.info(f"Applied the model cost manifest bundled with Phoenix, {applied}")


async def _ensure_sandbox_providers(db: DbSessionFactory) -> None:
    """Seed sandbox provider rows. Idempotent."""
    from phoenix.server.sandbox import SANDBOX_ADAPTER_METADATA  # noqa: PLC0415
    from phoenix.server.sandbox.sync import (  # noqa: PLC0415
        sync_languages,
        sync_sandbox_default_configs,
        sync_sandbox_providers,
    )

    async with db() as session:
        await sync_languages(session)
        await sync_sandbox_providers(session, SANDBOX_ADAPTER_METADATA)
        await sync_sandbox_default_configs(session, SANDBOX_ADAPTER_METADATA)


async def _ensure_builtin_evaluators(db: DbSessionFactory) -> None:
    """
    Synchronize the in-memory builtin evaluator registry to the database.

    This function ensures the `builtin_evaluators` table stays in sync with
    the in-memory registry. Builtin evaluators are part of the polymorphic
    evaluator hierarchy (inheriting from Evaluator), so we must upsert into
    both the base `evaluators` table and the `builtin_evaluators` subclass table.

    This function:
    1. Upserts all current builtin evaluators into base evaluators table
    2. Upserts corresponding records into builtin_evaluators subclass table
    3. Removes any stale evaluators no longer in the registry

    Safe to call multiple times (idempotent).
    """
    from phoenix.server.evaluators.services.builtin_sync import sync_builtin_evaluators

    await sync_builtin_evaluators(db)
