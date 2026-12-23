"""Tests for scripts/studio_plan.py (no browser, no credits) and the Studio price table."""
import json
import shutil
import subprocess
import sys
import unittest

from tests.util import SCRIPTS, tmpdir

import studio_plan  # noqa: E402  (tests.util puts scripts/ on sys.path)
import lessons  # noqa: E402

CLI = str(SCRIPTS / "studio_plan.py")


def run(step, *args):
    p = subprocess.run([sys.executable, CLI, json.dumps(step), *map(str, args)],
                       capture_output=True, text=True)
    lines = p.stdout.strip().splitlines()
    return p.returncode, (json.loads(lines[-1]) if lines else None)


def done(kind, n=1):
    return {"label": f"crate-{kind}-v{n:02d}", "kind": kind, "status": "done"}


class StudioPlan(unittest.TestCase):
    def setUp(self):
        self.tmp = tmpdir()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.img = self.tmp / "front.png"
        self.img.write_bytes(b"\x89PNG fake")

    def smart(self, **params):
        return {"kind": "smart_mesh", "label": "crate-smart_mesh-v01",
                "input": {"mode": "image", "image": str(self.img)}, "params": params}

    def test_price_table_covers_every_paid_kind(self):
        table = studio_plan.prices()
        missing = [k for k in studio_plan.KINDS if k not in studio_plan.FREE and k not in table]
        self.assertEqual(missing, [], "paid kinds missing from studio_prices.json (null = not measured)")

    def test_quad_polycount(self):
        self.assertEqual(studio_plan.quad_polycount_for(6000), 3200)
        self.assertEqual(studio_plan.quad_polycount_for(100), studio_plan.POLY_MIN)

    def test_smart_mesh_ok_and_priced(self):
        code, out = run(self.smart(topology="quad", budget_tris=6000, generations=4))
        self.assertEqual(code, 0, out)
        self.assertTrue(out["paid"])
        self.assertEqual(out["estimate"]["credits"], 100)
        text = " ".join(out["settings"])
        self.assertIn("3200", text)
        self.assertIn("Private", text)
        self.assertIn("balance", out["settings"][-1])

    def test_hyphenated_asset_label(self):
        step = self.smart(budget_tris=6000)
        step["label"] = "news-kiosk-smart_mesh-v01"
        self.assertEqual(run(step)[0], 0)
        step["label"] = "crate-v1"
        code, out = run(step)
        self.assertEqual(code, 5, out)

    def test_missing_image_is_not_found(self):
        step = self.smart(budget_tris=6000)
        step["input"]["image"] = str(self.tmp / "nope.png")
        self.assertEqual(run(step)[0], 3)

    def test_texture_needs_remove_lighting(self):
        step = {"kind": "texture", "label": "crate-texture-v01", "params": {"resolution": "2K"}}
        self.assertEqual(run(step)[0], 2)
        step["params"]["remove_lighting"] = False
        code, out = run(step)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["estimate"]["credits"], 10)

    def test_rig_limits(self):
        step = {"kind": "rig", "label": "hero-rig-v01", "params": {"tris": 190000}}
        self.assertEqual(run(step)[0], 5)
        r = studio_plan.check({"kind": "rig", "label": "hero-rig-v01", "params": {"tris": 40000}},
                              [done("hd_model")])
        self.assertTrue(any("retopologised" in e for e in r["errors"]))
        r = studio_plan.check({"kind": "rig", "label": "hero-rig-v01", "params": {"tris": 40000}},
                              [done("hd_model"), done("retopo")])
        self.assertEqual(r["errors"], [])

    def test_animation_needs_rig_and_is_free(self):
        step = {"kind": "animate_preset", "label": "hero-animate_preset-v01",
                "params": {"animations": ["Idle", "Walk"]}}
        r = studio_plan.check(step, [done("smart_mesh")])
        self.assertTrue(r["errors"])
        r = studio_plan.check(step, [done("smart_mesh"), done("rig")])
        self.assertEqual((r["errors"], r["paid"], r["estimate"]["credits"]), ([], False, 0))

    def test_reroll_cap(self):
        chain = [done("smart_mesh", i) for i in (1, 2, 3)]
        r = studio_plan.check(self.smart(budget_tris=6000), chain)
        self.assertTrue(any("re-roll cap" in e for e in r["errors"]))

    def test_reroll_cap_counts_per_part(self):
        chain = [dict(done("smart_mesh", n), part="head") for n in (1, 2, 3)]
        head = dict(self.smart(budget_tris=6000), part="head")
        self.assertFalse(studio_plan.check(head, chain)["ok"])
        body = dict(head, part="body")
        self.assertTrue(studio_plan.check(body, chain)["ok"])

    def test_canvas_image_steps_need_no_model(self):
        for kind in ("element_extraction", "cutout"):
            step = {"kind": kind, "label": f"crate-{kind}-v01", "params": {}}
            out = studio_plan.check(step, [])
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["estimate"]["credits"], 0)
            self.assertEqual(out["warnings"], [])

    def test_user_supplied_raw_counts_as_a_model(self):
        r = studio_plan.check({"kind": "retopo", "label": "crate-retopo-v01",
                               "params": {"budget_tris": 6000}},
                              [{"label": "crate-generate-v01", "kind": "generate", "status": "done"}])
        self.assertFalse(any("no finished generation" in w for w in r["warnings"]))

    def test_rigged_export_selects_animations(self):
        code, out = run({"kind": "export", "label": "hero-export-v01",
                         "params": {"format": "FBX", "texture": "2K", "rigged": True}})
        self.assertEqual(code, 0, out)
        self.assertFalse(out["paid"])
        self.assertIn("Select All", " ".join(out["settings"]))

    def test_unknown_kind_is_usage(self):
        self.assertEqual(run({"kind": "decimate", "label": "crate-decimate-v01"})[0], 2)


class StudioModelFamilies(unittest.TestCase):
    def test_family(self):
        self.assertEqual(lessons.family("H3.1"), lessons.family("H3.5"))
        self.assertNotEqual(lessons.family("P2.0"), lessons.family("H3.5"))
        self.assertEqual(lessons.family("v3.1-20260211"), "v3.1")


if __name__ == "__main__":
    unittest.main()
