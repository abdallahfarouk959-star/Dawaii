"""SQLAlchemy ORM models for the normalized Dawai catalog (Layer 4)."""

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    TypeDecorator,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

SCHEMA_VERSION = 1


class UTCDateTime(TypeDecorator):
    """Portable timezone-aware UTC DateTime that works identically on SQLite and PostgreSQL."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("UTCDateTime requires a timezone-aware datetime.")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class Drug(Base):
    """One commercial product row (brand, strength, form, pack)."""

    __tablename__ = "drugs_normalized"
    __table_args__ = (
        CheckConstraint("price_egp IS NULL OR price_egp > 0", name="ck_drugs_price_positive"),
        CheckConstraint(
            "(price_missing AND price_egp IS NULL) OR (NOT price_missing AND price_egp IS NOT NULL)",
            name="ck_drugs_price_missing_consistent",
        ),
        CheckConstraint(
            "release_type IN ('IMMEDIATE','EXTENDED','UNSPECIFIED')",
            name="ck_drugs_release_type",
        ),
    )

    # Public integer id derived from the stable source hash (52-bit JS-safe int).
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    product_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name_en: Mapped[str] = mapped_column(String(300))
    name_ar: Mapped[str | None] = mapped_column(String(300), nullable=True)
    name_normalized: Mapped[str] = mapped_column(String(300), index=True)
    name_ar_normalized: Mapped[str | None] = mapped_column(String(300), nullable=True)

    product_type: Mapped[str] = mapped_column(String(20), index=True, default="UNKNOWN")
    active_ingredient_key: Mapped[str | None] = mapped_column(
        String(500), index=True, nullable=True
    )
    active_ingredients: Mapped[list] = mapped_column(JSON, default=list)

    strength_display: Mapped[str | None] = mapped_column(String(120), nullable=True)
    strength_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    dosage_form: Mapped[str | None] = mapped_column(String(40), nullable=True)
    release_type: Mapped[str] = mapped_column(String(20), default="UNSPECIFIED")
    release_assumed: Mapped[bool] = mapped_column(Boolean, default=False)
    route: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # NULL means unknown, never 0.
    price_egp: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_missing: Mapped[bool] = mapped_column(Boolean, default=False)
    price_updated_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    price_stale: Mapped[bool] = mapped_column(Boolean, default=True)
    savings_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    compare_basis: Mapped[str | None] = mapped_column(String(20), nullable=True)
    compare_price_egp: Mapped[float | None] = mapped_column(Float, nullable=True)

    manufacturer: Mapped[str | None] = mapped_column(String(300), nullable=True)
    category: Mapped[str | None] = mapped_column(String(300), index=True, nullable=True)
    usage_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    pharmacology_en: Mapped[str | None] = mapped_column(Text, nullable=True)

    equivalence_key: Mapped[str | None] = mapped_column(String(600), index=True, nullable=True)
    equivalence_status: Mapped[str | None] = mapped_column(String(40), nullable=True)

    in_core: Mapped[bool] = mapped_column(Boolean, default=True)
    unavailable: Mapped[bool] = mapped_column(Boolean, default=False)
    possible_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)

    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_sources: Mapped[str | None] = mapped_column(String(100), nullable=True)


class SafetyFlag(Base):
    """Fixed, team-written, pharmacist-reviewed safety texts. Never AI generated."""

    __tablename__ = "patient_safety_flags"
    __table_args__ = (
        CheckConstraint("flag_type IN ('NTI','DO_NOT_CRUSH')", name="ck_safety_flag_type"),
        CheckConstraint("severity IN ('INFO','CAUTION')", name="ck_safety_severity"),
        CheckConstraint(
            "verification_status IN ('PRELIMINARY','PHARMACIST_REVIEWED')",
            name="ck_safety_verification_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    flag_type: Mapped[str] = mapped_column(String(20), index=True)  # NTI | DO_NOT_CRUSH
    match_ingredient_key: Mapped[str] = mapped_column(String(300), index=True)
    match_release_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    match_dosage_form: Mapped[str | None] = mapped_column(String(40), nullable=True)
    severity: Mapped[str] = mapped_column(String(10), default="CAUTION")  # INFO | CAUTION
    message_ar: Mapped[str] = mapped_column(Text)
    message_en: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(String(30), default="PRELIMINARY")
    reviewed_at: Mapped[date | None] = mapped_column(Date, nullable=True)


class DatasetMeta(Base):
    """Single-row build metadata for /health, evidence cards, and startup schema verification."""

    __tablename__ = "dataset_meta"
    __table_args__ = (
        CheckConstraint("schema_version >= 1", name="ck_meta_schema_version_positive"),
        CheckConstraint("row_count >= 0", name="ck_meta_row_count_nonneg"),
        CheckConstraint("core_count >= 0", name="ck_meta_core_count_nonneg"),
        CheckConstraint("excluded_count >= 0", name="ck_meta_excluded_count_nonneg"),
        CheckConstraint("flags_count >= 0", name="ck_meta_flags_count_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    schema_version: Mapped[int] = mapped_column(Integer, default=SCHEMA_VERSION, nullable=False)
    data_source: Mapped[str] = mapped_column(String(200))
    license_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_updated_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    loaded_at: Mapped[datetime] = mapped_column(UTCDateTime())
    row_count: Mapped[int] = mapped_column(Integer)
    core_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    excluded_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flags_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    # Comma-separated file names only, never paths.
    source_files: Mapped[str] = mapped_column(Text, default="", nullable=False)
    version: Mapped[str] = mapped_column(String(40))
