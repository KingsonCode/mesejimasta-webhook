# mesejimasta_site/webhook/app/db/base.py
from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Shared SQLAlchemy Declarative Base for all models.
    Every ORM model must inherit from this Base.
    """

    pass
