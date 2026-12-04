"""Fit scoring: compare a user's face measurements with a frame's specs.

Structural dimensions decide the tag:

* frame width   vs. face width        (tolerance relative to face width, %)
* bridge width  vs. nose width        (fixed mm bands)
* temple length vs. required temple   (fixed mm bands)

Tag rules (agreed):

* "Great fit"          all scored dimensions green
* "Fits, with a note"  exactly one amber, no red
* "Wear with caution"  any red, or two or more ambers

Lens width never affects the tag; it is reported as a separate cosmetic note.

Measurement definitions (see docs/data-model.md):

* ``nose_width_mm``  nose width at nose-pad height. A frame's bridge spec is the
  gap between the lenses, so this is what it must be compared with. (The old
  inner-eye-corner distance is ~28-35 mm and made every frame score red.)
* ``ear_reach_mm``   distance from the hinge point (outer eye socket edge) to the
  top of the ear. A frame's temple spec runs hinge-to-tip *including* the bend
  behind the ear, so the required temple length is
  ``ear_reach_mm + TEMPLE_BEHIND_EAR_MM``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Protocol, Sequence

# --- Tolerance bands (placeholders until tuned with real fit data) ----------
FRAME_WIDTH_GREEN_PCT = 0.02
FRAME_WIDTH_AMBER_PCT = 0.05

BRIDGE_GREEN_MM = 2.0
BRIDGE_AMBER_MM = 5.0

TEMPLE_GREEN_MM = 3.0
TEMPLE_AMBER_MM = 6.0

# Length of the temple from the top of the ear to its tip (the bend).
# Placeholder: typically ~25-40 mm depending on style. Tune during validation.
TEMPLE_BEHIND_EAR_MM = 35.0

# Lens note: compare the frame's optical centre distance (lens + bridge) with
# the user's IPD. Placeholders, purely cosmetic, tune during validation.
LENS_WIDE_OFFSET_MM = 15.0
LENS_NARROW_OFFSET_MM = 0.0

# Float tolerance so values that sit exactly on a band edge (e.g. 2.0 %) are
# not pushed into the next zone by rounding error.
_EPS = 1e-9

GREAT_FIT = "Great fit"
FITS_WITH_NOTE = "Fits, with a note"
WEAR_WITH_CAUTION = "Wear with caution"

TAG_RANK = {GREAT_FIT: 0, FITS_WITH_NOTE: 1, WEAR_WITH_CAUTION: 2}
ZONE_RANK = {"green": 0, "amber": 1, "red": 2}

# Plausible ranges in mm. Anything outside is treated as a measurement or
# unit error (e.g. cm instead of mm) rather than scored.
USER_RANGES = {
    "face_width_mm": (90.0, 220.0),
    "nose_width_mm": (8.0, 40.0),
    "ear_reach_mm": (60.0, 160.0),
    "ipd_mm": (40.0, 90.0),
}
PRODUCT_RANGES = {
    "frame_width_mm": (90.0, 220.0),
    "bridge_width_mm": (8.0, 40.0),
    "temple_length_mm": (100.0, 180.0),
    "lens_width_mm": (30.0, 90.0),
}
OPTIONAL_USER_FIELDS = {"ear_reach_mm", "ipd_mm"}


class UserMeasurements(Protocol):
    face_width_mm: float
    nose_width_mm: float
    ear_reach_mm: float | None
    ipd_mm: float | None


class ProductSpec(Protocol):
    frame_width_mm: float
    bridge_width_mm: float
    temple_length_mm: float
    lens_width_mm: float


@dataclass(frozen=True)
class DimensionResult:
    dimension: str      # "frame_width" | "bridge_width" | "temple_length"
    zone: str           # "green" | "amber" | "red"
    direction: str      # "wide"/"narrow" or "long"/"short"; "exact" when equal
    delta_mm: float     # product minus target, signed
    deviation: float    # what the band is applied to (fraction for frame, mm otherwise)


def _check(obj: object, ranges: dict[str, tuple[float, float]], optional: set[str], label: str) -> None:
    for field, (low, high) in ranges.items():
        value = getattr(obj, field, None)
        if value is None:
            if field in optional:
                continue
            raise ValueError(f"{label}.{field} is missing")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label}.{field} must be a number, got {value!r}")
        if not math.isfinite(value) or not (low <= value <= high):
            raise ValueError(f"{label}.{field}={value!r} is outside the plausible range {low}-{high} mm")


def _zone(deviation: float, green: float, amber: float) -> str:
    if deviation <= green + _EPS:
        return "green"
    if deviation <= amber + _EPS:
        return "amber"
    return "red"


def _direction(delta: float, bigger: str, smaller: str) -> str:
    if abs(delta) <= _EPS:
        return "exact"
    return bigger if delta > 0 else smaller


def _lens_note(user: UserMeasurements, product: ProductSpec) -> str | None:
    ipd = getattr(user, "ipd_mm", None)
    if ipd is None:
        return None
    offset = product.lens_width_mm + product.bridge_width_mm - ipd
    if offset > LENS_WIDE_OFFSET_MM + _EPS:
        return "runs wide"
    if offset < LENS_NARROW_OFFSET_MM - _EPS:
        return "runs narrow"
    return None


def score_fit(user: UserMeasurements, product: ProductSpec) -> dict:
    """Score one product for one user.

    Raises ValueError for missing, non-numeric or implausible measurements.
    """
    _check(user, USER_RANGES, OPTIONAL_USER_FIELDS, "user")
    _check(product, PRODUCT_RANGES, set(), "product")

    dims: list[DimensionResult] = []

    frame_delta = product.frame_width_mm - user.face_width_mm
    frame_dev = abs(frame_delta) / user.face_width_mm
    dims.append(DimensionResult(
        "frame_width",
        _zone(frame_dev, FRAME_WIDTH_GREEN_PCT, FRAME_WIDTH_AMBER_PCT),
        _direction(frame_delta, "wide", "narrow"),
        frame_delta,
        frame_dev,
    ))

    bridge_delta = product.bridge_width_mm - user.nose_width_mm
    dims.append(DimensionResult(
        "bridge_width",
        _zone(abs(bridge_delta), BRIDGE_GREEN_MM, BRIDGE_AMBER_MM),
        _direction(bridge_delta, "wide", "narrow"),
        bridge_delta,
        abs(bridge_delta),
    ))

    missing: list[str] = []
    ear_reach = getattr(user, "ear_reach_mm", None)
    if ear_reach is None:
        # Side-profile capture not done yet: temple is not scored, and the
        # result says so instead of guessing.
        missing.append("temple_length")
    else:
        temple_delta = product.temple_length_mm - (ear_reach + TEMPLE_BEHIND_EAR_MM)
        dims.append(DimensionResult(
            "temple_length",
            _zone(abs(temple_delta), TEMPLE_GREEN_MM, TEMPLE_AMBER_MM),
            _direction(temple_delta, "long", "short"),
            temple_delta,
            abs(temple_delta),
        ))

    reds = [d for d in dims if d.zone == "red"]
    ambers = [d for d in dims if d.zone == "amber"]
    if reds or len(ambers) >= 2:
        tag = WEAR_WITH_CAUTION
    elif ambers:
        tag = FITS_WITH_NOTE
    else:
        tag = GREAT_FIT

    # Every non-green dimension, worst first.
    reasons = [
        {
            "dimension": d.dimension,
            "zone": d.zone,
            "direction": d.direction,
            "delta_mm": round(d.delta_mm, 2),
        }
        for d in sorted(reds + ambers, key=lambda d: (-ZONE_RANK[d.zone], -_normalised(d)))
    ]

    return {
        "tag": tag,
        "reason": reasons[0]["dimension"] if reasons else None,
        "reasons": reasons,
        "lens_note": _lens_note(user, product),
        "missing": missing,
        "deviations": {
            "frame_width_pct": frame_dev,
            "bridge_width_mm": abs(bridge_delta),
            **({"temple_length_mm": dims[-1].deviation} if not missing else {}),
        },
        "score": sum(_normalised(d) for d in dims),
    }


def _normalised(d: DimensionResult) -> float:
    """Deviation divided by the dimension's amber bound, so dimensions compare."""
    bound = {
        "frame_width": FRAME_WIDTH_AMBER_PCT,
        "bridge_width": BRIDGE_AMBER_MM,
        "temple_length": TEMPLE_AMBER_MM,
    }[d.dimension]
    return d.deviation / bound


def rank_products(
    user: UserMeasurements, products: Iterable[ProductSpec]
) -> list[tuple[ProductSpec, dict]]:
    """Soft-rank: score every product, nothing is hidden.

    Order: tag (Great fit, Fits with a note, Wear with caution), then total
    normalised deviation (closest fit first), then product_id so the order is
    stable between runs.
    """
    scored: Sequence[tuple[ProductSpec, dict]] = [(p, score_fit(user, p)) for p in products]
    return sorted(
        scored,
        key=lambda pr: (TAG_RANK[pr[1]["tag"]], pr[1]["score"], str(getattr(pr[0], "product_id", ""))),
    )
