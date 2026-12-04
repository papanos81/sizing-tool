"""Tests for app.scoring against the agreed fit rules."""
from types import SimpleNamespace as NS

import pytest
from hypothesis import given, settings, strategies as st

from app.scoring import (
    TEMPLE_BEHIND_EAR_MM,
    TAG_RANK,
    rank_products,
    score_fit,
)

GREAT, NOTE, CAUTION = "Great fit", "Fits, with a note", "Wear with caution"

# Baseline: a perfect match on every dimension.
EAR_REACH = 105.0  # + TEMPLE_BEHIND_EAR_MM (35) = 140 mm required temple
BASE_USER = dict(face_width_mm=140.0, nose_width_mm=18.0, ear_reach_mm=EAR_REACH, ipd_mm=63.0)
BASE_PROD = dict(product_id="p", frame_width_mm=140.0, bridge_width_mm=18.0,
                 temple_length_mm=EAR_REACH + TEMPLE_BEHIND_EAR_MM, lens_width_mm=52.0)
TEMPLE = BASE_PROD["temple_length_mm"]


def user(**kw):
    return NS(**{**BASE_USER, **kw})


def prod(**kw):
    return NS(**{**BASE_PROD, **kw})


def spec_zone(dev, green, amber):
    return "green" if dev <= green + 1e-9 else "amber" if dev <= amber + 1e-9 else "red"


def spec_tag(zones):
    if "red" in zones or zones.count("amber") >= 2:
        return CAUTION
    return NOTE if "amber" in zones else GREAT


# ----------------------------------------------------------- zones per dimension
@pytest.mark.parametrize("frame,tag", [
    (140.0, GREAT), (141.4, GREAT), (145.6, NOTE), (148.0, CAUTION), (150.0, CAUTION),
])
def test_frame_width_zones(frame, tag):
    assert score_fit(user(), prod(frame_width_mm=frame))["tag"] == tag


@pytest.mark.parametrize("diff,tag", [(0, GREAT), (2, GREAT), (3, NOTE), (5, NOTE), (5.5, CAUTION)])
def test_bridge_zones(diff, tag):
    assert score_fit(user(), prod(bridge_width_mm=18.0 + diff))["tag"] == tag


@pytest.mark.parametrize("diff,tag", [(0, GREAT), (3, GREAT), (4, NOTE), (6, NOTE), (6.5, CAUTION)])
def test_temple_zones(diff, tag):
    assert score_fit(user(), prod(temple_length_mm=TEMPLE + diff))["tag"] == tag


# ------------------------------------------------------- exact band boundaries
@pytest.mark.parametrize("face,frame", [
    (100, 102), (100, 98), (150, 153), (140, 142.8), (140, 137.2), (145, 147.9),
])
def test_frame_width_exactly_2pct_is_green(face, frame):
    assert score_fit(user(face_width_mm=face), prod(frame_width_mm=frame))["tag"] == GREAT


@pytest.mark.parametrize("face,frame", [(100, 105), (100, 95), (130, 136.5), (145, 137.75)])
def test_frame_width_exactly_5pct_is_amber(face, frame):
    assert score_fit(user(face_width_mm=face), prod(frame_width_mm=frame))["tag"] == NOTE


@pytest.mark.parametrize("u,p,tag", [
    (18.0, 20.0, GREAT), (18.1, 20.1, GREAT), (18.0, 20.01, NOTE),
    (18.0, 23.0, NOTE), (18.1, 23.1, NOTE), (18.0, 23.01, CAUTION),
])
def test_bridge_boundaries(u, p, tag):
    assert score_fit(user(nose_width_mm=u), prod(bridge_width_mm=p))["tag"] == tag


@pytest.mark.parametrize("diff,tag", [(3.0, GREAT), (3.01, NOTE), (6.0, NOTE), (6.01, CAUTION)])
def test_temple_boundaries(diff, tag):
    assert score_fit(user(), prod(temple_length_mm=TEMPLE + diff))["tag"] == tag


# ------------------------------------------------------------- tag rules
@pytest.mark.parametrize("kw", [
    {"frame_width_mm": 145.6, "bridge_width_mm": 21.0},
    {"bridge_width_mm": 21.0, "temple_length_mm": TEMPLE + 5},
    {"frame_width_mm": 145.6, "temple_length_mm": TEMPLE + 5},
    {"frame_width_mm": 145.6, "bridge_width_mm": 21.0, "temple_length_mm": TEMPLE + 5},
])
def test_two_or_more_ambers_is_wear_with_caution(kw):
    r = score_fit(user(), prod(**kw))
    assert r["tag"] == CAUTION
    assert len(r["reasons"]) == len(kw)


def test_red_beats_amber_and_is_listed_first():
    r = score_fit(user(), prod(bridge_width_mm=21.0, temple_length_mm=TEMPLE + 10))
    assert r["tag"] == CAUTION
    assert [x["dimension"] for x in r["reasons"]] == ["temple_length", "bridge_width"]
    assert r["reason"] == "temple_length"


@pytest.mark.parametrize("kw,dim", [
    ({"frame_width_mm": 145.6}, "frame_width"),
    ({"bridge_width_mm": 21.0}, "bridge_width"),
    ({"temple_length_mm": TEMPLE + 5}, "temple_length"),
])
def test_single_amber_names_dimension(kw, dim):
    r = score_fit(user(), prod(**kw))
    assert r["tag"] == NOTE and r["reason"] == dim and len(r["reasons"]) == 1


def test_great_fit_has_no_reasons():
    r = score_fit(user(), prod())
    assert r["tag"] == GREAT and r["reason"] is None and r["reasons"] == []


# ------------------------------------------------------------- direction
@pytest.mark.parametrize("kw,direction,delta", [
    ({"bridge_width_mm": 22.0}, "wide", 4.0),
    ({"bridge_width_mm": 14.0}, "narrow", -4.0),
    ({"frame_width_mm": 146.0}, "wide", 6.0),
    ({"frame_width_mm": 134.0}, "narrow", -6.0),
    ({"temple_length_mm": TEMPLE + 5}, "long", 5.0),
    ({"temple_length_mm": TEMPLE - 5}, "short", -5.0),
])
def test_reason_reports_direction_and_size(kw, direction, delta):
    (reason,) = score_fit(user(), prod(**kw))["reasons"]
    assert reason["direction"] == direction
    assert reason["delta_mm"] == pytest.approx(delta)


def test_too_big_and_too_small_get_same_tag():
    assert score_fit(user(), prod(bridge_width_mm=22.0))["tag"] == score_fit(user(), prod(bridge_width_mm=14.0))["tag"]


# ------------------------------------------------- measurement definitions
def test_realistic_frame_on_realistic_face_is_not_red():
    """Regression: with inner-eye-corner distance (~32 mm) and ear-to-eye
    distance (~105 mm) compared directly, every real frame scored red."""
    face = user(face_width_mm=142.0, nose_width_mm=18.0, ear_reach_mm=108.0, ipd_mm=64.0)
    frame = prod(frame_width_mm=143.0, bridge_width_mm=19.0, temple_length_mm=145.0, lens_width_mm=55.0)
    assert score_fit(face, frame)["tag"] == GREAT


def test_temple_target_includes_behind_ear_allowance():
    r = score_fit(user(ear_reach_mm=100.0), prod(temple_length_mm=100.0 + TEMPLE_BEHIND_EAR_MM))
    assert r["deviations"]["temple_length_mm"] == pytest.approx(0.0)


def test_missing_side_capture_skips_temple():
    r = score_fit(user(ear_reach_mm=None), prod(temple_length_mm=170.0))
    assert r["tag"] == GREAT
    assert r["missing"] == ["temple_length"]
    assert "temple_length_mm" not in r["deviations"]


# ---------------------------------------------------------------- lens note
def test_lens_width_never_changes_tag():
    for lens in (40.0, 52.0, 70.0):
        assert score_fit(user(), prod(lens_width_mm=lens))["tag"] == GREAT


@pytest.mark.parametrize("lens,note", [(52.0, None), (62.0, "runs wide"), (40.0, "runs narrow")])
def test_lens_note(lens, note):
    assert score_fit(user(), prod(lens_width_mm=lens))["lens_note"] == note


def test_lens_note_needs_ipd():
    assert score_fit(user(ipd_mm=None), prod(lens_width_mm=70.0))["lens_note"] is None


# ------------------------------------------------------------- invalid input
@pytest.mark.parametrize("kw", [
    {"face_width_mm": 0}, {"face_width_mm": -140}, {"face_width_mm": 14.0},  # cm, not mm
    {"face_width_mm": float("nan")}, {"face_width_mm": float("inf")},
    {"face_width_mm": None}, {"nose_width_mm": None}, {"face_width_mm": "140"},
    {"nose_width_mm": 32.0 * 10}, {"face_width_mm": True},
])
def test_invalid_user_input_rejected(kw):
    with pytest.raises(ValueError):
        score_fit(user(**kw), prod())


@pytest.mark.parametrize("kw", [
    {"bridge_width_mm": -18.0}, {"frame_width_mm": None}, {"temple_length_mm": 0},
    {"lens_width_mm": float("nan")},
])
def test_invalid_product_input_rejected(kw):
    with pytest.raises(ValueError):
        score_fit(user(), prod(**kw))


# ----------------------------------------------------------------- soft-rank
def test_rank_products_orders_by_tag_and_hides_nothing():
    products = [prod(product_id="red", frame_width_mm=160.0), prod(product_id="great"),
                prod(product_id="note", bridge_width_mm=21.0)]
    ranked = rank_products(user(), products)
    assert [p.product_id for p, _ in ranked] == ["great", "note", "red"]
    assert [r["tag"] for _, r in ranked] == [GREAT, NOTE, CAUTION]


def test_rank_products_closest_first_within_a_tag_and_stable():
    products = [prod(product_id="b", bridge_width_mm=19.5), prod(product_id="a", bridge_width_mm=19.5),
                prod(product_id="c", bridge_width_mm=18.0)]
    assert [p.product_id for p, _ in rank_products(user(), products)] == ["c", "a", "b"]


# ------------------------------------------------------------ property tests
face = st.floats(110, 170)
nose = st.floats(14, 25)
reach = st.floats(90, 120)


@settings(max_examples=500)
@given(face, st.floats(-15, 15), nose, st.floats(-5, 8), reach, st.floats(-10, 10))
def test_property_tag_matches_rules(f, dfr, n, db, e, dt):
    r = score_fit(user(face_width_mm=f, nose_width_mm=n, ear_reach_mm=e),
                  prod(frame_width_mm=f + dfr, bridge_width_mm=n + db,
                       temple_length_mm=e + TEMPLE_BEHIND_EAR_MM + dt))
    d = r["deviations"]
    zones = [spec_zone(d["frame_width_pct"], 0.02, 0.05),
             spec_zone(d["bridge_width_mm"], 2, 5),
             spec_zone(d["temple_length_mm"], 3, 6)]
    assert r["tag"] == spec_tag(zones), (zones, r)


@settings(max_examples=500)
@given(face, st.floats(0, 15), nose, st.floats(0, 8), reach, st.floats(0, 10),
       st.sampled_from(["frame_width_mm", "bridge_width_mm", "temple_length_mm"]), st.floats(0, 10))
def test_property_bigger_deviation_never_improves_tag(f, dfr, n, db, e, dt, key, extra):
    u = user(face_width_mm=f, nose_width_mm=n, ear_reach_mm=e)
    base = dict(frame_width_mm=f + dfr, bridge_width_mm=n + db,
                temple_length_mm=e + TEMPLE_BEHIND_EAR_MM + dt)
    worse = {**base, key: base[key] + extra}
    assert TAG_RANK[score_fit(u, prod(**worse))["tag"]] >= TAG_RANK[score_fit(u, prod(**base))["tag"]]
