"""Checks on the skill's reference docs (references/*.md).

The skill drives Tripo Studio through the web page only, so no reference may hold a runnable
`tripo ...` command (the CLI is gone) and every paid fix rung must be a step studio_plan.py plans.
"""
import ast
import json
import re
import sys
import unittest

from tests.util import ROOT, SCRIPTS

sys.path.insert(0, str(SCRIPTS))
import studio_plan  # noqa: E402

REFS = ROOT / "references"
THRESHOLDS = SCRIPTS / "data" / "qa_thresholds.json"
QA_PY = SCRIPTS / "blender" / "qa.py"
PREFLIGHT_PY = SCRIPTS / "blender" / "preflight_img.py"
LESSONS_PY = SCRIPTS / "lessons.py"

EXPECTED = ("studio-ui.md", "prompting.md", "generation-planning.md", "image-preflight.md",
            "qa-checklist.md", "fix-tradeoffs.md", "rigging.md", "godot.md", "lessons-system.md",
            "profile-schema.md")
MAX_LINES = 400
FENCE_CMD = re.compile(r"^\s*(?:\$\s*)?(?:rtk\s+)?tripo\s", re.M)


def reference_files():
    return sorted(REFS.glob("*.md"))


class References(unittest.TestCase):

    def test_expected_files(self):
        missing = [n for n in EXPECTED if not (REFS / n).is_file()]
        self.assertEqual(missing, [], "reference files missing")

    def test_no_higgsfield(self):
        paths = [ROOT / "SKILL.md"] + list(REFS.rglob("*")) + list(SCRIPTS.rglob("*"))
        hits = []
        for p in paths:
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if "higgsfield" in text.lower():
                hits.append(str(p.relative_to(ROOT)))
        self.assertEqual(hits, [], "files mention higgsfield (K11)")

    def test_no_cli_commands(self):
        hits = []
        for p in reference_files():
            for block in re.findall(r"```[a-z]*\n(.*?)```", p.read_text(encoding="utf-8"), re.S):
                if FENCE_CMD.search(block):
                    hits.append(p.name)
        self.assertEqual(hits, [], "references hold tripo CLI commands (the skill uses Studio only)")

    def test_line_caps(self):
        over = {p.name: n for p in reference_files()
                if (n := len(p.read_text(encoding="utf-8").splitlines())) > MAX_LINES}
        self.assertEqual(over, {}, f"references over {MAX_LINES} lines")

    def test_when_to_read_first(self):
        bad = []
        for p in reference_files():
            head = p.read_text(encoding="utf-8").splitlines()[:6]
            if not any("When to read this" in line for line in head):
                bad.append(p.name)
        self.assertEqual(bad, [], "references must open with 'When to read this'")

    def test_every_qa_code_has_tradeoff(self):
        tree = ast.parse(QA_PY.read_text(encoding="utf-8"))
        fix_options = next(ast.literal_eval(n.value) for n in tree.body
                           if isinstance(n, ast.Assign)
                           and any(getattr(t, "id", None) == "FIX_OPTIONS" for t in n.targets))
        severity = json.loads(THRESHOLDS.read_text())["qa"]["severity"]
        self.assertEqual(set(fix_options), set(severity), "qa.py and qa_thresholds.json disagree")
        rows = {}
        for line in (REFS / "fix-tradeoffs.md").read_text(encoding="utf-8").splitlines():
            m = re.match(r"\|\s*`?([A-Z][A-Z_]+)`?\s*\|", line)
            if m:
                rows[m.group(1)] = line
        missing = sorted(set(fix_options) - set(rows))
        self.assertEqual(missing, [], "QA codes without a row in fix-tradeoffs.md")
        unnamed = {c: [o for o in opts if o not in rows[c]] for c, opts in fix_options.items()}
        unnamed = {c: o for c, o in unnamed.items() if o}
        self.assertEqual(unnamed, {}, "a row does not name the fix_options qa.py reports")
        checklist = (REFS / "qa-checklist.md").read_text(encoding="utf-8")
        self.assertEqual([c for c in fix_options if c not in checklist], [],
                         "QA codes missing from qa-checklist.md")

    def test_back_copy_paint_is_not_offered_a_global_recolour(self):
        # T17 F5: recolour edits the whole texture (no region), so it cannot clean paint copied
        # onto one side; the free rung is geometry only and the paint needs a retexture
        tree = ast.parse(QA_PY.read_text(encoding="utf-8"))
        fix_options = next(ast.literal_eval(n.value) for n in tree.body
                           if isinstance(n, ast.Assign)
                           and any(getattr(t, "id", None) == "FIX_OPTIONS" for t in n.targets))
        self.assertNotIn("recolour", fix_options["BACK_COPY"])
        self.assertIn("tripo_retexture", fix_options["BACK_COPY"])
        row = next(ln for ln in (REFS / "fix-tradeoffs.md").read_text(encoding="utf-8").splitlines()
                   if ln.startswith("| `BACK_COPY`"))
        self.assertIn("none / partial", row)
        self.assertIn("no region", row)

    def test_fix_options_are_performed_by_a_script(self):
        # T17 F6: fix_options name only what a script does (a fixkit op, the export flag, or a
        # rung of the ladder routed through studio_plan / the engine table)
        tree = ast.parse(QA_PY.read_text(encoding="utf-8"))
        fix_options = next(ast.literal_eval(n.value) for n in tree.body
                           if isinstance(n, ast.Assign)
                           and any(getattr(t, "id", None) == "FIX_OPTIONS" for t in n.targets))
        ops_src = (SCRIPTS / "blender" / "fixkit" / "ops.py").read_text(encoding="utf-8")
        registry = re.search(r"OPS = \{fn.__name__: fn for fn in \((.*?)\)\}", ops_src, re.S).group(1)
        fixkit = set(re.findall(r"[a-z_]+", registry))
        export_src = (SCRIPTS / "blender" / "export.py").read_text(encoding="utf-8")
        exported = {"max_texture"} if '"--max-texture"' in export_src else set()
        ladder = {"engine_side", "tripo_retexture", "tripo_uv", "tripo_decimate", "tripo_rig", "tripo_regenerate"}
        # every tripo_ rung is a Studio step studio_plan can plan (names kept from qa.py)
        rung_kind = {"tripo_retexture": "texture", "tripo_regenerate": "smart_mesh",
                     "tripo_decimate": "retopo", "tripo_uv": "smart_uv", "tripo_rig": "rig"}
        for rung in sorted(r for r in ladder if r.startswith("tripo_")):
            self.assertIn(rung_kind[rung], studio_plan.KINDS, rung)
        unknown = {c: [o for o in opts if o not in fixkit | exported | ladder]
                   for c, opts in fix_options.items()}
        self.assertEqual({c: o for c, o in unknown.items() if o}, {})
        self.assertEqual(fix_options["TEXTURE_OVERSIZE"], ["max_texture"])
        # M7: the recommended paid rung for UV overlap is the Smart UV step, as fix-tradeoffs.md says
        self.assertEqual(fix_options["UV_OVERLAP"][0], "tripo_uv")

    def test_report_examples_use_calibrated_severity(self):
        # R6: the QA report examples show BACK_COPY at qa.py's calibrated severity
        # (info, tentative before the front is confirmed), never S1
        severity = json.loads(THRESHOLDS.read_text())["qa"]["severity"]["BACK_COPY"]
        examples = []
        for path in (ROOT / "SKILL.md", REFS / "qa-checklist.md"):
            rows = [ln for ln in path.read_text(encoding="utf-8").splitlines()
                    if ln.startswith("| ") and "arka yüzde ön kopyası" in ln]
            self.assertEqual(len(rows), 1, path)
            cell = rows[0].split("|")[3].strip()
            self.assertTrue(cell.startswith(severity), f"{path.name}: {cell!r}")
            self.assertIn("geçici", cell, path.name)
            examples.append(rows[0])
        self.assertEqual(examples[0], examples[1], "SKILL.md and qa-checklist.md differ")

    def test_every_preflight_code_documented(self):
        doc = re.search(r"Codes made here:(.*?)FAKE_FORMAT", PREFLIGHT_PY.read_text(), re.S)
        codes = set(re.findall(r"[A-Z][A-Z_]{3,}", doc.group(1))) | {"FAKE_FORMAT"}
        self.assertGreaterEqual(len(codes), 10)
        text = (REFS / "image-preflight.md").read_text(encoding="utf-8")
        self.assertEqual(sorted(c for c in codes if c not in text), [],
                         "preflight codes missing from image-preflight.md")

    def test_lesson_block_matches_parser(self):
        doc = ast.get_docstring(ast.parse(LESSONS_PY.read_text(encoding="utf-8")))
        block = re.search(r"^  ## L<n>: <title>\n(?:  - .*\n)+", doc + "\n", re.M).group(0)
        block = "\n".join(line[2:] for line in block.splitlines())
        self.assertIn("- source:", block)
        text = (REFS / "lessons-system.md").read_text(encoding="utf-8")
        self.assertIn(block, text, "lessons-system.md must copy the lessons.py block verbatim")


if __name__ == "__main__":
    unittest.main()
