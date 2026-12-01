import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Niche, Product, Program


def test_product_unique_per_program(session):
    shopee = session.scalar(select(Program).where(Program.name == "shopee"))
    for _ in range(2):
        session.add(Product(program_id=shopee.id, external_id="123", title="x", url="u"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_seed_defaults_idempotent(session):
    from app.models import seed_defaults

    seed_defaults(session)
    names = sorted(p.name for p in session.scalars(select(Program)))
    assert names == ["fixture", "shopee"]
    assert session.scalar(select(Niche)).name == "Casa e cozinha"
