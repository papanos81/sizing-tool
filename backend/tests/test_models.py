from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Base, Product, UserProfile
from app.scoring import score_fit


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s
    engine.dispose()


def make_user(**kw):
    d = dict(user_id="u1", ipd_mm=63.0, face_width_mm=140.0, nose_width_mm=18.0,
             ear_reach_mm=105.0, reference_object="card", confidence="high",
             captured_at=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc))
    d.update(kw)
    return UserProfile(**d)


def make_product(**kw):
    d = dict(product_id="p1", name="Wide Aviator", category="aviator", lens_width_mm=55.0,
             bridge_width_mm=18.0, temple_length_mm=140.0, frame_width_mm=141.0,
             spec_source="manufacturer", spec_confidence="verified")
    d.update(kw)
    return Product(**d)


def test_tables_created(session):
    assert {"user_profiles", "products"} <= set(inspect(session.get_bind()).get_table_names())


def test_user_profile_round_trip_and_defaults(session):
    session.add(make_user())
    session.commit()
    session.expunge_all()
    u = session.get(UserProfile, "u1")
    assert u.nose_width_mm == 18.0
    assert u.profile_version == 1
    assert u.created_at is not None


def test_profile_version_has_server_default():
    col = UserProfile.__table__.c.profile_version
    assert col.server_default is not None


def test_front_only_profile_can_be_saved(session):
    session.add(make_user(ear_reach_mm=None))
    session.commit()
    assert session.get(UserProfile, "u1").ear_reach_mm is None


def test_product_round_trip(session):
    session.add_all([make_product(), make_product(product_id="p2", category="round")])
    session.commit()
    rows = session.scalars(select(Product).where(Product.category == "aviator")).all()
    assert [p.product_id for p in rows] == ["p1"]


@pytest.mark.parametrize("factory,kw", [
    (make_user, {"face_width_mm": -140.0}),
    (make_user, {"ear_reach_mm": 0.0}),
    (make_product, {"bridge_width_mm": -1.0}),
    (make_product, {"frame_width_mm": None}),
])
def test_constraints_reject_bad_values(session, factory, kw):
    session.add(factory(**kw))
    with pytest.raises(IntegrityError):
        session.commit()


def test_duplicate_primary_key_rejected(session):
    session.add(make_user())
    session.commit()
    session.add(make_user())
    with pytest.raises(IntegrityError):
        session.commit()


def test_orm_rows_work_with_score_fit(session):
    session.add_all([make_user(), make_product()])
    session.commit()
    r = score_fit(session.get(UserProfile, "u1"), session.get(Product, "p1"))
    assert r["tag"] == "Great fit"
