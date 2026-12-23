"""rig_humanoid.py on a synthetic A-pose person: joints, weights, clips, refusals."""
import os
import shutil
import subprocess
import unittest

from tests.util import BLENDER, ROOT, skip_if_missing, tmpdir

import bl

HELPER = ROOT / "tests" / "blender" / "make_person.py"
H = 1.79


class RigHumanoidTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        skip_if_missing(BLENDER)
        os.environ["BLENDER"] = BLENDER
        cls.dir = tmpdir("tripo-rig-")
        subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "4", "-P", str(HELPER),
                        "--", str(cls.dir)], check=True, capture_output=True, timeout=120)
        cls.out = cls.dir / "rigged.glb"
        cls.r = bl.run("rig_humanoid.py", ["--model", str(cls.dir / "person.glb"), "--out-model", str(cls.out)])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def near(self, joint, xz, tol=0.05):
        x, _, z = self.r["joints"][joint]
        self.assertLess(((x * H - xz[0]) ** 2 + (z * H - xz[1]) ** 2) ** 0.5, tol * H, (joint, x * H, z * H))

    def test_joints_are_found(self):
        for s, k in (("Left", 1), ("Right", -1)):
            self.near(s + "Arm", (k * .17, 1.38))
            self.near(s + "ForeArm", (k * .33, 1.13))
            self.near(s + "Hand", (k * .46, .92))
            self.near(s + "Leg", (k * .11, .5))
        self.near("Head", (0, 1.52))

    def test_weights(self):
        self.assertLessEqual(self.r["max_influences"], 4)
        self.assertEqual(self.r["head_off_pct"], 0)
        self.assertEqual(self.r["bones"], 22)

    def test_clips(self):
        self.assertEqual(set(self.r["clips"]), {"idle-loop", "walk-loop", "run-loop", "wave"})
        for name, m in self.r["clips"].items():
            self.assertLess(m["slide_pct"], 0.5, name)
            self.assertLess(m["sink_pct"], 1.5, name)
        text = self.out.read_bytes()
        for name in self.r["clips"]:
            self.assertIn(name.encode(), text)
        self.assertIn(b"mixamorig:LeftForeArm", text)

    def test_joint_override_is_mirrored(self):
        j = self.dir / "j.json"
        j.write_text('{"LeftForeArm": [0.2, 0.01, 0.6]}')
        r = bl.run("rig_humanoid.py", ["--model", str(self.dir / "person.glb"), "--out-model",
                                       str(self.dir / "o.glb"), "--clips", "idle", "--joints", str(j)])
        self.assertEqual(r["joints"]["RightForeArm"], [-0.2, 0.01, 0.6])
        self.assertEqual(list(r["clips"]), ["idle-loop"])

    def test_refusals(self):
        for model in (self.dir / "ball.glb", self.out):
            with self.assertRaises(bl.BlenderError):
                bl.run("rig_humanoid.py", ["--model", str(model), "--out-model", str(self.dir / "x.glb")])
            self.assertFalse((self.dir / "x.glb").exists())


if __name__ == "__main__":
    unittest.main()
