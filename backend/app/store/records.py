"""Plain records with the same field names the code used with SQLAlchemy, so callers barely change."""

from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from decimal import Decimal

from app.store.base import decode, encode
from app.timeutil import now_utc


@dataclass
class ShopeeCategory:
    """One of Shopee's categories, in the list shared by everyone (top-level shopee_categories)."""
    id: str  # Shopee's category id
    level: int  # 1 or 2
    parent: str | None = None  # an L2's L1
    name_en: str = ""
    name_pt: str = ""  # "" until a name is known: kept out of the pickers
    gone_since: datetime | None = None  # missing from Shopee for MISSES_TO_GONE refreshes in a row
    misses: int = 0
    updated_at: datetime = field(default_factory=now_utc)


@dataclass
class Category:
    """A Shopee category a person posts about (users/{uid}/categories/{id})."""
    id: str  # Shopee's L1 id
    enabled: bool = True
    subcategories: list[str] = field(default_factory=list)  # L2 ids; empty = the whole category
    keywords: list[str] = field(default_factory=list)  # extra searches, optional
    mood: str | None = None  # the music style of its videos (services/music.py); None: the default for its name


@dataclass
class Product:
    id: str  # "<program>_<external_id>"
    program: str  # shopee | fixture
    external_id: str
    title: str
    url: str
    image_url: str | None = None
    price: Decimal | None = None
    rating: float | None = None
    sales: int | None = None
    shop_name: str | None = None
    category_id: str | None = None  # Shopee's L1 id
    subcategory_id: str | None = None  # Shopee's L2 id
    pinned: bool = False
    excluded: bool = False
    score: float | None = None
    commission_rate: Decimal = Decimal(0)  # the latest offer's
    extra_commission_rate: Decimal = Decimal(0)  # the seller's part, already inside commission_rate
    discount_rate: int = 0
    shop_type: list[int] = field(default_factory=list)  # 1 = Loja Oficial, 2 / 4 = Indicado
    period_end: datetime | None = None  # the offer's commission ends then; None = no end
    category_ids: list[int] = field(default_factory=list)  # Shopee's [L1, L2, L3]
    shop_id: str | None = None
    shopee_commission_rate: Decimal = Decimal(0)
    price_max: Decimal | None = None
    seen_at: datetime = field(default_factory=now_utc)
    updated_at: datetime = field(default_factory=now_utc)


@dataclass
class Draft:
    id: str  # "" until saved
    product_id: str
    channel: str
    text: str
    image_url: str | None = None
    status: str = "pending"  # pending | approved | rejected | published | expired | failed
    headline: str | None = None
    content: dict | None = None
    price_override: Decimal | None = None
    price_set_at: datetime | None = None
    link_override: str | None = None
    scheduled_for: datetime | None = None
    approved_at: datetime | None = None
    created_at: datetime = field(default_factory=now_utc)
    # Uploaded photos and videos: {file, kind, content_type, size, original_name, position, created_at}
    media: list[dict] = field(default_factory=list)
    ai_cost: float = 0.0  # sum of this draft's AI call costs (kept here so lists don't look it up)
    last_published_at: datetime | None = None  # the latest automatic post
    shared: bool = False  # a post (a handed-out link) exists: the 90-day cleanup keeps the draft
    retries: int = 0  # automatic retries after passing failures since it was last approved
    media_removed_at: datetime | None = None  # its photos and videos went 90 days after its newest post


@dataclass
class Post:
    number: int  # per person; the doc ID is str(number)
    draft_id: str
    channel: str
    external_post_id: str | None = None
    sub_id: str | None = None
    link: str | None = None
    published_at: datetime = field(default_factory=now_utc)
    # Copied from the draft and product, so the link page and earnings never look them up.
    title: str = ""
    price: Decimal | None = None
    image_url: str | None = None
    category: str = ""  # its name at posting time
    headline: str | None = None
    program: str = "shopee"
    product_id: str = ""
    commission: Decimal = Decimal(0)  # its non-cancelled commissions, refreshed on each import


@dataclass
class Conversion:
    id: str  # "<order>_<sub_id or none>"
    program: str
    external_order_id: str
    sub_id: str | None
    order_value: Decimal
    commission: Decimal
    status: str
    ordered_at: datetime
    channel: str | None = None  # copied from the matching post
    category: str | None = None
    product_title: str | None = None
    product_id: str | None = None


@dataclass
class JobRun:
    id: str
    job_name: str
    started_at: datetime = field(default_factory=now_utc)
    finished_at: datetime | None = None
    status: str = "running"
    message: str | None = None
    log: list[dict] = field(default_factory=list)  # what the job said as it ran: {t: seconds in, level, msg}
    changes: int = 0  # products, drafts and posts it wrote or removed: pages refresh when this moves


@dataclass
class LlmCall:
    id: str
    draft_id: str | None
    model: str | None
    pool: str  # free | paid | template
    ok: bool = False
    error: str | None = None
    latency_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost: float | None = None
    created_at: datetime = field(default_factory=now_utc)
    billed: bool = False  # OpenRouter charged for it: a success, or an answer that failed validation


def _key(cls) -> str:
    return "number" if cls is Post else "id"


def dump(record) -> dict:
    """The document body: every field but the one the doc ID holds."""
    data = asdict(record)
    data.pop(_key(type(record)))
    return encode(data)


def load(cls, snapshot):
    """A record from a document snapshot; unknown stored fields are ignored, missing ones take defaults."""
    data = decode(snapshot.to_dict() or {})
    names = {f.name for f in fields(cls)}
    key = _key(cls)
    data = {k: v for k, v in data.items() if k in names and k != key}
    data[key] = int(snapshot.id) if key == "number" else snapshot.id
    return cls(**data)
