"""SQLAlchemy ORM models for the normalized Dawai catalog (Layer 4)."""

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

SCHEMA_VERSION = 3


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


class DisplayFloat(TypeDecorator):
    """Float column that stores Arabic absence reasons in SQLite while returning float | None in Python."""

    impl = Float
    cache_ok = True

    def bind_processor(self, dialect):
        is_sqlite = dialect.name == "sqlite"

        def process(value):
            if value is None:
                return None
            if isinstance(value, str):
                s = value.strip()
                if not s:
                    return None
                try:
                    return float(s)
                except ValueError:
                    return s if is_sqlite else None
            return float(value)

        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return float(value)
            if isinstance(value, str):
                try:
                    return float(value.strip())
                except ValueError:
                    return None
            return None

        return process


class DisplayInt(TypeDecorator):
    """Integer column that stores Arabic absence reasons in SQLite while returning int | None in Python."""

    impl = Integer
    cache_ok = True

    def bind_processor(self, dialect):
        is_sqlite = dialect.name == "sqlite"

        def process(value):
            if value is None:
                return None
            if isinstance(value, str):
                s = value.strip()
                if not s:
                    return None
                try:
                    return int(round(float(s)))
                except ValueError:
                    return s if is_sqlite else None
            return int(value)

        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            if isinstance(value, float):
                return int(round(value))
            if isinstance(value, str):
                try:
                    return int(round(float(value.strip())))
                except ValueError:
                    return None
            return None

        return process


class DisplayDate(TypeDecorator):
    """Date column that stores Arabic absence reasons in SQLite while returning date | None in Python."""

    impl = Date
    cache_ok = True

    def bind_processor(self, dialect):
        is_sqlite = dialect.name == "sqlite"

        def process(value):
            if value is None:
                return None
            if isinstance(value, datetime):
                d = value.date()
                return d.isoformat() if is_sqlite else d
            if isinstance(value, date):
                return value.isoformat() if is_sqlite else value
            if isinstance(value, str):
                s = value.strip()
                if not s:
                    return None
                try:
                    d = date.fromisoformat(s[:10])
                    return d.isoformat() if is_sqlite else d
                except ValueError:
                    return s if is_sqlite else None
            return None

        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            if isinstance(value, datetime):
                return value.date()
            if isinstance(value, date):
                return value
            if isinstance(value, str):
                try:
                    return date.fromisoformat(value.strip()[:10])
                except ValueError:
                    return None
            return None

        return process


class Drug(Base):
    """One commercial product row (brand, strength, form, pack)."""

    __tablename__ = "drugs_normalized"
    __table_args__ = (
        CheckConstraint(
            "price_egp IS NULL OR typeof(price_egp) = 'text' OR price_egp > 0",
            name="ck_drugs_price_positive",
        ),
        CheckConstraint(
            "old_price_egp IS NULL OR typeof(old_price_egp) = 'text' OR old_price_egp > 0",
            name="ck_drugs_old_price_positive",
        ),
        CheckConstraint(
            "(price_missing AND (price_egp IS NULL OR typeof(price_egp) = 'text')) "
            "OR (NOT price_missing AND price_egp IS NOT NULL AND typeof(price_egp) != 'text')",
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

    # NULL or Arabic reason text in SQLite means unknown, never 0.
    price_egp: Mapped[float | None] = mapped_column(DisplayFloat(), nullable=True)
    price_missing: Mapped[bool] = mapped_column(Boolean, default=False)
    price_updated_at: Mapped[date | None] = mapped_column(DisplayDate(), nullable=True)
    price_stale: Mapped[bool] = mapped_column(Boolean, default=True)
    savings_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    compare_basis: Mapped[str | None] = mapped_column(String(80), nullable=True)
    compare_price_egp: Mapped[float | None] = mapped_column(DisplayFloat(), nullable=True)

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

    # Schema v2 additive fields (barcode, pack/unit economics, provenance, Arabic uses)
    barcode: Mapped[str | None] = mapped_column(String(60), index=True, nullable=True)
    old_price_egp: Mapped[float | None] = mapped_column(DisplayFloat(), nullable=True)
    pack_size: Mapped[int | None] = mapped_column(DisplayInt(), nullable=True)
    unit_price_egp: Mapped[float | None] = mapped_column(DisplayFloat(), nullable=True)
    units_major: Mapped[int | None] = mapped_column(DisplayInt(), nullable=True)
    units_minor: Mapped[int | None] = mapped_column(DisplayInt(), nullable=True)
    volume: Mapped[str | None] = mapped_column(String(80), nullable=True)
    form_variant: Mapped[str | None] = mapped_column(String(40), nullable=True)
    strength_denominator: Mapped[str | None] = mapped_column(String(40), nullable=True)
    release_risk: Mapped[bool] = mapped_column(Boolean, default=False)
    usage_source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    pharmacology_source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    price_verified_at: Mapped[date | None] = mapped_column(DisplayDate(), nullable=True)
    pack_size_display: Mapped[str | None] = mapped_column(String(60), nullable=True)
    price_status_ar: Mapped[str | None] = mapped_column(String(40), nullable=True)
    therapeutic_uses: Mapped[list] = mapped_column(JSON, default=list)
    dispensing_status: Mapped[str | None] = mapped_column(String(20), index=True, nullable=True)

    # Rich patient-friendly Arabic clinical leaflet sections (directly editable in drugs_normalized)
    overview_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    ingredients_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    dosage_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    side_effects_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    contraindications_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    warnings_ar: Mapped[str | None] = mapped_column(Text, nullable=True)


class DrugDuplicateAlias(Base):
    """Confirmed duplicate rows retained for legacy links, hidden from catalog lists."""

    __tablename__ = "drug_duplicate_aliases"
    __table_args__ = (
        CheckConstraint("duplicate_drug_id != canonical_drug_id", name="ck_duplicate_alias_not_self"),
    )

    duplicate_drug_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("drugs_normalized.id"), primary_key=True,
    )
    canonical_drug_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("drugs_normalized.id"), nullable=False, index=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)


class DrugIngredient(Base):
    """Normalized drug-to-ingredient index for fast contains/excludes queries."""

    __tablename__ = "drug_ingredients"

    drug_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    ingredient_key: Mapped[str] = mapped_column(String(200), primary_key=True, index=True)


class DrugTherapeuticUse(Base):
    """Normalized drug-to-Arabic-therapeutic-use index (72+ Arabic use categories)."""

    __tablename__ = "drug_therapeutic_uses"

    drug_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    use_name: Mapped[str] = mapped_column(String(120), primary_key=True, index=True)


class SafetyFlag(Base):
    """Fixed, team-written, pharmacist-reviewed safety texts. Never AI generated."""

    __tablename__ = "patient_safety_flags"
    __table_args__ = (
        CheckConstraint(
            "flag_type IN ('NTI','DO_NOT_CRUSH','CONTROLLED','PREGNANCY_RISK')",
            name="ck_safety_flag_type",
        ),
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


class DrugInteraction(Base):
    """Curated major/contraindicated ingredient-pair interactions (never AI generated)."""

    __tablename__ = "drug_interactions"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('CONTRAINDICATED','MAJOR')", name="ck_interaction_severity"
        ),
        CheckConstraint(
            "verification_status IN ('PRELIMINARY','PHARMACIST_REVIEWED')",
            name="ck_interaction_verification_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ingredient_a: Mapped[str] = mapped_column(String(200), index=True)
    ingredient_b: Mapped[str] = mapped_column(String(200), index=True)
    severity: Mapped[str] = mapped_column(String(20), default="MAJOR")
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


class OtcProduct(Base):
    """Reviewed source product; restrictions remain data, not recommendation approval."""

    __tablename__ = "otc_products"
    __table_args__ = (
        CheckConstraint("min_age_years IS NULL OR min_age_years >= 0", name="ck_otc_min_age"),
        CheckConstraint(
            "max_age_years IS NULL OR (max_age_years >= 0 AND "
            "(min_age_years IS NULL OR max_age_years >= min_age_years))", name="ck_otc_age_range",
        ),
        CheckConstraint("weight_min_kg IS NULL OR weight_min_kg > 0", name="ck_otc_min_weight"),
        CheckConstraint("max_duration_days IS NULL OR max_duration_days > 0", name="ck_otc_duration"),
        CheckConstraint(
            "verification_status IN ('PRELIMINARY','PHARMACIST_REVIEWED')", name="ck_otc_review_status",
        ),
        CheckConstraint(
            "verification_status != 'PHARMACIST_REVIEWED' OR "
            "(reviewed_by IS NOT NULL AND length(trim(reviewed_by)) > 0 AND reviewed_at IS NOT NULL)",
            name="ck_otc_review_metadata",
        ),
    )

    otc_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trade_name: Mapped[str] = mapped_column(String(300))
    ingredient_names: Mapped[str] = mapped_column(Text)
    form_group: Mapped[str] = mapped_column(String(40))
    release_hint: Mapped[str] = mapped_column(String(40))
    strength_raw: Mapped[str] = mapped_column(String(200))
    adult_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pediatric_only: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    min_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_min_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sex_restriction: Mapped[str | None] = mapped_column(String(40), nullable=True)
    as_in_leaflet: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=True)
    review_reasons: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_of: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(30), default="PRELIMINARY")
    reviewed_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reviewed_at: Mapped[date | None] = mapped_column(Date, nullable=True)


class OtcLink(Base):
    """Exact reviewed product link, invalidated when catalog clinical identity changes."""

    __tablename__ = "otc_links"
    __table_args__ = (
        CheckConstraint("match_class = 'STRONG'", name="ck_otc_link_strong"),
        CheckConstraint("verification_status = 'PHARMACIST_REVIEWED'", name="ck_otc_link_reviewed"),
        CheckConstraint("length(trim(reviewed_by)) > 0", name="ck_otc_link_reviewer"),
    )

    otc_id: Mapped[str] = mapped_column(ForeignKey("otc_products.otc_id"), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("drugs_normalized.id"), primary_key=True)
    match_class: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(30))
    needs_review: Mapped[bool] = mapped_column(Boolean, default=True)
    review_reasons: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(200))
    reviewed_at: Mapped[date] = mapped_column(Date)
    catalog_identity_sha256: Mapped[str] = mapped_column(String(64))
    validated_catalog_sha256: Mapped[str] = mapped_column(String(64))
