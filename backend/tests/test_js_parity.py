"""The browser test page uses a JavaScript port of the scoring engine
(frontend/fit-tester/scoring.js). Run both on the same cases and fail if they
disagree, so the page never tests different rules from the backend.
Skipped when Node.js is not installed."""
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from app.scoring import TEMPLE_BEHIND_EAR_MM, rank_products, score_fit

NODE = shutil.which("node")
JS = Path(__file__).resolve().parents[2] / "frontend" / "fit-tester" / "scoring.js"

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js not installed")

RUNNER = """
import { scoreFit, rankProducts } from %s;
const cases = JSON.parse(process.argv[1]);
const out = cases.map(([u, p]) => { try { return scoreFit(u, p); } catch (e) { return { error: e.message }; } });
const ranked = rankProducts(cases[0][0], cases.slice(0, 40).map(([, p], i) => ({ ...p, product_id: "p" + i })))
  .map(([p]) => p.product_id);
console.log(JSON.stringify({ out, ranked }));
"""


def _cases():
    rnd = random.Random(42)
    cases = []
    for _ in range(400):
        face = rnd.uniform(110, 170)
        nose = rnd.uniform(14, 25)
        reach = rnd.choice([None, rnd.uniform(90, 120)])
        user = dict(face_width_mm=face, nose_width_mm=nose, ear_reach_mm=reach,
                    ipd_mm=rnd.choice([None, rnd.uniform(55, 72)]))
        prod = dict(frame_width_mm=face + rnd.uniform(-12, 12), bridge_width_mm=nose + rnd.uniform(-5, 8),
                    temple_length_mm=(reach or 105) + TEMPLE_BEHIND_EAR_MM + rnd.uniform(-10, 10),
                    lens_width_mm=rnd.uniform(45, 65))
        cases.append((user, prod))
    base_u = dict(face_width_mm=140.0, nose_width_mm=18.0, ear_reach_mm=105.0, ipd_mm=63.0)
    base_p = dict(frame_width_mm=140.0, bridge_width_mm=18.0, temple_length_mm=140.0, lens_width_mm=52.0)
    for u_kw, p_kw in [({}, {}), ({}, {"frame_width_mm": 142.8}), ({}, {"bridge_width_mm": 20.0}),
                       ({}, {"bridge_width_mm": 23.0}), ({}, {"temple_length_mm": 146.0}),
                       ({"face_width_mm": -140.0}, {}), ({"face_width_mm": 14.0}, {}),
                       ({}, {"bridge_width_mm": -18.0}), ({"nose_width_mm": None}, {})]:
        cases.append(({**base_u, **u_kw}, {**base_p, **p_kw}))
    return cases


def test_js_port_matches_python():
    cases = _cases()
    proc = subprocess.run([NODE, "--input-type=module", "-e", RUNNER % json.dumps(JS.as_uri()), json.dumps(cases)],
                          capture_output=True, text=True, check=True)
    result = json.loads(proc.stdout)
    for (u, p), js in zip(cases, result["out"]):
        try:
            py = score_fit(type("U", (), u), type("P", (), p))
        except ValueError:
            assert "error" in js, (u, p, js)
            continue
        assert "error" not in js, (u, p, js)
        assert js["tag"] == py["tag"], (u, p)
        assert js["reason"] == py["reason"], (u, p)
        assert [(r["dimension"], r["zone"], r["direction"]) for r in js["reasons"]] == \
               [(r["dimension"], r["zone"], r["direction"]) for r in py["reasons"]], (u, p)
        for a, b in zip(js["reasons"], py["reasons"]):
            assert a["delta_mm"] == pytest.approx(b["delta_mm"], abs=0.011)
        assert js["lens_note"] == py["lens_note"]
        assert js["missing"] == py["missing"]
        assert js["deviations"] == pytest.approx(py["deviations"])
        assert js["score"] == pytest.approx(py["score"])

    user = type("U", (), cases[0][0])
    prods = [type("P", (), {**p, "product_id": f"p{i}"}) for i, (_, p) in enumerate(cases[:40])]
    assert result["ranked"] == [p.product_id for p, _ in rank_products(user, prods)]
