"""Idempotent CLI importer for curated Pune Monsoon Memory historical events.

Default behaviour is dry-run (read-only). Writing requires both ``--apply`` and
``--confirm APPLY-PUNE-HISTORICAL-SEED``. Refuses to write unless the target
database has reached Alembic revision ``0002`` or later. Never imports ``app.db``
(avoiding import-time directory/engine creation) and never fetches remote URLs.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import sys
from typing import Any

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, selectinload, sessionmaker
from sqlalchemy.sql import select

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.monsoon_models import EventSource, EventSourceLink, FloodEvent  # noqa: E402
from app.monsoon_schemas import (  # noqa: E402
    EventSourceCreateIn,
    EventSourceLinkCreateIn,
    EventSourceLinkVerifyIn,
    FloodEventCreateIn,
    FloodEventVerificationIn,
)
from app.services.monsoon_service import (  # noqa: E402
    create_flood_event,
    link_source_to_event,
    register_event_source,
    transition_event_verification,
    verify_source_link,
)

DEFAULT_SEED_FILE = BACKEND_ROOT / "seed_data" / "pune_historical_events.json"
REQUIRED_ALEMBIC_REVISION = "0002"
CONFIRM_TOKEN = "APPLY-PUNE-HISTORICAL-SEED"


class SeedImportError(Exception):
    """Base exception for curated Monsoon Memory seed import errors."""


class SeedMigrationError(SeedImportError):
    """Raised when the target database has not reached required Alembic revision."""


class SeedConflictError(SeedImportError):
    """Raised when existing records differ from curated seed definitions."""


@dataclass
class SeedImportSummary:
    target_database_masked: str
    alembic_revision: str
    dry_run: bool
    events_created: list[str] = field(default_factory=list)
    events_unchanged: list[str] = field(default_factory=list)
    sources_created: list[str] = field(default_factory=list)
    sources_unchanged: list[str] = field(default_factory=list)
    links_created: int = 0
    links_verified: int = 0


def resolve_database_url(explicit_url: str | None = None) -> str:
    """Resolve target SQLAlchemy URL without triggering app.db side effects."""
    if explicit_url and explicit_url.strip():
        return explicit_url.strip()
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    data_dir = Path(os.environ.get("CIVICEYE_DATA_DIR", str(BACKEND_ROOT / "data")))
    return f"sqlite:///{(data_dir / 'civiceye.db').as_posix()}"


def mask_database_url(database_url: str) -> str:
    """Return database URL safe for logging with any password masked."""
    try:
        return make_url(database_url).render_as_string(hide_password=True)
    except Exception:
        return "<unparseable-database-url>"


def _create_isolated_engine(database_url: str):
    if database_url.startswith("sqlite"):
        url_obj = make_url(database_url)
        db_file = url_obj.database
        if db_file and db_file != ":memory:" and not Path(db_file).exists():
            raise SeedMigrationError(
                f"Target SQLite database does not exist: {mask_database_url(database_url)}. "
                "Run Alembic migrations before running the seed importer."
            )
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args, future=True)
    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


def verify_alembic_revision(engine, required_revision: str = REQUIRED_ALEMBIC_REVISION) -> str:
    """Confirm target database is at or downstream of ``required_revision`` without upgrading."""
    alembic_ini = BACKEND_ROOT / "alembic.ini"
    cfg = Config(str(alembic_ini))
    script_dir = ScriptDirectory.from_config(cfg)

    with engine.connect() as conn:
        current_rev = MigrationContext.configure(conn).get_current_revision()

    if not current_rev:
        raise SeedMigrationError(
            "Target database has no Alembic revision recorded. "
            f"Upgrade to revision {required_revision!r} or later before importing."
        )

    try:
        ancestors = {rev.revision for rev in script_dir.iterate_revisions(current_rev, "base")}
    except Exception as exc:
        raise SeedMigrationError(
            f"Unable to verify Alembic revision ancestry for {current_rev!r}: {exc}"
        ) from exc

    if required_revision not in ancestors:
        raise SeedMigrationError(
            f"Database is at Alembic revision {current_rev!r}; revision {required_revision!r} "
            "or later is required before seeding Monsoon Memory records."
        )
    return current_rev


def load_seed_payload(seed_file: Path) -> dict[str, Any]:
    """Load and validate raw JSON seed structure."""
    if not seed_file.exists():
        raise SeedImportError(f"Seed file not found: {seed_file}")
    try:
        payload = json.loads(seed_file.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SeedImportError(f"Unable to parse seed JSON {seed_file}: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
        raise SeedImportError("Seed JSON must be an object containing an 'events' list.")
    return payload


def _parse_event_entry(raw_event: dict[str, Any]) -> tuple[
    FloodEventCreateIn,
    str,
    str,
    list[tuple[EventSourceCreateIn, EventSourceLinkCreateIn | dict[str, Any], str, str | None]],
]:
    if not isinstance(raw_event, dict):
        raise SeedImportError("Each entry in 'events' must be an object.")

    raw_sources = raw_event.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise SeedImportError(
            f"Event {raw_event.get('reference_code')!r} must include at least one curated source."
        )

    target_status = raw_event.get("target_verification_status")
    verification_reason = raw_event.get("verification_reason")
    if not isinstance(target_status, str) or not target_status.strip():
        raise SeedImportError(
            f"Event {raw_event.get('reference_code')!r} missing target_verification_status."
        )
    if not isinstance(verification_reason, str) or not verification_reason.strip():
        raise SeedImportError(
            f"Event {raw_event.get('reference_code')!r} missing verification_reason."
        )

    event_fields = {
        k: v
        for k, v in raw_event.items()
        if k not in {"sources", "target_verification_status", "verification_reason"}
    }
    event_schema = FloodEventCreateIn.model_validate(event_fields)
    if not event_schema.reference_code:
        raise SeedImportError("Seed events must specify an explicit stable reference_code.")

    parsed_sources: list[
        tuple[EventSourceCreateIn, dict[str, Any], str, str | None]
    ] = []
    seen_codes: set[str] = set()
    for raw_src in raw_sources:
        if not isinstance(raw_src, dict):
            raise SeedImportError("Each event source entry must be an object.")
        src_schema = EventSourceCreateIn.model_validate(
            {
                "source_code": raw_src.get("source_code"),
                "title": raw_src.get("title"),
                "publisher": raw_src.get("publisher"),
                "source_type": raw_src.get("source_type"),
                "url": raw_src.get("url"),
                "document_ref": raw_src.get("document_ref"),
                "publication_date": raw_src.get("publication_date"),
                "publication_date_precision": raw_src.get(
                    "publication_date_precision", "EXACT_DATE"
                ),
                "reliability_tier": raw_src.get("reliability_tier"),
                "access_restriction": raw_src.get("access_restriction", "PUBLIC"),
                "copyright_note": raw_src.get("copyright_note"),
            }
        )
        if not src_schema.source_code:
            raise SeedImportError("Seed sources must specify an explicit stable source_code.")
        if src_schema.source_code in seen_codes:
            raise SeedImportError(
                f"Duplicate source_code {src_schema.source_code!r} under event {event_schema.reference_code!r}."
            )
        seen_codes.add(src_schema.source_code)

        link_meta = {
            "citation_role": raw_src.get("citation_role", "SUPPORTING"),
            "page_or_section": raw_src.get("page_or_section"),
            "evidence_description": raw_src.get("evidence_description"),
            "created_by": event_schema.created_by,
        }
        # Validate link metadata via schema using placeholder source_id=1
        EventSourceLinkCreateIn.model_validate({"source_id": 1, **link_meta})

        link_ver_status = raw_src.get("link_verification_status", "PROPOSED")
        link_ver_reason = raw_src.get("link_verification_reason")
        EventSourceLinkVerifyIn.model_validate(
            {"target_status": link_ver_status, "reason": link_ver_reason}
        )
        parsed_sources.append((src_schema, link_meta, link_ver_status, link_ver_reason))

    # Validate event verification schema shape as well
    FloodEventVerificationIn.model_validate(
        {
            "target_status": target_status,
            "reason": verification_reason,
            "changed_by": event_schema.created_by,
        }
    )

    return event_schema, target_status, verification_reason, parsed_sources


def _diff_source(existing: EventSource, schema: EventSourceCreateIn) -> list[str]:
    comparisons = [
        ("title", existing.title, schema.title),
        ("publisher", existing.publisher, schema.publisher),
        ("source_type", existing.source_type, schema.source_type),
        ("url", existing.url, schema.url),
        ("document_ref", existing.document_ref, schema.document_ref),
        ("publication_date", existing.publication_date, schema.publication_date),
        (
            "publication_date_precision",
            existing.publication_date_precision,
            schema.publication_date_precision,
        ),
        ("reliability_tier", existing.reliability_tier, schema.reliability_tier),
        ("access_restriction", existing.access_restriction, schema.access_restriction),
        ("copyright_note", existing.copyright_note, schema.copyright_note),
    ]
    return [name for name, cur, want in comparisons if cur != want]


def _diff_event(
    existing: FloodEvent,
    schema: FloodEventCreateIn,
    target_status: str,
) -> list[str]:
    comparisons = [
        ("title", existing.title, schema.title),
        ("summary", existing.summary, schema.summary),
        ("description", existing.description, schema.description),
        ("hazard_type", existing.hazard_type, schema.hazard_type),
        ("severity", existing.severity, schema.severity),
        ("country_code", existing.country_code, schema.country_code),
        ("state_name", existing.state_name, schema.state_name),
        ("city_name", existing.city_name, schema.city_name),
        ("authority_code", existing.authority_code, schema.authority_code),
        ("primary_ward_name", existing.primary_ward_name, schema.primary_ward_name),
        ("affected_wards_json", existing.affected_wards_json, schema.affected_wards),
        ("locality_text", existing.locality_text, schema.locality_text),
        ("centroid_lat", existing.centroid_lat, schema.centroid_lat),
        ("centroid_lon", existing.centroid_lon, schema.centroid_lon),
        ("date_precision", existing.date_precision, schema.date_precision),
        ("start_date", existing.start_date, schema.start_date),
        ("end_date", existing.end_date, schema.end_date),
        ("event_year", existing.event_year, schema.event_year),
        ("monsoon_year", existing.monsoon_year, schema.monsoon_year),
        ("date_label", existing.date_label, schema.date_label),
        ("evidence_class", existing.evidence_class, schema.evidence_class),
        ("is_simulated", existing.is_simulated, schema.is_simulated),
        ("verification_status", existing.verification_status, target_status),
    ]
    return [name for name, cur, want in comparisons if cur != want]


def _verify_existing_links_match(
    existing_event: FloodEvent,
    expected_sources: list[tuple[EventSourceCreateIn, dict[str, Any], str, str | None]],
) -> None:
    existing_by_code = {
        link.source.source_code: link
        for link in existing_event.source_links
        if link.source is not None
    }
    expected_codes = {src.source_code for src, *_ in expected_sources}
    if set(existing_by_code.keys()) != expected_codes:
        raise SeedConflictError(
            f"Event {existing_event.reference_code!r} existing source links "
            f"{sorted(existing_by_code.keys())} conflict with seed links {sorted(expected_codes)}."
        )

    for src_schema, link_meta, expected_link_status, _ in expected_sources:
        link = existing_by_code[src_schema.source_code]
        validated_link = EventSourceLinkCreateIn.model_validate(
            {"source_id": link.source_id, **link_meta}
        )
        diffs: list[str] = []
        if link.citation_role != validated_link.citation_role:
            diffs.append("citation_role")
        if link.page_or_section != validated_link.page_or_section:
            diffs.append("page_or_section")
        if link.evidence_description != validated_link.evidence_description:
            diffs.append("evidence_description")
        if link.link_verification_status != expected_link_status:
            diffs.append("link_verification_status")
        if diffs:
            raise SeedConflictError(
                f"Event {existing_event.reference_code!r} source link {src_schema.source_code!r} "
                f"conflicts with existing record on fields: {', '.join(diffs)}."
            )


def run_seed_import(
    *,
    seed_file: Path = DEFAULT_SEED_FILE,
    database_url: str | None = None,
    apply: bool = False,
    confirm_token: str | None = None,
    _after_event_hook: Callable[[Session, str], None] | None = None,
) -> SeedImportSummary:
    """Validate and optionally apply curated Pune historical flood seed data.

    Runs in dry-run mode unless ``apply=True`` AND ``confirm_token==CONFIRM_TOKEN``.
    All writes happen inside one atomic database transaction and roll back on any failure.
    """
    if apply and confirm_token != CONFIRM_TOKEN:
        raise SeedImportError(
            f"Refusing to apply changes without exact confirmation token: --confirm {CONFIRM_TOKEN}"
        )

    resolved_url = resolve_database_url(database_url)
    masked_url = mask_database_url(resolved_url)
    payload = load_seed_payload(seed_file)
    parsed_events = [_parse_event_entry(raw) for raw in payload["events"]]

    engine = _create_isolated_engine(resolved_url)
    try:
        current_rev = verify_alembic_revision(engine)
        SessionFactory = sessionmaker(
            bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
        )
        summary = SeedImportSummary(
            target_database_masked=masked_url,
            alembic_revision=current_rev,
            dry_run=not apply,
        )

        with SessionFactory() as session:
            try:
                source_cache: dict[str, EventSource] = {}

                for event_schema, target_status, ver_reason, src_entries in parsed_events:
                    # 1. Inspect / register curated sources
                    resolved_sources: list[
                        tuple[EventSource | None, EventSourceCreateIn, dict[str, Any], str, str | None]
                    ] = []
                    for src_schema, link_meta, link_ver_status, link_ver_reason in src_entries:
                        code = src_schema.source_code
                        assert code is not None
                        existing_src = source_cache.get(code)
                        if existing_src is None:
                            existing_src = session.scalars(
                                select(EventSource).where(EventSource.source_code == code)
                            ).first()
                        if existing_src is not None:
                            diffs = _diff_source(existing_src, src_schema)
                            if diffs:
                                raise SeedConflictError(
                                    f"Source {code!r} already exists with conflicting fields: "
                                    f"{', '.join(diffs)}."
                                )
                            source_cache[code] = existing_src
                            if code not in summary.sources_unchanged and code not in summary.sources_created:
                                summary.sources_unchanged.append(code)
                            resolved_sources.append(
                                (existing_src, src_schema, link_meta, link_ver_status, link_ver_reason)
                            )
                        else:
                            if apply:
                                created_src = register_event_source(
                                    session, src_schema, commit=False
                                )
                                source_cache[code] = created_src
                                summary.sources_created.append(code)
                                resolved_sources.append(
                                    (created_src, src_schema, link_meta, link_ver_status, link_ver_reason)
                                )
                            else:
                                if code not in summary.sources_created:
                                    summary.sources_created.append(code)
                                resolved_sources.append(
                                    (None, src_schema, link_meta, link_ver_status, link_ver_reason)
                                )

                    # 2. Inspect / create curated event + links + verification transition
                    existing_event = session.scalars(
                        select(FloodEvent)
                        .options(
                            selectinload(FloodEvent.source_links).selectinload(
                                EventSourceLink.source
                            )
                        )
                        .where(FloodEvent.reference_code == event_schema.reference_code)
                    ).first()

                    if existing_event is not None:
                        diffs = _diff_event(existing_event, event_schema, target_status)
                        if diffs:
                            raise SeedConflictError(
                                f"Event {event_schema.reference_code!r} already exists with "
                                f"conflicting fields: {', '.join(diffs)}."
                            )
                        _verify_existing_links_match(existing_event, src_entries)
                        summary.events_unchanged.append(event_schema.reference_code)
                        continue

                    if not apply:
                        summary.events_created.append(event_schema.reference_code)
                        summary.links_created += len(resolved_sources)
                        summary.links_verified += sum(
                            1 for _, _, _, status, _ in resolved_sources if status == "VERIFIED"
                        )
                        continue

                    created_event = create_flood_event(session, event_schema, commit=False)
                    for src_obj, _src_schema, link_meta, link_ver_status, link_ver_reason in resolved_sources:
                        assert src_obj is not None
                        link_payload = EventSourceLinkCreateIn.model_validate(
                            {"source_id": src_obj.id, **link_meta}
                        )
                        created_link = link_source_to_event(
                            session, created_event.id, link_payload, commit=False
                        )
                        summary.links_created += 1
                        if link_ver_status != "PROPOSED":
                            verify_source_link(
                                session,
                                created_link.id,
                                EventSourceLinkVerifyIn(
                                    target_status=link_ver_status,
                                    reason=link_ver_reason,
                                ),
                                commit=False,
                            )
                            if link_ver_status == "VERIFIED":
                                summary.links_verified += 1

                    if target_status != "PENDING_VERIFICATION":
                        transition_event_verification(
                            session,
                            created_event.id,
                            FloodEventVerificationIn(
                                target_status=target_status,
                                reason=ver_reason,
                                changed_by=event_schema.created_by,
                            ),
                            commit=False,
                        )

                    summary.events_created.append(created_event.reference_code)

                    if _after_event_hook is not None:
                        _after_event_hook(session, created_event.reference_code)

                if apply:
                    session.commit()
                else:
                    session.rollback()
            except Exception:
                session.rollback()
                raise

        return summary
    finally:
        engine.dispose()


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Idempotent importer for curated Pune historical Monsoon Memory flood records. "
            "Runs in dry-run mode by default."
        )
    )
    parser.add_argument(
        "--seed-file",
        type=Path,
        default=DEFAULT_SEED_FILE,
        help="Path to curated historical events JSON file.",
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help="Optional SQLAlchemy database URL (overrides DATABASE_URL / CIVICEYE_DATA_DIR).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write changes to the database (requires --confirm).",
    )
    parser.add_argument(
        "--confirm",
        type=str,
        default=None,
        help=f"Safety confirmation token required with --apply: {CONFIRM_TOKEN}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        summary = run_seed_import(
            seed_file=args.seed_file,
            database_url=args.database_url,
            apply=args.apply,
            confirm_token=args.confirm,
        )
    except SeedImportError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    mode_label = "DRY-RUN (no writes committed)" if summary.dry_run else "APPLIED"
    print(f"Mode: {mode_label}")
    print(f"Target database: {summary.target_database_masked}")
    print(f"Alembic revision: {summary.alembic_revision}")
    print(
        "Events created: "
        + (", ".join(summary.events_created) if summary.events_created else "none")
    )
    print(
        "Events UNCHANGED: "
        + (", ".join(summary.events_unchanged) if summary.events_unchanged else "none")
    )
    print(
        "Sources created: "
        + (", ".join(summary.sources_created) if summary.sources_created else "none")
    )
    print(
        "Sources UNCHANGED: "
        + (", ".join(summary.sources_unchanged) if summary.sources_unchanged else "none")
    )
    print(
        f"Source links created: {summary.links_created} (verified: {summary.links_verified})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
