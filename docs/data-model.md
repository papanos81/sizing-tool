# Data Model

## User Profile

| Field              | Type    | Notes                                          |
|---------------------|---------|-------------------------------------------------|
| user_id             | string  | primary key                                     |
| ipd_mm              | float   | interpupillary distance                         |
| face_width_mm       | float   | temple-to-temple, front photo                   |
| bridge_width_mm     | float   | inner eye corner distance, front photo          |
| temple_length_mm    | float   | ear-to-eye distance, side-profile photo         |
| reference_object    | string  | e.g. "card"                                     |
| confidence          | string  | high / medium / low, per capture                |
| captured_at         | datetime|                                                  |
| profile_version     | int     | for future schema evolution                     |

Two captures make up a full profile: **front** (IPD, face width, bridge
width) and **side-profile** (temple length) — both use the same
card-calibration method, just different landmark sets.

## Product Fit Spec

| Field              | Type    | Notes                                          |
|---------------------|---------|-------------------------------------------------|
| product_id          | string  | primary key                                     |
| name                | string  |                                                  |
| category            | string  | controlled enum: oversized, aviator, round, shield, cat-eye, ... |
| lens_width_mm       | float   |                                                  |
| bridge_width_mm     | float   | indexed — used in DB pre-filter                 |
| temple_length_mm    | float   |                                                  |
| frame_width_mm      | float   | indexed — used in DB pre-filter                 |
| spec_source         | string  | manufacturer / manual / estimated               |
| spec_confidence     | string  | unverified / verified                           |

## Fit Result (computed, not persisted)

Computed per user × product on search, not stored as a table — cheap to
recompute, avoids combinatorial blow-up as the catalog grows.

- **Tag logic**: worst-dimension-wins across frame width, bridge width,
  temple length.
- **Frame width tolerance**: relative to the user's own face width
  (percentage-based) — e.g. green ≤2%, amber ≤5%, red beyond.
- **Bridge width / temple length tolerance**: fixed mm bands
  (independent of face size) — e.g. green ≤2mm, amber ≤5mm.
- **Lens width**: shown as a separate cosmetic note ("runs wide/narrow"),
  not folded into the tag.
- **Tags**: "Great fit" / "Fits, with a note" (+ reason) / "Wear with
  caution".

## Search / Matching Flow

1. DB query filters by `category` (simple category match, no free-text
   search for now) and a loose bridge-width pre-filter (±10mm — wider
   than any real tolerance band, purely to shrink the candidate set
   before Python scoring).
2. Python scores each candidate with the full fit logic above.
3. Results sorted: Great fit → Fits, with a note → Wear with caution.
4. Nothing is excluded by fit (soft-rank) — only by category.

## Open / deferred decisions

- Auth / how `user_id` gets created and tied to a real user — not yet
  designed.
- Deployment/infra target — not yet decided.
- Try-on rendering of fit deviation (not just correct scale) — flagged
  early as the harder CV problem, not yet designed.
