from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, Integer, String, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    """A user's face measurements in mm.

    nose_width_mm: nose width at nose-pad height (compared with a frame's bridge).
    ear_reach_mm: hinge point (outer eye socket edge) to top of ear, from the
    side-profile capture. Nullable until that capture is done.
    """

    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("ipd_mm > 0", name="ck_user_ipd_positive"),
        CheckConstraint("face_width_mm > 0", name="ck_user_face_width_positive"),
        CheckConstraint("nose_width_mm > 0", name="ck_user_nose_width_positive"),
        CheckConstraint("ear_reach_mm IS NULL OR ear_reach_mm > 0", name="ck_user_ear_reach_positive"),
    )

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ipd_mm: Mapped[float] = mapped_column(Float)
    face_width_mm: Mapped[float] = mapped_column(Float)
    nose_width_mm: Mapped[float] = mapped_column(Float)
    ear_reach_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_object: Mapped[str] = mapped_column(String(32))
    confidence: Mapped[str] = mapped_column(String(16))
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    profile_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("lens_width_mm > 0", name="ck_product_lens_width_positive"),
        CheckConstraint("bridge_width_mm > 0", name="ck_product_bridge_width_positive"),
        CheckConstraint("temple_length_mm > 0", name="ck_product_temple_length_positive"),
        CheckConstraint("frame_width_mm > 0", name="ck_product_frame_width_positive"),
    )

    product_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(32), index=True)
    lens_width_mm: Mapped[float] = mapped_column(Float)
    bridge_width_mm: Mapped[float] = mapped_column(Float)
    temple_length_mm: Mapped[float] = mapped_column(Float)
    frame_width_mm: Mapped[float] = mapped_column(Float)
    spec_source: Mapped[str] = mapped_column(String(32))
    spec_confidence: Mapped[str] = mapped_column(String(16))
