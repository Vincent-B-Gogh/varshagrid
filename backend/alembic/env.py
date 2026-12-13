"""Alembic migration environment for VarshaGrid CivicEye backend."""

from logging.config import fileConfig
import os
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import create_engine, event, pool
from sqlalchemy.engine import make_url

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Import Base and register ORM models WITHOUT importing app.db (avoids engine/dir side effects).
from app.base import Base  # noqa: E402
import app.models  # noqa: E402, F401
import app.monsoon_models  # noqa: E402, F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def get_database_url() -> str:
    """Resolve database URL from env vars, explicit Alembic config, or default path."""
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url

    configured_url = (config.get_main_option("sqlalchemy.url") or "").strip()
    if configured_url:
        return configured_url

    data_dir = Path(os.environ.get("CIVICEYE_DATA_DIR", str(BACKEND_ROOT / "data")))
    return f"sqlite:///{(data_dir / 'civiceye.db').as_posix()}"


def _is_sqlite_url(url: str) -> bool:
    return make_url(url).get_backend_name() == "sqlite"


def _set_sqlite_foreign_keys(connection, enabled: bool) -> None:
    """Toggle SQLite PRAGMA foreign_keys outside any active transaction.

    In SQLAlchemy 2.x, executing PRAGMA via exec_driver_sql triggers autobegin.
    Using the underlying DBAPI cursor avoids starting an implicit transaction and
    respects SQLite's requirement that PRAGMA foreign_keys changes occur outside
    an active transaction.
    """
    if connection.in_transaction():
        raise RuntimeError("Cannot change SQLite PRAGMA foreign_keys inside an active transaction.")
    dbapi_conn = connection.connection.dbapi_connection
    if getattr(dbapi_conn, "in_transaction", False):
        raise RuntimeError("Cannot change SQLite PRAGMA foreign_keys while DBAPI transaction is active.")
    cursor = dbapi_conn.cursor()
    try:
        cursor.execute(f"PRAGMA foreign_keys={'ON' if enabled else 'OFF'}")
    finally:
        cursor.close()


def _verify_sqlite_foreign_keys(connection) -> None:
    """Verify foreign-key integrity on the active migration connection before commit."""
    dbapi_conn = connection.connection.dbapi_connection
    cursor = dbapi_conn.cursor()
    try:
        violations = cursor.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        cursor.close()
    if violations:
        raise RuntimeError(
            f"SQLite foreign key integrity check failed before commit: {violations}"
        )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_database_url()
    is_sqlite = _is_sqlite_url(url)

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=is_sqlite,
        compare_type=True,
        # Models currently use Python-side ORM defaults (status, timestamps) rather than
        # SQL server_default expressions; keep False to avoid misleading drift diffs.
        compare_server_default=False,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    url = get_database_url()
    parsed = make_url(url)
    is_sqlite = parsed.get_backend_name() == "sqlite"

    if is_sqlite and parsed.database and parsed.database != ":memory:":
        Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)

    external_connection = config.attributes.get("connection")
    if external_connection is not None:
        _run_with_connection(external_connection)
        return

    connectable = create_engine(url, poolclass=pool.NullPool, future=True)
    if is_sqlite:
        @event.listens_for(connectable, "connect")
        def _on_sqlite_connect(dbapi_connection, _connection_record):
            # Disable pysqlite's implicit DML-only transaction mode so SQLAlchemy emits
            # an explicit BEGIN for every transaction, making DDL + DML atomic.
            dbapi_connection.isolation_level = None

        @event.listens_for(connectable, "begin")
        def _on_sqlite_begin(conn):
            conn.exec_driver_sql("BEGIN")

    try:
        with connectable.connect() as connection:
            _run_with_connection(connection)
    finally:
        connectable.dispose()


def _run_with_connection(connection) -> None:
    is_sqlite = connection.dialect.name == "sqlite"

    if is_sqlite:
        # Disable FK enforcement outside any transaction before batch table rebuilds so
        # DROP/RENAME on parent tables cannot trigger ON DELETE CASCADE on child rows.
        _set_sqlite_foreign_keys(connection, False)

    try:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=is_sqlite,
            transactional_ddl=True,
            compare_type=True,
            compare_server_default=False,
        )
        with context.begin_transaction():
            context.run_migrations()
            if is_sqlite:
                # Validate FK integrity on the same connection/transaction before COMMIT.
                _verify_sqlite_foreign_keys(connection)
    finally:
        if is_sqlite and not connection.in_transaction():
            _set_sqlite_foreign_keys(connection, True)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
