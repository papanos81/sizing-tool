# Data Model

## User Profile

| Field              | Type    | Notes                                          |
|---------------------|---------|-------------------------------------------------|
| user_id             | string  | primary key                                     |
| ipd_mm              | float   | interpupillary distance, front photo            |
| face_width_mm       | float   | temple-to-temple, front photo                   |
| nose_width_mm       | float   | nose width at nose-pad height, front photo      |
| ear_reach_mm        | float?  | hinge point (outer eye socket edge) to top of ear, side-profile photo; empty until that capture is done |
| reference_object    | string  | e.g. "card"                                     |
| confidence          | string  | high / medium / low, per capture                |
| captured_at         | datetime| timezone-aware                                  |
| profile_version     | int     | for future schema evolution (DB default 1)      |
| created_at          | datetime| set by the database                             |

Two captures make up a full profile: **front** (IPD, face width, nose
width) and **side-profile** (ear reach). A front-only profile is valid;
temple length is then reported as "missing" instead of scored.

### Why these definitions

Each user measurement must describe the same thing as the frame spec it is
compared with:

- A frame's **bridge** is the gap between the lenses (typically 14–24 mm),
  so it is compared with the **nose width at pad height**. The earlier
  inner-eye-corner distance (~28–35 mm) made every frame score red.
- A frame's **temple length** runs from the hinge to the tip, including the
  bend behind the ear (typically 135–150 mm). The required temple length is
  `ear_reach_mm + TEMPLE_BEHIND_EAR_MM` (placeholder 35 mm, to be tuned).

## Product Fit Spec

| Field              | Type    | Notes                                          |
|---------------------|---------|-------------------------------------------------|
| product_id          | string  | primary key                                     |
| name                | string  |                                                  |
| category            | string  | controlled enum: oversized, aviator, round, shield, cat-eye, ... (indexed) |
| lens_width_mm       | float   |                                                  |
| bridge_width_mm     | float   | gap between the lenses                          |
| temple_length_mm    | float   | hinge to tip, including the bend                |
| frame_width_mm      | float   |                                                  |
| spec_source         | string  | manufacturer / manual / estimated               |
| spec_confidence     | string  | unverified / verified                           |

All mm columns have a "greater than zero" check constraint.

## Fit Result (computed, not persisted)

Computed per user × product on search, not stored as a table — cheap to
recompute, avoids combinatorial blow-up as the catalog grows.

| Dimension      | Compared with                            | Green  | Amber  | Red    |
|----------------|------------------------------------------|--------|--------|--------|
| Frame width    | face width (relative)                    | ≤ 2 %  | ≤ 5 %  | > 5 %  |
| Bridge width   | nose width at pad height                 | ≤ 2 mm | ≤ 5 mm | > 5 mm |
| Temple length  | ear reach + behind-ear allowance         | ≤ 3 mm | ≤ 6 mm | > 6 mm |

Band edges count as the better zone (exactly 2 % is green). All bands are
placeholders until tuned with real fit data.

- **Tags**:
  - "Great fit": every scored dimension green.
  - "Fits, with a note": exactly one amber, no red.
  - "Wear with caution": any red, or two or more ambers.
- **Reasons**: every non-green dimension, worst first, with direction
  (wide / narrow, long / short) and the signed difference in mm.
- **Lens width**: separate cosmetic note, never part of the tag.
  `lens + bridge − IPD` above 10 mm → "runs wide", below 0 mm → "runs
  narrow" (placeholder thresholds).
- **Validation**: missing, non-numeric or implausible values (e.g. cm
  instead of mm) raise an error instead of being scored.

## Search / Matching Flow

1. DB query filters by `category` only (simple category match, no free-text
   search for now). No fit pre-filter: scoring a few thousand products in
   Python is cheap, and a pre-filter would hide results.
2. Python scores each candidate with the full fit logic above
   (`rank_products`).
3. Results sorted: Great fit → Fits, with a note → Wear with caution; within
   a tag, closest overall fit first, then by product id so the order is
   stable.
4. Nothing is excluded by fit (soft-rank) — only by category.

## Open / deferred decisions

- Frame width target: currently symmetric around face width. Frames usually
  fit best slightly *wider* than the face; consider a target of face width
  plus a few mm, stricter on the narrow side.
- Behind-ear allowance and lens-note thresholds: placeholders, to tune.
- Product fields still missing: lens height, nose-pad type (adjustable pads
  are more forgiving on bridge), front width vs total width, size variants.
- Capture history: `user_id` is the primary key, so one profile per user.
- Auth / how `user_id` gets created and tied to a real user — not yet
  designed.
- Deployment/infra target — not yet decided.
- Try-on rendering of fit deviation (not just correct scale) — flagged
  early as the harder CV problem, not yet designed.
