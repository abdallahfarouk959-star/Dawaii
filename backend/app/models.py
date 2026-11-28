from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Drug(Base):
    """One commercial product row (brand, strength, form, pack)."""

    __tablename__ = "drugs_normalized"

    # Public integer id derived from the stable source hash (see scripts/load_data.stable_id).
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
    __tablename__ = "dataset_meta"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data_source: Mapped[str] = mapped_column(String(200))
    license_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_updated_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    loaded_at: Mapped[datetime] = mapped_column(DateTime)
    row_count: Mapped[int] = mapped_column(Integer)
    version: Mapped[str] = mapped_column(String(40))
