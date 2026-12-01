from datetime import datetime, timedelta
from decimal import Decimal
from html import escape

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Draft
from app.timeutil import to_sp

DISCLOSURE = (
    "📢 Publi · link de afiliado: posso ganhar comissão se você comprar. "
    "O preço é o mesmo pra você."
)
DRAFT_MAX_AGE = timedelta(hours=48)


def format_brl(value: Decimal) -> str:
    whole, cents = f"{value:,.2f}".split(".")
    return f"R$ {whole.replace(',', '.')},{cents}"


def render_message(title: str, price: Decimal, seen_at: datetime, link: str) -> str:
    stamp = f"{format_brl(price)} (preço visto em {to_sp(seen_at):%d/%m})"
    return "\n".join(
        [DISCLOSURE, "", f"<b>{escape(title, quote=True)}</b>", stamp, escape(link, quote=True)]
    )


def expire_stale_drafts(session: Session, now: datetime) -> int:
    result = session.execute(
        update(Draft)
        .where(Draft.status == "approved", Draft.created_at < now - DRAFT_MAX_AGE)
        .values(status="expired")
    )
    session.commit()
    return result.rowcount
