# Roadmap & Issue Backlog

Suggested milestones and issues to create on the GitHub Project board.
Labels suggested per issue: `backend` / `frontend` / `data-model` /
`infra` / `decision-needed`.

## Milestone 1 — Measurement Pipeline (MVP core)

- [ ] `backend` `data-model` Set up FastAPI project skeleton + SQLAlchemy
      async engine + Alembic init
- [ ] `backend` `data-model` Implement `UserProfile` and `Product` models
      + initial Alembic migration
- [ ] `backend` Implement `detect_card()` — OpenCV contour/edge detection
      for reference card, returns 4 corners
- [ ] `backend` Implement scale calculation (px-per-mm) from card corners
- [ ] `backend` Integrate MediaPipe Face Mesh for front-photo landmarks
      (IPD, face width, bridge width)
- [ ] `backend` `decision-needed` Integrate side-profile landmark
      detection for temple length (test MediaPipe accuracy on
      non-frontal faces; handle hair/ear occlusion)
- [ ] `backend` Build `POST /api/measure` endpoint (front + side capture
      modes) with structured error reasons (card not found, face not
      detected, angle invalid, ear not detected)
- [ ] `backend` Build `POST /api/profile` and `GET /api/profile/{id}`
- [ ] `frontend` `decision-needed` Choose frontend framework/tooling for
      capture UI
- [ ] `frontend` Build camera capture page (front + side-profile flow)
      with card-outline guide overlay
- [ ] `frontend` Implement client-side pre-checks (face detection,
      frontal-angle check, lighting check, rough card heuristic) to
      gate the capture button before hitting the backend
- [ ] `frontend` Wire capture UI to `/api/measure` and `/api/profile`

## Milestone 2 — Fit Scoring & Catalog Matching

- [ ] `backend` `data-model` Implement `Product` catalog schema +
      seed/import script for initial catalog data
- [ ] `backend` Implement `score_fit()` (worst-dimension-wins, relative
      frame-width tolerance, fixed bridge/temple tolerances)
- [ ] `backend` Implement `search_and_score()` — category filter + loose
      DB pre-filter + Python scoring + sort
- [ ] `backend` Build `GET /api/search` endpoint (category + user_id →
      tagged, sorted product list)
- [ ] `frontend` Build category browse/search UI
- [ ] `frontend` Render fit tags + reason in product list/grid

## Milestone 3 — Try-On

- [ ] `decision-needed` Design how try-on visually communicates fit
      deviation (not just correct scale) — the harder CV problem,
      not yet designed
- [ ] `frontend` Integrate try-on rendering for pre-filtered candidates

## Milestone 4 — Accounts & Infra

- [ ] `decision-needed` Design auth / how `user_id` is created and tied
      to a real user (not yet discussed)
- [ ] `infra` `decision-needed` Choose deployment target for FastAPI +
      PostgreSQL + frontend
- [ ] `infra` Set up staging/production environments

## Backlog / not yet scheduled

- Category taxonomy definition (fixed enum list) — needed before
  catalog seeding
- Tolerance band tuning based on real fit-complaint data (currently
  placeholder values: frame ±2%/±5%, bridge ±2mm/±5mm, temple ±3mm/±6mm)
- Coin (or other) reference object as a fallback to card
