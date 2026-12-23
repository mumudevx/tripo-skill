"""join_head.py on synthetic lathe models: fit, cut, collar kept, colours, refusals."""
import os
import shutil
import subprocess
import unittest

from tests.util import BLENDER, ROOT, skip_if_missing, tmpdir

import bl
import glbstat

HELPER = ROOT / "tests" / "blender" / "make_head_body.py"


class JoinHeadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        skip_if_missing(BLENDER)
        os.environ["BLENDER"] = BLENDER
        cls.dir = tmpdir("tripo-join-")
        subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "4", "-P", str(HELPER),
                        "--", str(cls.dir)], check=True, capture_output=True, timeout=120)
        cls.out = cls.dir / "joined.glb"
        cls.r = bl.run("join_head.py", ["--body", str(cls.dir / "body.glb"), "--head",
                                        str(cls.dir / "head.glb"), "--out-model", str(cls.out)])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_scale_and_fit(self):
        self.assertAlmostEqual(self.r["scale"], 0.2, delta=0.006)   # the head model is 5x too big
        self.assertLess(self.r["fit_rms_pct"], 1.5)

    def test_cut_is_at_the_bare_neck_not_the_collar(self):
        z = self.r["cut_z"] * 1.80
        self.assertTrue(1.50 < z < 1.58, z)

    def test_collar_survives_and_old_head_is_gone(self):
        # collar + torso stay; the body keeps no face of its old skull
        doc, blob = glbstat.parse_glb(self.out.read_bytes())
        top = {}
        for n in doc["nodes"]:
            prims = doc["meshes"][n["mesh"]]["primitives"]
            top[n["name"]] = max(doc["accessors"][p["attributes"]["POSITION"]]["max"][1] for p in prims)
        self.assertEqual(set(top), {"Body", "Head"})
        self.assertAlmostEqual(top["Body"], 1.60, delta=0.01)        # the collar's upper edge
        self.assertAlmostEqual(top["Head"], 1.80, delta=0.02)

    def test_colour_is_matched(self):
        self.assertGreater(self.r["color_delta_before"], 0.05)
        self.assertLess(self.r["color_delta_after"], 0.02)

    def test_two_different_heads_are_refused(self):
        with self.assertRaises(bl.BlenderError) as e:
            bl.run("join_head.py", ["--body", str(self.dir / "body.glb"), "--head",
                                    str(self.dir / "box.glb"), "--out-model", str(self.dir / "x.glb")])
        self.assertEqual(e.exception.code, 2, e.exception.stderr_tail)
        self.assertFalse((self.dir / "x.glb").exists())


if __name__ == "__main__":
    unittest.main()
