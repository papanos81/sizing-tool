from datetime import datetime

from sqlalchemy import Float, String, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column, DeclarativeBase


class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    ipd_mm: Mapped[float] = mapped_column(Float)
    face_width_mm: Mapped[float] = mapped_column(Float)
    bridge_width_mm: Mapped[float] = mapped_column(Float)
    temple_length_mm: Mapped[float] = mapped_column(Float)
    reference_object: Mapped[str] = mapped_column(String)
    confidence: Mapped[str] = mapped_column(String)
    captured_at: Mapped[datetime] = mapped_column(DateTime)
    profile_version: Mapped[int] = mapped_column(Integer, default=1)


class Product(Base):
    __tablename__ = "products"

    product_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(String, index=True)
    lens_width_mm: Mapped[float] = mapped_column(Float)
    bridge_width_mm: Mapped[float] = mapped_column(Float, index=True)
    temple_length_mm: Mapped[float] = mapped_column(Float)
    frame_width_mm: Mapped[float] = mapped_column(Float, index=True)
    spec_source: Mapped[str] = mapped_column(String)
    spec_confidence: Mapped[str] = mapped_column(String)
