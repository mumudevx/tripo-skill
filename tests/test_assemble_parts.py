"""assemble_parts.py on the synthetic person's parts."""
import json
import os
import shutil
import subprocess
import unittest

from tests.util import BLENDER, ROOT, skip_if_missing, tmpdir

import bl

HELPER = ROOT / "tests" / "blender" / "make_person.py"


class AssemblePartsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        skip_if_missing(BLENDER)
        os.environ["BLENDER"] = BLENDER
        cls.dir = tmpdir("tripo-asm-")
        subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "4", "-P", str(HELPER),
                        "--", str(cls.dir)], check=True, capture_output=True, timeout=120)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def go(self, *parts, extra=()):
        plan = self.dir / "p.json"
        plan.write_text(json.dumps({"parts": list(parts)}))
        return bl.run("assemble_parts.py", ["--plan", str(plan), *(extra or ("--out-model", str(self.dir / "o.glb")))])

    def test_place_pair_and_cut(self):
        ball = {"name": "torso", "file": "ball.glb", "scale": 0.5, "at": [0.1, 0, 0.3]}
        pair = {"name": "hands", "file": "pair.glb", "scale": 0.5, "pair": [0.4, 0.02, 0.9], "cut_above": 0.8}
        r = self.go(ball, pair)["parts"]
        self.assertAlmostEqual(r["torso"]["min"][2], 0.3, places=3)
        self.assertAlmostEqual((r["torso"]["min"][0] + r["torso"]["max"][0]) / 2, 0.1, places=3)
        self.assertAlmostEqual((r["hands"]["min"][0] + r["hands"]["max"][0]) / 2, 0, places=2)
        self.assertGreater(r["hands"]["max"][0], 0.38)
        self.assertGreater(r["hands"]["max"][2], 0.79)          # cut faces are gone, not the rest

    def test_strip_keeps_the_front(self):
        r = self.go({"name": "shirt", "file": "ball.glb", "scale": 1, "at": [0, 0, 0],
                     "strip": {"half_width": 0.2, "z": [0.3, 0.8]}})["parts"]["shirt"]
        self.assertGreater(r["tris"], 0)

    def test_measure_and_refusals(self):
        r = self.go({"name": "t", "file": "ball.glb", "scale": 1}, extra=("--measure",))
        self.assertGreater(len(r["parts"]["t"]), 3)
        for bad in ({"name": "t", "file": "ball.glb", "scale": 1}, {"name": "t", "file": "ball.glb", "scale": 1, "at": [0, 0, 0], "x": 1},
                    {"name": "t", "file": "person.glb", "scale": 1, "at": [0, 0, 0]}):
            with self.assertRaises(bl.BlenderError):
                self.go(bad)


if __name__ == "__main__":
    unittest.main()
