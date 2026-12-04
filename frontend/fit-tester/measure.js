// Photo measurement for the fit tester (stopgap until the iPhone depth app).
// Front photo: MediaPipe Face Mesh finds pupils, irises, face edges and nose
// sides; scale comes from the iris (about 11.7 mm across in adults) and, if
// the user taps the card's long edge, from the card (85.60 mm). Side photo:
// taps only (card edge, outer eye corner, top of ear).
//
// Points are auto-placed where possible and can always be re-tapped.

const MP_VERSION = "0.4.1633559619";
const CDN = `https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh@${MP_VERSION}/`;
export const IRIS_MM = 11.7;
export const CARD_MM = 85.6;

// Face Mesh landmark indices (refineLandmarks: true -> 478 points).
const LM = {
  pupilL: 468, pupilR: 473,
  irisL: [469, 471], irisR: [474, 476],
  faceL: 234, faceR: 454,
  noseL: 188, noseR: 412, // nose sides just below the pupils; ~0.3 x PD on a test face. Verify in the validation study.
  eyeInnerL: 133, eyeInnerR: 362, noseBridge: 168,
};

const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

let meshPromise = null;
async function loadMesh() {
  if (meshPromise) return meshPromise;
  meshPromise = (async () => {
    // Prefer files published next to the page (works in sandboxes that block
    // other hosts); fall back to the CDN.
    let base = CDN;
    try {
      const r = await fetch("mediapipe/face_mesh.js", { method: "HEAD" });
      if (r.ok) base = "mediapipe/";
    } catch {}
    // Hosts that only serve web file types get the two binary model files
    // renamed with a .wasm suffix (bytes unchanged).
    const RENAMED = { "face_mesh.binarypb": "face_mesh.binarypb.wasm", "face_mesh_solution_packed_assets.data": "face_mesh_solution_packed_assets.data.wasm" };
    const local = base !== CDN;
    if (!window.FaceMesh) {
      await new Promise((ok, fail) => {
        const s = document.createElement("script");
        s.src = base === CDN ? CDN + "face_mesh.js" : "mediapipe/face_mesh.js";
        s.crossOrigin = "anonymous";
        s.onload = ok;
        s.onerror = () => fail(new Error("Could not load the face model"));
        document.head.appendChild(s);
      });
    }
    const mesh = new window.FaceMesh({ locateFile: (f) => base + (local && RENAMED[f] ? RENAMED[f] : f) });
    mesh.setOptions({ maxNumFaces: 1, refineLandmarks: true, minDetectionConfidence: 0.5, minTrackingConfidence: 0.5 });
    await mesh.initialize();
    return mesh;
  })();
  meshPromise.catch(() => { meshPromise = null; });
  return meshPromise;
}

export async function loadImage(file, maxSide = 1600) {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const k = Math.min(1, maxSide / Math.max(img.naturalWidth, img.naturalHeight));
    const c = document.createElement("canvas");
    c.width = Math.round(img.naturalWidth * k);
    c.height = Math.round(img.naturalHeight * k);
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    return c;
  } finally {
    URL.revokeObjectURL(url);
  }
}

// Returns landmark points in image pixels, or null when no face is found.
export async function detectFront(canvas) {
  const mesh = await loadMesh();
  const lms = await new Promise((ok, fail) => {
    mesh.onResults((r) => ok(r.multiFaceLandmarks && r.multiFaceLandmarks[0]));
    mesh.send({ image: canvas }).catch(fail);
  });
  if (!lms || lms.length < 478) return null;
  const P = (i) => ({ x: lms[i].x * canvas.width, y: lms[i].y * canvas.height });
  const irisPx = (dist(P(LM.irisL[0]), P(LM.irisL[1])) + dist(P(LM.irisR[0]), P(LM.irisR[1]))) / 2;
  // Head turned sideways shrinks one side: compare the inner-eye-corner to
  // nose-bridge distances left and right.
  const l = dist(P(LM.eyeInnerL), P(LM.noseBridge));
  const r = dist(P(LM.eyeInnerR), P(LM.noseBridge));
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const l of lms) {
    x0 = Math.min(x0, l.x); x1 = Math.max(x1, l.x); y0 = Math.min(y0, l.y); y1 = Math.max(y1, l.y);
  }
  return {
    box: { x: x0 * canvas.width, y: y0 * canvas.height, w: (x1 - x0) * canvas.width, h: (y1 - y0) * canvas.height },
    points: {
      pupils: [P(LM.pupilL), P(LM.pupilR)],
      face: [P(LM.faceL), P(LM.faceR)],
      nose: [P(LM.noseL), P(LM.noseR)],
    },
    irisPx,
    turn: Math.abs(l - r) / Math.max(l, r),
  };
}

// px-per-mm from the iris, from the card, and the measurements in mm.
export function frontMeasurements(front, card) {
  const out = { scales: {}, warnings: [] };
  if (front.irisPx) out.scales.iris = front.irisPx / IRIS_MM;
  if (card && card.length === 2) out.scales.card = dist(card[0], card[1]) / CARD_MM;
  const scale = out.scales.card ?? out.scales.iris;
  out.source = out.scales.card ? "card" : "iris";
  if (!scale) return out;
  const p = front.points;
  out.ipd_mm = dist(p.pupils[0], p.pupils[1]) / scale;
  out.face_width_mm = dist(p.face[0], p.face[1]) / scale;
  out.nose_width_mm = dist(p.nose[0], p.nose[1]) / scale;
  if (out.scales.card && out.scales.iris) {
    const gap = Math.abs(out.scales.card - out.scales.iris) / out.scales.card;
    out.scaleGap = gap;
    if (gap > 0.08) out.warnings.push(`Card and iris scales differ by ${Math.round(gap * 100)} %. Hold the card flat against your forehead and retake.`);
  }
  if (front.turn > 0.12) out.warnings.push("Your head looks turned to one side. Face the camera straight on and retake.");
  if (out.ipd_mm && (out.ipd_mm < 50 || out.ipd_mm > 76)) out.warnings.push("Pupil distance is outside the usual adult range (about 54-74 mm). Check the scale.");
  return out;
}

// Crop the photo to the face (with room above it for the card on the
// forehead) so the points are big enough to check and re-tap. Returns the
// cropped canvas and the front result with points moved into its frame.
export function cropToFace(canvas, front) {
  const b = front.box;
  const x = Math.max(0, b.x - b.w * 0.45), y = Math.max(0, b.y - b.h * 0.7);
  const w = Math.min(canvas.width - x, b.w * 1.9), h = Math.min(canvas.height - y, b.h * 1.9);
  const c = document.createElement("canvas");
  c.width = Math.round(w); c.height = Math.round(h);
  c.getContext("2d").drawImage(canvas, x, y, w, h, 0, 0, c.width, c.height);
  const shift = (p) => ({ x: p.x - x, y: p.y - y });
  const points = Object.fromEntries(Object.entries(front.points).map(([k, v]) => [k, v.map(shift)]));
  return { canvas: c, front: { ...front, points } };
}

export function sideMeasurement(card, eye, ear) {
  if (!card || card.length !== 2 || !eye || !ear) return null;
  return dist(eye, ear) / (dist(card[0], card[1]) / CARD_MM);
}
