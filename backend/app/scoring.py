"""Fit scoring: worst-dimension-wins across structural dimensions.

Frame width tolerance is relative to the user's own face width.
Bridge width / temple length tolerances are fixed mm bands.
Lens width is reported separately as a cosmetic note, not scored.
"""

FRAME_WIDTH_GREEN_PCT = 0.02
FRAME_WIDTH_AMBER_PCT = 0.05

BRIDGE_GREEN_MM = 2
BRIDGE_AMBER_MM = 5

TEMPLE_GREEN_MM = 3
TEMPLE_AMBER_MM = 6

TAG_BY_ZONE = {
    "green": "Great fit",
    "amber": "Fits, with a note",
    "red": "Wear with caution",
}
ZONE_RANK = {"green": 0, "amber": 1, "red": 2}


def _zone(deviation, green_bound, amber_bound):
    if deviation <= green_bound:
        return "green"
    if deviation <= amber_bound:
        return "amber"
    return "red"


def score_fit(user, product) -> dict:
    frame_dev_pct = abs(user.face_width_mm - product.frame_width_mm) / user.face_width_mm
    frame_zone = _zone(frame_dev_pct, FRAME_WIDTH_GREEN_PCT, FRAME_WIDTH_AMBER_PCT)

    bridge_dev = abs(user.bridge_width_mm - product.bridge_width_mm)
    bridge_zone = _zone(bridge_dev, BRIDGE_GREEN_MM, BRIDGE_AMBER_MM)

    temple_dev = abs(user.temple_length_mm - product.temple_length_mm)
    temple_zone = _zone(temple_dev, TEMPLE_GREEN_MM, TEMPLE_AMBER_MM)

    zones = [
        ("frame_width", frame_zone),
        ("bridge_width", bridge_zone),
        ("temple_length", temple_zone),
    ]
    worst_dim, worst_zone = max(zones, key=lambda z: ZONE_RANK[z[1]])

    return {
        "tag": TAG_BY_ZONE[worst_zone],
        "reason": worst_dim if worst_zone != "green" else None,
        "deviations": {
            "frame_width_pct": frame_dev_pct,
            "bridge_width_mm": bridge_dev,
            "temple_length_mm": temple_dev,
        },
    }
