from contextlib import closing, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.runtime.migration import MigrationContext as RuntimeMigrationContext
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.engine import Engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _make_alembic_config(
    db_path: Path,
    *,
    script_location: Path | None = None,
    stdout: StringIO | None = None,
) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"), stdout=stdout or StringIO())
    if script_location is not None:
        cfg.set_main_option("script_location", str(script_location))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")
    return cfg


def test_fresh_database_lifecycle_tables_indexes_fk_and_downgrade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "fresh.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = _make_alembic_config(db_file)
    command.upgrade(cfg, "head")

    engine = create_engine(db_url, future=True)
    try:
        insp = inspect(engine)
        tables = set(insp.get_table_names())
        assert {"complaints", "complaint_status_history", "alembic_version"} <= tables

        complaint_cols = {c["name"] for c in insp.get_columns("complaints")}
        assert complaint_cols == {
            "id",
            "reference_code",
            "category",
            "description",
            "severity",
            "status",
            "latitude",
            "longitude",
            "jurisdiction",
            "ward_name",
            "assigned_to",
            "attachment_ref",
            "attachment_mime",
            "submitted_at",
            "updated_at",
        }
        history_cols = {c["name"] for c in insp.get_columns("complaint_status_history")}
        assert history_cols == {
            "id",
            "complaint_id",
            "from_status",
            "to_status",
            "assigned_to",
            "note",
            "changed_at",
        }

        complaint_indexes = {idx["name"]: idx for idx in insp.get_indexes("complaints")}
        history_indexes = {idx["name"]: idx for idx in insp.get_indexes("complaint_status_history")}
        assert len(complaint_indexes) + len(history_indexes) == 7
        assert complaint_indexes["ix_complaints_reference_code"]["unique"] == 1
        assert complaint_indexes["ix_complaints_coords"]["column_names"] == [
            "latitude",
            "longitude",
        ]
        for expected_idx in (
            "ix_complaints_category",
            "ix_complaints_severity",
            "ix_complaints_status",
            "ix_complaints_jurisdiction",
        ):
            assert expected_idx in complaint_indexes
        assert "ix_complaint_status_history_complaint_id" in history_indexes

        fks = insp.get_foreign_keys("complaint_status_history")
        assert len(fks) == 1
        assert fks[0]["referred_table"] == "complaints"
        assert fks[0]["constrained_columns"] == ["complaint_id"]
        assert fks[0]["referred_columns"] == ["id"]
        assert fks[0]["options"].get("ondelete") == "CASCADE"

        with engine.connect() as conn:
            ctx = RuntimeMigrationContext.configure(conn)
            assert ctx.get_current_revision() == "0002"
    finally:
        engine.dispose()

    # Verify ON DELETE CASCADE works at SQLite runtime with PRAGMA foreign_keys=ON
    with sqlite3.connect(db_file) as raw_conn:
        raw_conn.execute("PRAGMA foreign_keys=ON")
        raw_conn.execute(
            """
            INSERT INTO complaints (
                id, reference_code, category, description, severity, status,
                latitude, longitude, jurisdiction, submitted_at, updated_at
            ) VALUES (
                1, 'UE-PMC-2026-0001', 'waterlogging', 'Drain blocked at junction.',
                'HIGH', 'SUBMITTED', 18.52, 73.85, 'PMC',
                '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00'
            )
            """
        )
        raw_conn.execute(
            """
            INSERT INTO complaint_status_history (
                id, complaint_id, from_status, to_status, note, changed_at
            ) VALUES (
                1, 1, NULL, 'SUBMITTED', 'Initial report', '2026-12-01T00:00:00+00:00'
            )
            """
        )
        raw_conn.execute("DELETE FROM complaints WHERE id = 1")
        remaining_history = raw_conn.execute(
            "SELECT COUNT(*) FROM complaint_status_history"
        ).fetchone()[0]
        assert remaining_history == 0

    # Downgrade to base and confirm tables removed, then re-upgrade cleanly
    command.downgrade(cfg, "base")
    engine = create_engine(db_url, future=True)
    try:
        tables_after_downgrade = set(inspect(engine).get_table_names())
        assert "complaints" not in tables_after_downgrade
        assert "complaint_status_history" not in tables_after_downgrade
    finally:
        engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_engine(db_url, future=True)
    try:
        tables_after_reupgrade = set(inspect(engine).get_table_names())
        assert {"complaints", "complaint_status_history", "alembic_version"} <= tables_after_reupgrade
    finally:
        engine.dispose()

    # Offline SQL generation check
    sql_buf = StringIO()
    offline_cfg = _make_alembic_config(db_file, stdout=sql_buf)
    with redirect_stdout(sql_buf):
        command.upgrade(offline_cfg, "head", sql=True)
    generated_sql = sql_buf.getvalue()
    assert "CREATE TABLE complaints" in generated_sql
    assert "CREATE TABLE complaint_status_history" in generated_sql


def test_existing_pre_alembic_database_stamp_preserves_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "legacy_populated.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    # Create legacy pre-Alembic schema (unnamed PK & FK, ix_complaints_reference_code)
    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript(
            """
            CREATE TABLE complaints (
                id INTEGER NOT NULL,
                reference_code VARCHAR(32) NOT NULL,
                category VARCHAR(40) NOT NULL,
                description TEXT NOT NULL,
                severity VARCHAR(16) NOT NULL,
                status VARCHAR(24) NOT NULL,
                latitude FLOAT NOT NULL,
                longitude FLOAT NOT NULL,
                jurisdiction VARCHAR(16) NOT NULL,
                ward_name VARCHAR(120),
                assigned_to VARCHAR(120),
                attachment_ref VARCHAR(255),
                attachment_mime VARCHAR(64),
                submitted_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                PRIMARY KEY (id)
            );
            CREATE UNIQUE INDEX ix_complaints_reference_code ON complaints (reference_code);
            CREATE INDEX ix_complaints_category ON complaints (category);
            CREATE INDEX ix_complaints_severity ON complaints (severity);
            CREATE INDEX ix_complaints_status ON complaints (status);
            CREATE INDEX ix_complaints_jurisdiction ON complaints (jurisdiction);
            CREATE INDEX ix_complaints_coords ON complaints (latitude, longitude);

            CREATE TABLE complaint_status_history (
                id INTEGER NOT NULL,
                complaint_id INTEGER NOT NULL,
                from_status VARCHAR(24),
                to_status VARCHAR(24) NOT NULL,
                assigned_to VARCHAR(120),
                note TEXT,
                changed_at DATETIME NOT NULL,
                PRIMARY KEY (id),
                FOREIGN KEY(complaint_id) REFERENCES complaints (id) ON DELETE CASCADE
            );
            CREATE INDEX ix_complaint_status_history_complaint_id
                ON complaint_status_history (complaint_id);
            """
        )
        conn.execute(
            """
            INSERT INTO complaints (
                id, reference_code, category, description, severity, status,
                latitude, longitude, jurisdiction, ward_name, assigned_to,
                attachment_ref, attachment_mime, submitted_at, updated_at
            ) VALUES (
                7, 'UE-PMC-2026-0007', 'pothole_road_damage',
                'Synthetic pre-Alembic complaint record for stamp verification.',
                'MEDIUM', 'UNDER_REVIEW', 18.5308, 73.8475, 'PMC',
                'Shivajinagar', 'Ward Crew A', NULL, NULL,
                '2026-12-01T10:00:00+00:00', '2026-12-01T11:00:00+00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO complaint_status_history (
                id, complaint_id, from_status, to_status, assigned_to, note, changed_at
            ) VALUES
                (11, 7, NULL, 'SUBMITTED', NULL, 'Citizen report submitted.', '2026-12-01T10:00:00+00:00'),
                (12, 7, 'SUBMITTED', 'UNDER_REVIEW', 'Ward Crew A', 'Triaged.', '2026-12-01T11:00:00+00:00')
            """
        )
        tables_before = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert tables_before == {"complaints", "complaint_status_history"}
        assert "alembic_version" not in tables_before

    cfg = _make_alembic_config(db_file)
    command.stamp(cfg, "0001")

    with sqlite3.connect(db_file) as conn:
        rev = conn.execute("SELECT version_num FROM alembic_version").fetchone()
        assert rev == ("0001",)

    # Upgrading stamped legacy DB to head (0002) adds Monsoon tables cleanly with zero drift
    command.upgrade(cfg, "head")
    command.check(cfg)

    with sqlite3.connect(db_file) as conn:
        rev = conn.execute("SELECT version_num FROM alembic_version").fetchone()
        assert rev == ("0002",)
        complaints = conn.execute(
            "SELECT id, reference_code, status, ward_name FROM complaints"
        ).fetchall()
        assert complaints == [(7, "UE-PMC-2026-0007", "UNDER_REVIEW", "Shivajinagar")]
        history = conn.execute(
            "SELECT id, complaint_id, from_status, to_status, note FROM complaint_status_history ORDER BY id"
        ).fetchall()
        assert history == [
            (11, 7, None, "SUBMITTED", "Citizen report submitted."),
            (12, 7, "SUBMITTED", "UNDER_REVIEW", "Triaged."),
        ]


def test_model_and_migration_parity_no_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from app.base import Base
    import app.models  # noqa: F401

    db_file = tmp_path / "parity.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = _make_alembic_config(db_file)
    command.upgrade(cfg, "head")
    command.check(cfg)

    engine = create_engine(db_url, future=True)
    try:
        with engine.connect() as conn:
            mc = MigrationContext.configure(
                conn,
                opts={
                    "compare_type": True,
                    "compare_server_default": False,
                    "render_as_batch": True,
                },
            )
            diffs = compare_metadata(mc, Base.metadata)
            assert diffs == []
    finally:
        engine.dispose()


def test_sqlite_batch_migration_preserves_parent_and_child_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "batch_rebuild.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    # Copy alembic scripts into tmp_path and add a simulated 0003 batch migration on complaints
    alembic_copy = tmp_path / "alembic_sim"
    shutil.copytree(BACKEND_DIR / "alembic", alembic_copy)
    (alembic_copy / "versions" / "0003_add_source_channel.py").write_text(
        '''"""Add nullable source_channel to complaints.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("complaints") as batch_op:
        batch_op.add_column(sa.Column("source_channel", sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("complaints") as batch_op:
        batch_op.drop_column("source_channel")
''',
        encoding="utf-8",
    )

    cfg = _make_alembic_config(db_file, script_location=alembic_copy)
    command.upgrade(cfg, "0002")

    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute(
            """
            INSERT INTO complaints (
                id, reference_code, category, description, severity, status,
                latitude, longitude, jurisdiction, submitted_at, updated_at
            ) VALUES (
                1, 'UE-PMC-2026-0001', 'waterlogging', 'Drain blocked near FC Road.',
                'HIGH', 'SUBMITTED', 18.52, 73.84, 'PMC',
                '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO complaint_status_history (
                id, complaint_id, from_status, to_status, note, changed_at
            ) VALUES (
                10, 1, NULL, 'SUBMITTED', 'Initial report', '2026-12-01T00:00:00+00:00'
            )
            """
        )

    # Run batch rebuild of parent table `complaints` -> child rows must survive intact
    checkin_fk_states: list[int] = []

    def on_checkin(dbapi_conn, _conn_rec):
        cur = dbapi_conn.cursor()
        try:
            checkin_fk_states.append(cur.execute("PRAGMA foreign_keys").fetchone()[0])
        finally:
            cur.close()

    event.listen(Engine, "checkin", on_checkin)
    try:
        command.upgrade(cfg, "0003")
    finally:
        event.remove(Engine, "checkin", on_checkin)

    assert checkin_fk_states and all(v == 1 for v in checkin_fk_states)

    with closing(sqlite3.connect(db_file)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        assert fk_violations == []
        cols = [r[1] for r in conn.execute("PRAGMA table_info(complaints)").fetchall()]
        assert "source_channel" in cols
        assert conn.execute("SELECT id, reference_code FROM complaints").fetchall() == [
            (1, "UE-PMC-2026-0001")
        ]
        assert conn.execute(
            "SELECT id, complaint_id, to_status FROM complaint_status_history"
        ).fetchall() == [(10, 1, "SUBMITTED")]

        # Confirm ON DELETE CASCADE still works on the rebuilt parent table
        conn.execute(
            """
            INSERT INTO complaints (
                id, reference_code, category, description, severity, status,
                latitude, longitude, jurisdiction, submitted_at, updated_at
            ) VALUES (
                2, 'UE-PMC-2026-0002', 'waterlogging', 'Second complaint for cascade test.',
                'LOW', 'SUBMITTED', 18.53, 73.85, 'PMC',
                '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO complaint_status_history (
                id, complaint_id, from_status, to_status, note, changed_at
            ) VALUES (
                20, 2, NULL, 'SUBMITTED', 'Cascade test row', '2026-12-01T00:00:00+00:00'
            )
            """
        )
        conn.commit()
        conn.execute("DELETE FROM complaints WHERE id = 2")
        conn.commit()
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM complaint_status_history WHERE complaint_id = 2"
            ).fetchone()[0]
            == 0
        )
        assert conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM complaint_status_history").fetchone()[0] == 1

    # Downgrade back to 0002 -> rows still survive
    command.downgrade(cfg, "0002")
    with closing(sqlite3.connect(db_file)) as conn:
        cols_after = [r[1] for r in conn.execute("PRAGMA table_info(complaints)").fetchall()]
        assert "source_channel" not in cols_after
        assert conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM complaint_status_history").fetchone()[0] == 1


def test_environment_isolation_and_no_startup_create_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    real_db = BACKEND_DIR / "data" / "civiceye.db"
    real_db_stat_before = real_db.stat() if real_db.exists() else None

    isolated_db = tmp_path / "isolated_env.db"
    isolated_url = f"sqlite:///{isolated_db.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", isolated_url)
    monkeypatch.setenv("CIVICEYE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CIVICEYE_UPLOAD_DIR", str(tmp_path / "uploads"))

    # Importing app.base and app.models in a clean subprocess must not import app.db or create DBs
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; sys.path.insert(0, r'" + str(BACKEND_DIR) + "'); "
                "from app.base import Base; import app.models; "
                "assert 'app.db' not in sys.modules; "
                "assert set(Base.metadata.tables) == {"
                "'complaints', 'complaint_status_history', "
                "'flood_events', 'event_sources', 'event_source_links', "
                "'environmental_stations', 'environmental_observations', "
                "'flood_footprints', 'event_complaint_links', 'event_revision_history'}"
            ),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert probe.returncode == 0
    assert not isolated_db.exists()

    # FastAPI startup must NOT call Base.metadata.create_all() on an unmigrated database
    import importlib

    for mod_name in (
        "app.config",
        "app.db",
        "app.image_sanitiser",
        "app.routers.civiceye",
        "app.main",
    ):
        if mod_name in sys.modules:
            importlib.reload(sys.modules[mod_name])

    from app import db as app_db
    from app import main as app_main

    try:
        with TestClient(app_main.app) as client:
            health = client.get("/api/v1/health")
            assert health.status_code == 200
        assert set(inspect(app_db.engine).get_table_names()) == set()
    finally:
        app_db.engine.dispose()

    if real_db_stat_before is not None:
        real_db_stat_after = real_db.stat()
        assert real_db_stat_after.st_size == real_db_stat_before.st_size
        assert real_db_stat_after.st_mtime_ns == real_db_stat_before.st_mtime_ns


def _insert_sample_complaint_and_history(db_file: Path) -> None:
    with closing(sqlite3.connect(db_file)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute(
            """
            INSERT INTO complaints (
                id, reference_code, category, description, severity, status,
                latitude, longitude, jurisdiction, submitted_at, updated_at
            ) VALUES (
                1, 'UE-PMC-2026-0001', 'waterlogging', 'Existing complaint record.',
                'HIGH', 'SUBMITTED', 18.52, 73.85, 'PMC',
                '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO complaint_status_history (
                id, complaint_id, from_status, to_status, note, changed_at
            ) VALUES (
                10, 1, NULL, 'SUBMITTED', 'Initial report', '2026-12-01T00:00:00+00:00'
            )
            """
        )
        conn.commit()


def test_failed_migration_rolls_back_atomically_and_restores_fk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "rollback.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    alembic_copy = tmp_path / "alembic_rollback"
    shutil.copytree(BACKEND_DIR / "alembic", alembic_copy)
    (alembic_copy / "versions" / "0003_failing_migration.py").write_text(
        '''"""Failing migration to verify SQLite DDL + DML rollback.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("complaints") as batch_op:
        batch_op.add_column(sa.Column("should_rollback_col", sa.String(length=32), nullable=True))
    op.create_table(
        "should_rollback_table",
        sa.Column("id", sa.Integer(), primary_key=True),
    )
    raise RuntimeError("Simulated mid-migration failure")


def downgrade() -> None:
    pass
''',
        encoding="utf-8",
    )

    cfg = _make_alembic_config(db_file, script_location=alembic_copy)
    command.upgrade(cfg, "0002")
    _insert_sample_complaint_and_history(db_file)

    executed_sql: list[str] = []
    checkin_fk_states: list[int] = []

    def on_execute(_conn, _cursor, statement, _params, _ctx, _executemany):
        executed_sql.append(statement)

    def on_checkin(dbapi_conn, _conn_rec):
        cur = dbapi_conn.cursor()
        try:
            checkin_fk_states.append(cur.execute("PRAGMA foreign_keys").fetchone()[0])
        finally:
            cur.close()

    event.listen(Engine, "before_cursor_execute", on_execute)
    event.listen(Engine, "checkin", on_checkin)
    try:
        with pytest.raises(RuntimeError, match="Simulated mid-migration failure"):
            command.upgrade(cfg, "0003")
    finally:
        event.remove(Engine, "before_cursor_execute", on_execute)
        event.remove(Engine, "checkin", on_checkin)

    # Explicit SQLite BEGIN must precede migration DDL/DML and FK must be restored to 1
    assert "BEGIN" in executed_sql
    begin_idx = executed_sql.index("BEGIN")
    ddl_indices = [i for i, s in enumerate(executed_sql) if "should_rollback_table" in s]
    assert ddl_indices and begin_idx < ddl_indices[0]
    assert checkin_fk_states and all(v == 1 for v in checkin_fk_states)

    with closing(sqlite3.connect(db_file)) as conn:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert "should_rollback_table" not in tables
        cols = [r[1] for r in conn.execute("PRAGMA table_info(complaints)").fetchall()]
        assert "should_rollback_col" not in cols
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == ("0002",)
        assert conn.execute("SELECT id, reference_code FROM complaints").fetchall() == [
            (1, "UE-PMC-2026-0001")
        ]
        assert conn.execute(
            "SELECT id, complaint_id, note FROM complaint_status_history"
        ).fetchall() == [(10, 1, "Initial report")]


def test_foreign_key_integrity_violation_aborts_and_rolls_back_before_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "fk_violation.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    alembic_copy = tmp_path / "alembic_fk_fail"
    shutil.copytree(BACKEND_DIR / "alembic", alembic_copy)
    (alembic_copy / "versions" / "0003_introduce_orphan_child.py").write_text(
        '''"""Introduce an orphaned child row while FK enforcement is off.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("complaints") as batch_op:
        batch_op.add_column(sa.Column("extra_col", sa.String(length=32), nullable=True))
    op.execute(
        """
        INSERT INTO complaint_status_history (
            id, complaint_id, from_status, to_status, note, changed_at
        ) VALUES (
            99, 9999, NULL, 'SUBMITTED', 'Orphaned child', '2026-12-01T00:00:00+00:00'
        )
        """
    )


def downgrade() -> None:
    pass
''',
        encoding="utf-8",
    )

    cfg = _make_alembic_config(db_file, script_location=alembic_copy)
    command.upgrade(cfg, "0002")
    _insert_sample_complaint_and_history(db_file)

    checkin_fk_states: list[int] = []

    def on_checkin(dbapi_conn, _conn_rec):
        cur = dbapi_conn.cursor()
        try:
            checkin_fk_states.append(cur.execute("PRAGMA foreign_keys").fetchone()[0])
        finally:
            cur.close()

    event.listen(Engine, "checkin", on_checkin)
    try:
        with pytest.raises(
            RuntimeError, match="SQLite foreign key integrity check failed before commit"
        ):
            command.upgrade(cfg, "0003")
    finally:
        event.remove(Engine, "checkin", on_checkin)

    assert checkin_fk_states and all(v == 1 for v in checkin_fk_states)

    with closing(sqlite3.connect(db_file)) as conn:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(complaints)").fetchall()]
        assert "extra_col" not in cols
        assert (
            conn.execute("SELECT COUNT(*) FROM complaint_status_history WHERE id = 99").fetchone()[0]
            == 0
        )
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == ("0002",)
        assert conn.execute("SELECT id, reference_code FROM complaints").fetchall() == [
            (1, "UE-PMC-2026-0001")
        ]
        assert conn.execute(
            "SELECT id, complaint_id FROM complaint_status_history"
        ).fetchall() == [(10, 1)]


def test_civiceye_data_dir_fallback_and_database_url_precedence(tmp_path: Path):
    custom_data_dir = tmp_path / "custom_data"
    expected_fallback_db = custom_data_dir / "civiceye.db"
    expected_fallback_url = f"sqlite:///{expected_fallback_db.as_posix()}"

    env_without_db_url = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    env_without_db_url["CIVICEYE_DATA_DIR"] = str(custom_data_dir)

    # Run actual Alembic CLI upgrade head with DATABASE_URL unset and CIVICEYE_DATA_DIR set
    real_db = BACKEND_DIR / "data" / "civiceye.db"
    real_stat_before = real_db.stat() if real_db.exists() else None

    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(BACKEND_DIR / "alembic.ini"),
            "upgrade",
            "head",
        ],
        env=env_without_db_url,
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Running upgrade  -> 0001" in (res.stdout + res.stderr)
    assert "Running upgrade 0001 -> 0002" in (res.stdout + res.stderr)
    assert expected_fallback_db.is_file()
    with closing(sqlite3.connect(expected_fallback_db)) as conn:
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == ("0002",)

    # Verify explicit DATABASE_URL takes precedence over CIVICEYE_DATA_DIR
    override_db = tmp_path / "override_dir" / "explicit.db"
    env_with_override = dict(env_without_db_url)
    env_with_override["DATABASE_URL"] = f"sqlite:///{override_db.as_posix()}"
    res2 = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(BACKEND_DIR / "alembic.ini"),
            "upgrade",
            "head",
        ],
        env=env_with_override,
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Running upgrade  -> 0001" in (res2.stdout + res2.stderr)
    assert "Running upgrade 0001 -> 0002" in (res2.stdout + res2.stderr)
    assert override_db.is_file()
    assert expected_fallback_url.endswith("/custom_data/civiceye.db")
    if real_stat_before is not None:
        real_stat_after = real_db.stat()
        assert real_stat_after.st_size == real_stat_before.st_size
        assert real_stat_after.st_mtime_ns == real_stat_before.st_mtime_ns


def test_postgresql_dialect_routing_and_offline_sql(tmp_path: Path):
    # Verify offline PostgreSQL SQL generation in a clean subprocess
    # (no live PostgreSQL server or psycopg driver required for --sql offline generation).
    script = (
        "import os; "
        "from sqlalchemy.engine import make_url; "
        "from alembic import command; from alembic.config import Config; "
        "pg_url = 'postgresql+psycopg://example/urban_eye'; "
        "assert make_url(pg_url).get_backend_name() != 'sqlite'; "
        "assert make_url('sqlite:///tmp/a.db').get_backend_name() == 'sqlite'; "
        "assert make_url('sqlite:///:memory:').get_backend_name() == 'sqlite'; "
        "os.environ['DATABASE_URL'] = pg_url; "
        "cfg = Config(r'" + str(BACKEND_DIR / "alembic.ini") + "'); "
        "command.upgrade(cfg, 'head', sql=True); "
    )
    res = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Context impl PostgresqlImpl." in res.stderr
    assert "CREATE TABLE complaints" in res.stdout
    assert "CREATE TABLE complaint_status_history" in res.stdout
    assert "TIMESTAMP WITH TIME ZONE" in res.stdout
    assert "PRAGMA" not in res.stdout
    assert "_alembic_tmp_" not in res.stdout

    # Also test _is_sqlite_url directly via env.py with mocked alembic.context
    probe_helpers = (
        "import contextlib, importlib.util, os, sys, types; "
        "sys.path.insert(0, r'" + str(BACKEND_DIR) + "'); "
        "from alembic.config import Config; "
        "cfg = Config(r'" + str(BACKEND_DIR / "alembic.ini") + "'); "
        "captured = {}; "
        "fake_ctx = types.SimpleNamespace("
        "config=cfg, "
        "is_offline_mode=lambda: True, "
        "configure=lambda **kw: captured.update(kw), "
        "begin_transaction=lambda: contextlib.nullcontext(), "
        "run_migrations=lambda: None"
        "); "
        "sys.modules['alembic'].context = fake_ctx; "
        "os.environ['DATABASE_URL'] = 'postgresql+psycopg://example'; "
        "spec = importlib.util.spec_from_file_location('alembic_env_probe', r'"
        + str(BACKEND_DIR / "alembic" / "env.py")
        + "'); "
        "mod = importlib.util.module_from_spec(spec); "
        "spec.loader.exec_module(mod); "
        "assert mod._is_sqlite_url('postgresql+psycopg://example') is False; "
        "assert mod._is_sqlite_url('sqlite:///tmp/test.db') is True; "
        "assert captured['render_as_batch'] is False; "
        "assert captured['url'] == 'postgresql+psycopg://example'; "
    )
    res2 = subprocess.run(
        [sys.executable, "-c", probe_helpers],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert res2.returncode == 0
