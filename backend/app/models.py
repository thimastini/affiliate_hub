from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, TypeDecorator, UniqueConstraint, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.timeutil import as_utc, now_utc

Money = Numeric(12, 2)
Rate = Numeric(6, 4)


class UTCDateTime(TypeDecorator):
    """SQLite has no timezone support: store naive UTC, always hand back aware UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return as_utc(value).replace(tzinfo=None) if value is not None else None

    def process_result_value(self, value, dialect):
        return as_utc(value) if value is not None else None


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime}


class Program(Base):
    __tablename__ = "programs"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    enabled: Mapped[bool] = mapped_column(default=True)
    connector: Mapped[str] = mapped_column(String(50))


class Niche(Base):
    __tablename__ = "niches"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(default=True)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("program_id", "external_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    external_id: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000))
    image_url: Mapped[str | None] = mapped_column(String(1000))
    price: Mapped[Decimal | None] = mapped_column(Money)
    rating: Mapped[float | None]
    sales: Mapped[int | None]
    shop_name: Mapped[str | None] = mapped_column(String(200))
    niche_id: Mapped[int | None] = mapped_column(ForeignKey("niches.id"))
    pinned: Mapped[bool] = mapped_column(default=False)
    excluded: Mapped[bool] = mapped_column(default=False)
    score: Mapped[float | None]
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)


class Offer(Base):
    __tablename__ = "offers"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    commission_rate: Mapped[Decimal] = mapped_column(Rate)
    extra_commission_rate: Mapped[Decimal] = mapped_column(Rate, default=Decimal(0))
    seen_at: Mapped[datetime] = mapped_column(default=now_utc)


class Draft(Base):
    __tablename__ = "drafts"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    channel: Mapped[str] = mapped_column(String(50))
    text: Mapped[str]
    image_url: Mapped[str | None] = mapped_column(String(1000))
    # pending | approved | rejected | published | expired | failed
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    # AI copy: headline + text (= hook) are the editable Telegram fields; content holds all styles + meta.
    headline: Mapped[str | None] = mapped_column(String(200))
    content: Mapped[dict | None] = mapped_column(JSON)
    # Owner overrides, independent of the copy.
    price_override: Mapped[Decimal | None] = mapped_column(Money)
    price_set_at: Mapped[datetime | None]
    link_override: Mapped[str | None] = mapped_column(String(1000))
    scheduled_for: Mapped[datetime | None]
    approved_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=now_utc)


class Post(Base):
    __tablename__ = "posts"
    id: Mapped[int] = mapped_column(primary_key=True)
    draft_id: Mapped[int] = mapped_column(ForeignKey("drafts.id"))
    channel: Mapped[str] = mapped_column(String(50))
    external_post_id: Mapped[str | None] = mapped_column(String(200))
    sub_id: Mapped[str | None] = mapped_column(String(100), index=True)
    link: Mapped[str | None] = mapped_column(String(1000))
    published_at: Mapped[datetime] = mapped_column(default=now_utc)


class Conversion(Base):
    __tablename__ = "conversions"
    __table_args__ = (UniqueConstraint("program_id", "external_order_id", "sub_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    external_order_id: Mapped[str] = mapped_column(String(100))
    sub_id: Mapped[str | None] = mapped_column(String(100), index=True)
    order_value: Mapped[Decimal] = mapped_column(Money)
    commission: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(50))
    ordered_at: Mapped[datetime]


class JobRun(Base):
    __tablename__ = "job_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    job_name: Mapped[str] = mapped_column(String(100), index=True)
    started_at: Mapped[datetime] = mapped_column(default=now_utc)
    finished_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(20), default="running")
    message: Mapped[str | None]


class LlmCall(Base):
    __tablename__ = "llm_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    draft_id: Mapped[int | None] = mapped_column(ForeignKey("drafts.id"), index=True)
    model: Mapped[str | None] = mapped_column(String(200))
    pool: Mapped[str] = mapped_column(String(20))  # free | paid | template
    ok: Mapped[bool] = mapped_column(default=False)
    error: Mapped[str | None]
    latency_ms: Mapped[int | None]
    prompt_tokens: Mapped[int | None]
    completion_tokens: Mapped[int | None]
    cost: Mapped[float | None]
    created_at: Mapped[datetime] = mapped_column(default=now_utc, index=True)


class DraftMedia(Base):
    """A photo or video the owner uploaded for a draft. Files live under MEDIA_DIR, never in the database."""

    __tablename__ = "draft_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    draft_id: Mapped[int] = mapped_column(ForeignKey("drafts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # image | video
    content_type: Mapped[str] = mapped_column(String(50))
    size: Mapped[int]
    stored_name: Mapped[str] = mapped_column(String(80))  # random, server-chosen: <draft_id>/<hex>.<ext>
    original_name: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(default=0)  # photo order; the first one is the cover
    created_at: Mapped[datetime] = mapped_column(default=now_utc)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)


DEFAULT_NICHE = (
    "Casa e cozinha",
    ["organizador cozinha", "organizador gaveta", "utensílios cozinha"],
)


def seed_defaults(session: Session) -> None:
    existing = set(session.scalars(select(Program.name)))
    for name in ("shopee", "fixture"):
        if name not in existing:
            session.add(Program(name=name, connector=name))
    if session.scalar(select(Niche.id).limit(1)) is None:
        session.add(Niche(name=DEFAULT_NICHE[0], keywords=DEFAULT_NICHE[1]))
    session.commit()
