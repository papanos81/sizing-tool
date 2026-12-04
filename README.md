# Sizing Tool — MM-Based Face Sizing & Sunglasses Fit Matching

A web-based tool that measures a user's face dimensions from photos (using a
reference card for scale) and matches them against a sunglasses catalog's
physical fit specs, returning a fit tag ("Great fit" / "Fits, with a note" /
"Wear with caution") per product.

## Why

Independent eyewear sellers see high return rates because frames look right
on screen but don't fit in reality. This tool closes the gap between
"how does it look" (try-on) and "what are my actual measurements"
(fit accuracy) — using a phone camera and a standard card, no special
hardware required.

## Architecture

```
sizing-tool/
├── frontend/     # Camera capture UI (JS), client-side pre-checks, try-on
├── backend/      # FastAPI service: card/face detection, mm calculation,
│                 # fit scoring, catalog matching (SQLAlchemy + PostgreSQL)
├── docs/         # Architecture decisions, API contracts, data model
└── .github/      # CI workflows (path-filtered per package)
```

## How it works (high level)

1. **Capture**: user takes a front-facing photo and a side-profile photo,
   each holding a standard card (85.60 × 53.98mm) for scale.
2. **Measure**: backend detects the card (OpenCV) to establish a
   pixels-per-mm ratio, detects face landmarks (MediaPipe) to compute
   IPD, face width, nose width at pad height, and ear reach (hinge to
   top of ear) in mm.
3. **Match**: user searches sunglasses by category; results are scored
   against their mm profile and tagged by fit, sorted best-first
   (soft-rank — nothing is hidden).
4. **Try-on**: pre-filtered candidates are rendered at true scale.

See `docs/` for detailed design decisions.

## Stack

- **Frontend**: JS/HTML camera capture (MediaPipe + opencv.js for
  client-side pre-checks), framework TBD
- **Backend**: FastAPI, MediaPipe, OpenCV, SQLAlchemy (async), PostgreSQL,
  Alembic for migrations
- **Deploy**: TBD

## Status

Early build — see the GitHub Project board and Issues for current progress
and roadmap.

## Fit tester (no camera needed)

`frontend/fit-tester/index.html` is a browser page for checking the fit
engine by hand: type in calliper measurements of your face and the size
printed inside frames you own, rate how each one feels, and see whether the
engine agrees. Serve the folder (`python3 -m http.server` inside
`frontend/fit-tester`) and open it. It uses `scoring.js`, a JavaScript port
of `backend/app/scoring.py`; `backend/tests/test_js_parity.py` fails if the
two ever disagree.

The page's **Measure from photos** panel is a stopgap until the iPhone depth
app: MediaPipe Face Mesh (loaded from jsDelivr, or from a `mediapipe/` folder
next to the page) finds pupils, irises, face edges and nose sides in a front
photo. Scale comes from a bank card held flat on the forehead (tap its long
edge, 85.60 mm) or, without one, from the iris (~11.7 mm). The side photo is
tap-only, for ear reach. Every point can be re-tapped; photos never leave the
browser. Landmark choices (face edges 234/454, nose 188/412) still need
checking against calliper measurements.
