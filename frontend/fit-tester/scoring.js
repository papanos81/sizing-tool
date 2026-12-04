// JavaScript port of backend/app/scoring.py for the browser test page.
// Keep in step with the Python engine: backend/tests/test_js_parity.py runs
// both on the same cases and fails if they disagree.

export const DEFAULTS = Object.freeze({
  frameGreenPct: 0.02,
  frameAmberPct: 0.05,
  bridgeGreenMm: 2,
  bridgeAmberMm: 5,
  templeGreenMm: 3,
  templeAmberMm: 6,
  templeBehindEarMm: 35,
  lensWideOffsetMm: 15,
  lensNarrowOffsetMm: 0,
});

export const GREAT_FIT = "Great fit";
export const FITS_WITH_NOTE = "Fits, with a note";
export const WEAR_WITH_CAUTION = "Wear with caution";
export const TAG_RANK = { [GREAT_FIT]: 0, [FITS_WITH_NOTE]: 1, [WEAR_WITH_CAUTION]: 2 };
const ZONE_RANK = { green: 0, amber: 1, red: 2 };
const EPS = 1e-9;

export const USER_RANGES = {
  face_width_mm: [90, 220],
  nose_width_mm: [8, 40],
  ear_reach_mm: [60, 160],
  ipd_mm: [40, 90],
};
export const PRODUCT_RANGES = {
  frame_width_mm: [90, 220],
  bridge_width_mm: [8, 40],
  temple_length_mm: [100, 180],
  lens_width_mm: [30, 90],
};
const OPTIONAL_USER = new Set(["ear_reach_mm", "ipd_mm"]);

function check(obj, ranges, optional, label) {
  for (const [field, [lo, hi]] of Object.entries(ranges)) {
    const v = obj[field];
    if (v === null || v === undefined) {
      if (optional.has(field)) continue;
      throw new Error(`${label}.${field} is missing`);
    }
    if (typeof v !== "number") throw new Error(`${label}.${field} must be a number`);
    if (!Number.isFinite(v) || v < lo || v > hi) {
      throw new Error(`${label}.${field}=${v} is outside the plausible range ${lo}-${hi} mm`);
    }
  }
}

const zone = (dev, green, amber) => (dev <= green + EPS ? "green" : dev <= amber + EPS ? "amber" : "red");
const direction = (d, bigger, smaller) => (Math.abs(d) <= EPS ? "exact" : d > 0 ? bigger : smaller);

function lensNote(user, product, cfg) {
  if (user.ipd_mm === null || user.ipd_mm === undefined) return null;
  const offset = product.lens_width_mm + product.bridge_width_mm - user.ipd_mm;
  if (offset > cfg.lensWideOffsetMm + EPS) return "runs wide";
  if (offset < cfg.lensNarrowOffsetMm - EPS) return "runs narrow";
  return null;
}

export function scoreFit(user, product, cfg = DEFAULTS) {
  check(user, USER_RANGES, OPTIONAL_USER, "user");
  check(product, PRODUCT_RANGES, new Set(), "product");

  const amberBound = {
    frame_width: cfg.frameAmberPct,
    bridge_width: cfg.bridgeAmberMm,
    temple_length: cfg.templeAmberMm,
  };
  const dims = [];

  const frameDelta = product.frame_width_mm - user.face_width_mm;
  const frameDev = Math.abs(frameDelta) / user.face_width_mm;
  dims.push({ dimension: "frame_width", zone: zone(frameDev, cfg.frameGreenPct, cfg.frameAmberPct),
    direction: direction(frameDelta, "wide", "narrow"), delta_mm: frameDelta, deviation: frameDev });

  const bridgeDelta = product.bridge_width_mm - user.nose_width_mm;
  dims.push({ dimension: "bridge_width", zone: zone(Math.abs(bridgeDelta), cfg.bridgeGreenMm, cfg.bridgeAmberMm),
    direction: direction(bridgeDelta, "wide", "narrow"), delta_mm: bridgeDelta, deviation: Math.abs(bridgeDelta) });

  const missing = [];
  if (user.ear_reach_mm === null || user.ear_reach_mm === undefined) {
    missing.push("temple_length");
  } else {
    const t = product.temple_length_mm - (user.ear_reach_mm + cfg.templeBehindEarMm);
    dims.push({ dimension: "temple_length", zone: zone(Math.abs(t), cfg.templeGreenMm, cfg.templeAmberMm),
      direction: direction(t, "long", "short"), delta_mm: t, deviation: Math.abs(t) });
  }

  const norm = (d) => d.deviation / amberBound[d.dimension];
  const reds = dims.filter((d) => d.zone === "red");
  const ambers = dims.filter((d) => d.zone === "amber");
  const tag = reds.length || ambers.length >= 2 ? WEAR_WITH_CAUTION : ambers.length ? FITS_WITH_NOTE : GREAT_FIT;

  const reasons = [...reds, ...ambers]
    .sort((a, b) => ZONE_RANK[b.zone] - ZONE_RANK[a.zone] || norm(b) - norm(a))
    .map((d) => ({ dimension: d.dimension, zone: d.zone, direction: d.direction,
      delta_mm: Math.round(d.delta_mm * 100) / 100 }));

  const deviations = { frame_width_pct: frameDev, bridge_width_mm: Math.abs(bridgeDelta) };
  if (!missing.length) deviations.temple_length_mm = dims[2].deviation;

  return {
    tag,
    reason: reasons.length ? reasons[0].dimension : null,
    reasons,
    lens_note: lensNote(user, product, cfg),
    missing,
    deviations,
    score: dims.reduce((s, d) => s + norm(d), 0),
    zones: Object.fromEntries(dims.map((d) => [d.dimension, { zone: d.zone, delta_mm: d.delta_mm, deviation: d.deviation }])),
  };
}

export function rankProducts(user, products, cfg = DEFAULTS) {
  return products
    .map((p) => [p, scoreFit(user, p, cfg)])
    .sort((a, b) => TAG_RANK[a[1].tag] - TAG_RANK[b[1].tag] || a[1].score - b[1].score ||
      String(a[0].product_id ?? "").localeCompare(String(b[0].product_id ?? "")));
}

// "58□18-145", "58-18-145", "58 18 145", "58[]18 145" -> {lens, bridge, temple}
export function parseSizeCode(text) {
  const nums = String(text).match(/\d+(?:[.,]\d+)?/g);
  if (!nums || nums.length < 3) return null;
  const [lens, bridge, temple] = nums.slice(0, 3).map((n) => Number(n.replace(",", ".")));
  return { lens, bridge, temple };
}

// Front width is rarely printed; 2 x lens + bridge + ~8 mm for the hinges is a
// common rule of thumb. Used only when the user hasn't measured it.
export const estimateFrameWidth = (lens, bridge) => 2 * lens + bridge + 8;
