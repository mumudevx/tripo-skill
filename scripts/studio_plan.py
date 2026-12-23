#!/usr/bin/env python3
"""Plan one paid (or free) step in Tripo Studio, the web app driven through chrome-live.

    studio_plan.py <step> [--chain <asset.json>]

<step> is a JSON file, '-' for stdin, or inline JSON starting with '{':

    {"kind": "smart_mesh", "label": "crate-smart_mesh-v01",
     "input": {"mode": "multiview", "views": ["front.png", "left.png", "back.png", "right.png"]},
     "params": {"topology": "quad", "budget_tris": 6000, "generations": 4}}

Optional "part": the part this step makes ("body", "head", "hair", ...); the re-roll cap counts
per part, so a modular character may hold one generation for each (modular-characters.md).

kind: image | image_edit | multiview_image | smart_mesh | hd_model | edit_mesh | retopo |
smart_uv | texture | texture_style | texture_edit | upscale | pbr | segment | fill_parts |
auto_fix | rig | animate_preset | text_to_motion | export |
element_extraction | cutout | canvas_lab (Agentic Canvas nodes, agentic-canvas.md).

The script never touches the browser. It checks the step against what Studio accepts and
against the skill's rules, turns it into the ordered list of UI settings the agent must set
and read back before the paid click (`settings`, exact Studio labels), prices it from
scripts/data/studio_prices.json and lists what to check afterwards.

Prints {"ok", "kind", "label", "paid", "estimate": {"credits", "source"}, "settings",
"after", "warnings", "errors"}. `estimate.credits` is null when the price is unknown
("tahmin yok"; never 0 for a paid step). The live price on the Studio button wins over the
table: read it and say so when they differ.
Exit 0 clean, 2 malformed step, 3 input file not found, 5 the step breaks a rule.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

PRICES = Path(__file__).resolve().parent / "data" / "studio_prices.json"

KINDS = ("image", "image_edit", "multiview_image", "smart_mesh", "hd_model", "edit_mesh",
         "retopo", "smart_uv", "texture", "texture_style", "texture_edit", "upscale", "pbr",
         "segment", "fill_parts", "auto_fix", "rig", "animate_preset", "text_to_motion", "export",
         "element_extraction", "cutout", "canvas_lab")
FREE = {"animate_preset", "export"}
GEN_KINDS = {"smart_mesh", "hd_model"}
IMAGE_KINDS = {"image", "image_edit", "multiview_image", "element_extraction", "cutout"}
INPUT_MODES = ("image", "multiview", "text")
SMART_MESH_MODELS = ("P2.0", "P1.0")
HD_MODELS = ("H3.5", "H3.1")
TEXTURE_RES = ("2K", "4K", "8K")
SKELETONS = ("Mixamo", "UE5 Mannequin", "Unity Humanoid", "ActorCore", "VRM 1.0", "Tripo")
EXPORT_FORMATS = ("GLB", "FBX", "OBJ", "STL", "3MF")
# Studio limits seen in the UI (2026-12-05) and in the tutorials
POLY_MIN = 500
SMART_MESH_MAX = {("P2.0", "quad"): 25000, ("P2.0", "triangle"): 50000, ("P1.0", "triangle"): 20000}
HD_POLY_MAX = 5_000_000
RIG_MAX_TRIS = 100_000          # Auto Rig refuses a person above about 100k triangles
QUAD_TO_TRIS = 1.85             # exported triangles per Studio "face" on quad output (measured 1.75-1.95)
PROMPT_MAX = 1000               # characters, Studio text box
LABEL_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*-[a-z_]+-v\d{2}$")


class StepError(Exception):
    pass


def prices() -> dict:
    return json.loads(PRICES.read_text(encoding="utf-8"))["steps"]


def _read_json(raw: str, what: str):
    if raw == "-":
        text = sys.stdin.read()
    elif raw.lstrip().startswith("{"):
        text = raw
    else:
        p = Path(raw)
        if not p.is_file():
            raise FileNotFoundError(f"{what} not found: {raw}")
        text = p.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except ValueError as e:
        raise StepError(f"{what} is not valid JSON: {e}")
    if not isinstance(data, dict):
        raise StepError(f"{what} must be a JSON object")
    return data


def _int(params, key, default=None):
    v = params.get(key, default)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int):
        raise StepError(f"params.{key} must be an integer")
    return v


def _bool(params, key, default):
    v = params.get(key, default)
    if not isinstance(v, bool):
        raise StepError(f"params.{key} must be true or false")
    return v


def _choice(params, key, allowed, default):
    v = params.get(key, default)
    if v not in allowed:
        raise StepError(f"params.{key} must be one of {', '.join(allowed)} (got {v!r})")
    return v


def quad_polycount_for(budget_tris: int) -> int:
    """Studio Polycount (quads) that lands near `budget_tris` exported triangles."""
    return max(POLY_MIN, int(round(budget_tris / QUAD_TO_TRIS / 100.0)) * 100)


def _input(step, errors, warnings, settings):
    inp = step.get("input") or {}
    if not isinstance(inp, dict):
        raise StepError("input must be an object")
    mode = inp.get("mode", "image")
    if mode not in INPUT_MODES:
        raise StepError(f"input.mode must be one of {', '.join(INPUT_MODES)}")
    if mode == "text":
        prompt = inp.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise StepError("input.prompt is required for mode text")
        if len(prompt) > PROMPT_MAX:
            errors.append(f"prompt is {len(prompt)} characters; the Studio box takes {PROMPT_MAX}")
        warnings.append("text input leaves every unnamed detail to the generator; an approved "
                        "reference image is the default route (prompting.md section 1)")
        settings.append("Input: pencil tab (text), paste the prompt")
        return mode
    if mode == "image":
        img = inp.get("image")
        if not isinstance(img, str) or not img:
            raise StepError("input.image is required for mode image")
        if not Path(img).is_file():
            raise FileNotFoundError(f"input image not found: {img}")
        settings.append(f"Input: image tab, upload {Path(img).name}")
        return mode
    views = inp.get("views")
    if not isinstance(views, list) or not 2 <= len(views) <= 4:
        raise StepError("input.views must list 2 to 4 images (front first)")
    for v in views:
        if v is not None and not Path(v).is_file():
            raise FileNotFoundError(f"view image not found: {v}")
    names = ["Front", "Left", "Back", "Right"]
    slots = ", ".join(f"{names[i]}={Path(v).name}" for i, v in enumerate(views) if v)
    settings.append(f"Input: multiview tab (cube icon); slots {slots}. Left slot = the side seen "
                    f"on the image's left when facing the front (check the slot icon). Fill the "
                    f"slots last to first (Back, Right, Left, Front): a filled slot drops its file "
                    f"input and shifts the others. Look at the four thumbnails before the click")
    if len([v for v in views if v]) == 2:
        warnings.append("two views: give front and back; three-quarter side views confuse the "
                        "slots, leave such slots empty (studio-ui.md section 5)")
    return mode


def _privacy(settings):
    settings.append("Privacy: Private (Smart Mesh starts at Sharing Only; members only)")


def plan_smart_mesh(step, p, settings, after, warnings, errors):
    mode = _input(step, errors, warnings, settings)
    model = _choice(p, "model", SMART_MESH_MODELS, "P2.0")
    topology = _choice(p, "topology", ("quad", "triangle"), "quad" if model == "P2.0" else "triangle")
    if model == "P1.0" and topology == "quad":
        errors.append("P1.0 makes triangles only")
    gens = _int(p, "generations", 4)
    if gens not in (1, 2, 4):
        errors.append("generations must be 1, 2 or 4 (Studio's Number of Generation)")
    budget = _int(p, "budget_tris")
    counts = p.get("polycounts")
    if counts is None:
        pc = _int(p, "polycount")
        if pc is None:
            if budget is None:
                raise StepError("give params.polycount, params.polycounts or params.budget_tris")
            pc = quad_polycount_for(budget) if topology == "quad" else max(POLY_MIN, budget)
        counts = [pc]
    if not isinstance(counts, list) or not counts or any(isinstance(c, bool) or not isinstance(c, int)
                                                         for c in counts):
        raise StepError("params.polycounts must be a list of integers")
    if len(counts) > 1 and len(counts) != gens:
        errors.append(f"{len(counts)} polycounts for {gens} generations")
    top = SMART_MESH_MAX.get((model, topology), 0)
    for c in counts:
        if c < POLY_MIN:
            warnings.append(f"polycount {c} is below Studio's minimum {POLY_MIN}; Studio silently raises it")
        if top and c > top:
            errors.append(f"polycount {c} is above the {model} {topology} maximum {top}")
    settings.append("Tab: Model -> Smart Mesh (Generate 3D may open on HD Model: switch)")
    settings.append(f"AI Model: {model}")
    settings.append(f"General Settings -> Topology: {topology.capitalize()} "
                    f"(it resets between models even though it says it saves: read it back)")
    if len(counts) > 1:
        settings.append("Customize Poly Counts: " + ", ".join(str(c) for c in counts))
    else:
        settings.append(f"Polycount: {counts[0]} (Use Same Polygon Count)")
    settings.append(f"Number of Generation: {gens} (same price for 1, 2 or 4)")
    _privacy(settings)
    tris = [round(c * QUAD_TO_TRIS) if topology == "quad" else c for c in counts]
    if budget is not None and topology == "quad" and min(tris) > budget * 1.1:
        warnings.append(f"quad polycount {min(counts)} gives about {min(tris)} triangles against a "
                        f"budget of {budget}; Studio counts quads, the engine counts triangles")
    after.append("compare every generation in Wireframe from front, side, back and top; keep the "
                 "one whose silhouette matches the reference, not the one the page opened")
    after.append(f"expected triangles after export: about {', '.join(str(t) for t in tris)} "
                 f"(measure with glbstat.py; Studio's Faces counter shows quads)")
    after.append("a local hole or broken part: edit_mesh (Retry Selection) before any texture; "
                 "a wrong overall shape: fix the image, not a re-roll")
    if mode == "multiview":
        after.append("check the back and sides against the back view; a mismatch means the views "
                     "disagreed, not that the model failed")
    return "smart_mesh", None


def plan_hd(step, p, settings, after, warnings, errors):
    _input(step, errors, warnings, settings)
    model = _choice(p, "model", HD_MODELS, "H3.5")
    parts = _bool(p, "generate_in_parts", False)
    ultra = _bool(p, "ultra_mesh", False)
    pc = _int(p, "polycount", 200000 if ultra else 100000)
    texture = _bool(p, "texture", True)
    res = _choice(p, "texture_quality", TEXTURE_RES, "2K")
    pbr = _bool(p, "pbr", False)
    delight = _bool(p, "remove_lighting", False)
    if not POLY_MIN <= pc <= HD_POLY_MAX:
        errors.append(f"polycount must be {POLY_MIN}..{HD_POLY_MAX}")
    if parts and model == "H3.5":
        warnings.append("Generate in Parts was documented on H3.1; check that H3.5 offers it")
    if parts and pc < 10000:
        warnings.append("Generate in Parts will not go below 10000 triangles")
    if res == "8K":
        warnings.append("8K is a source for repainting, never a game texture; export at 2K or 1K")
    settings.append("Tab: Model -> HD Model")
    settings.append(f"AI Model: {model}")
    settings.append("General Settings -> Geometry & Texture:")
    settings.append(f"  Ultra Mesh Quality: {'on' if ultra else 'off'}")
    settings.append(f"  Polycount: {pc} (triangles; HD is triangles only)")
    settings.append(f"  Texture: {'on' if texture else 'off'}" +
                    (f", Texture Quality {res}, Remove Lighting {'on' if delight else 'off'}, "
                     f"PBR {'on' if pbr else 'off'}" if texture else ""))
    settings.append(f"Generate in Parts: {'on, Simple' if parts else 'off'} (members only)")
    settings.append("8K Texture toggle (members only, outside the popover): off unless asked; "
                    "it starts ON")
    _privacy(settings)
    after.append("HD output is far above a game budget: plan retopo to the budget next (it keeps "
                 "textures, PBR and pieces, and bakes the detail into the normal map)")
    if parts:
        after.append("parts arrive as tripo_part_N, not one per listed part; fill gaps with "
                     "segment -> fill_parts (AI Completion) before texture")
    return "hd_model", model


def plan_retopo(step, p, settings, after, warnings, errors):
    topology = _choice(p, "topology", ("quad", "triangle"), "triangle")
    budget = _int(p, "budget_tris")
    pc = _int(p, "polycount")
    if pc is None:
        if budget is None:
            raise StepError("give params.polycount or params.budget_tris")
        pc = quad_polycount_for(budget) if topology == "quad" else budget
    if pc < POLY_MIN:
        warnings.append(f"polycount {pc} is below {POLY_MIN}; Studio raises it")
    settings.append("Left bar: Retopology")
    settings.append(f"Topology: {topology.capitalize()}, Smart Mesh on, Polygon Count {pc}")
    settings.append("Export the full-detail version first if it may be needed; History restores it")
    after.append("Retopo changes this same model; re-check thin parts (leaves, rails, straps) and "
                 "hard edges for long thin triangles")
    after.append("UVs change: any texture made before Retopo on a Smart Mesh model must be "
                 "regenerated (HD textures and PBR are carried over)")
    return "retopo", None


def plan_texture(step, p, settings, after, warnings, errors):
    res = _choice(p, "resolution", TEXTURE_RES, "2K")
    delight = p.get("remove_lighting")
    if not isinstance(delight, bool):
        raise StepError("params.remove_lighting must be set explicitly (true or false); it sticks "
                        "between models, so it is always a decision (generation-planning.md 6)")
    prompt = p.get("prompt")
    settings.append("Left bar: Texture (it should load the model's reference image; if not, use "
                    "the same reference)")
    settings.append(f"Texture Resolution: {res} (it can jump back to 8K after a reload: read it back)")
    settings.append(f"Remove Lighting: {'on' if delight else 'off'} (sticks across models)")
    if prompt:
        if not isinstance(prompt, str) or len(prompt) > PROMPT_MAX:
            raise StepError("params.prompt must be a string of at most 1000 characters")
        settings.append("Style: none; pencil tab at the top, paste the texture prompt "
                        "(describe the whole object with every colour)")
    if res == "8K":
        warnings.append("8K is only a repaint source; ship 2K or 1K (chosen at export)")
    after.append("look at the texture from all sides, and from above and below: hidden faces "
                 "(interiors, undersides, lids) come out least resolved")
    after.append("a person loses its applied animations when retextured: re-apply them (free)")
    return "texture", res


def plan_simple(kind):
    def _plan(step, p, settings, after, warnings, errors):
        text = {
            "image": ["Left bar: Image (Generate Image)", "Paste the image prompt "
                      "(prompting.md); aspect 1:1 or 3:4; 4 images; pick one with the whole object, "
                      "a plain background and no second copy of the subject"],
            "image_edit": ["Click the image -> Edit Image", "Image-edit model: Nano Banana Pro or "
                           "GPT Image 2.5", "Prompt one change at a time (background, lighting, "
                           "remove a floating piece)"],
            "multiview_image": ["Model panel: Generate Multi-View (or Image -> Multi-view "
                                "Generation)", "Check every view for the same height, proportions, "
                                "part count and colours before generating a model"],
            "edit_mesh": ["Bottom bar under the model: Edit Mesh", "Drag the yellow box handles "
                          "round the broken area with some healthy surface around it", "Retry Selection"],
            "smart_uv": ["Left bar: Smart UV -> Unwrap UV", "Up to three more layouts are free "
                         "retries; prefer the highest Utilization with whole panels as islands", "Save"],
            "texture_style": ["Left bar: Texture -> Create Your Own Texture Style: pick the style",
                              "Check the resolution, Generate Texture", "Export as <id>_<style>"],
            "texture_edit": ["Left bar: Texture -> Edit", "Turn the view to face the area (the "
                             "edit paints only the visible side)", "Describe the repaint, "
                             "Generate Preview, then Save"],
            "upscale": ["Left bar: Texture -> Upscale"],
            "pbr": ["Left bar: Texture -> PBR -> Generate PBR"],
            "segment": ["Left bar: Segment", "Level: Balance first (Detail / Balance / Simple)",
                        "Merge over-split pieces: Ctrl+click, Merge, Save"],
            "fill_parts": ["Left bar: Segment -> Part completion / Fill Parts",
                           "AI Completion -> Part Completion (saves by itself)"],
            "auto_fix": ["3D Print panel -> Auto Fix (holes and non-manifold edges; once per model)"],
            "text_to_motion": ["Left bar: Rig -> Animate -> Text to Motion", "One ground motion per "
                               "prompt; mid-air motions often come out standing; up to 10 s"],
            "element_extraction": ["Canvas node: Element Extraction, Manual", "One line per part: "
                                   "what it includes, what it excludes, where it is closed; hair "
                                   "is a wig with an empty face opening, never a closed shell",
                                   "Look at every part image before the first mesh"],
            "cutout": ["Canvas node: Cutout, one crop per object of one sheet image", "Check that "
                       "every crop holds its whole object"],
            "canvas_lab": ["Do not run this: both assemblies were unusable. Export the parts and use "
                           "assemble_parts.py. Only on the user's explicit wish:",
                           "Canvas node: Generative Node (AI 3D Lab)", "Connect every textured "
                           "part, the full-body guide mesh and the original image", "Say: each "
                           "part keeps its own mesh, material and name; leave the guide out",
                           "The button shows no price: read the balance before and after"],
        }[kind]
        settings.extend(text)
        if kind == "edit_mesh":
            after.append("check the seam round the repaired box for gaps, intersections and a "
                         "changed silhouette; do this before texture")
        if kind == "segment":
            after.append("pieces are named tripo_part_N; list them with glbstat and check them on "
                         "a render before setting pivots")
        if kind == "texture_edit":
            after.append("check neighbouring surfaces for colour spill")
        return kind, None
    return _plan


def plan_rig(step, p, settings, after, warnings, errors):
    body = _choice(p, "body", ("Humanoid", "Other"), "Humanoid")
    skel = _choice(p, "skeleton", SKELETONS, "Mixamo")
    tris = _int(p, "tris")
    if tris is not None and tris > RIG_MAX_TRIS:
        errors.append(f"{tris} triangles: Auto Rig refuses above about {RIG_MAX_TRIS}; retopo first")
    settings.append("Left bar: Rig")
    settings.append(f"Type: {body}; skeleton preset: {skel}")
    settings.append("Auto Rig")
    after.append("check pelvis at the hips, hand and foot joints inside the mesh, finger joints")
    after.append("export, then godot_place.py rig_accept and the head-weight check before animations (rigging.md)")
    return "rig", None


def plan_animate(step, p, settings, after, warnings, errors):
    names = p.get("animations")
    if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
        raise StepError("params.animations must list preset names")
    settings.append("Left bar: Rig -> Animate; filter All")
    settings.append("Apply one at a time and wait for Retargeting to finish before the next: "
                    + ", ".join(names))
    after.append("Tripo may rename clips (defeat_02 -> defeat_03); match by the closest name")
    return "animate_preset", None


def plan_export(step, p, settings, after, warnings, errors):
    fmt = _choice(p, "format", EXPORT_FORMATS, "GLB")
    res = _choice(p, "texture", ("1K", "2K", "4K", "8K"), "2K")
    rigged = _bool(p, "rigged", False)
    pack_uv = _bool(p, "pack_uv", False)
    settings.append(f"Export: {fmt}, texture {res}, file name = the label")
    if rigged:
        settings.append("Export Skeleton: on (it is on by default: read it, do not click it)")
        settings.append("Number of Animations: Select All (it starts at 0 = no animations)")
        settings.append("Animation stay in Place: on (default on: read it)")
    settings.append(f"Pack UV (only shown for split models): {'on' if pack_uv else 'off'}")
    if res in ("4K", "8K"):
        warnings.append(f"{res} in the game costs memory for no visible gain on most assets")
    after.append("find the file in ~/Downloads (a re-download may be saved as name (1).glb: take "
                 "the newest), move it to raw/<label>/ and make it read-only")
    after.append("glbstat.py: triangles, materials, textures, Y-up, armature root; the 2K "
                 "browser-converted GLB and the server-converted 1K GLB can differ (studio-ui.md 7)")
    return "export", None


PLANNERS = {
    "smart_mesh": plan_smart_mesh, "hd_model": plan_hd, "retopo": plan_retopo,
    "texture": plan_texture, "rig": plan_rig, "animate_preset": plan_animate,
    "export": plan_export,
}
for _k in ("image", "image_edit", "multiview_image", "edit_mesh", "smart_uv", "texture_style",
           "texture_edit", "upscale", "pbr", "segment", "fill_parts", "auto_fix", "text_to_motion",
           "element_extraction", "cutout", "canvas_lab"):
    PLANNERS[_k] = plan_simple(_k)


def estimate(kind: str, variant):
    table = prices()
    row = table.get(kind)
    if isinstance(row, dict) and "credits" not in row:
        row = row.get(variant) if variant else None
    if not row:
        return {"credits": None, "source": "not in the price table"}
    return {"credits": row["credits"], "source": row["source"]}


def chain_rules(kind: str, step: dict, chain: list, warnings: list, errors: list):
    done = [e for e in chain if e.get("status") == "done"]
    kinds = [e.get("kind") for e in done]
    # "generate" = a raw model the user supplied (asset_state.py); it counts as a model, not a re-roll
    gens = [k for k in kinds if k in GEN_KINDS or k == "generate"]
    if kind not in GEN_KINDS | IMAGE_KINDS and not gens:
        warnings.append("no finished generation in the chain; this step needs a model in Studio")
    # A modular asset has one generation per part: the cap counts attempts at the same part.
    part = step.get("part")
    regens = sum(1 for e in chain if e.get("kind") in GEN_KINDS and e.get("part") == part) \
        if kind in GEN_KINDS else 0
    if regens >= 3:
        errors.append(f"re-roll cap: {'part ' + repr(part) if part else 'an asset'} gets at most "
                      "2 regenerations; fix the image instead")
    last = {k: i for i, k in enumerate(kinds)}
    if kind == "texture" and "retopo" in last and last.get("texture", -1) < last["retopo"] \
            and "texture" in last:
        warnings.append("a texture made before retopo: this new texture replaces it (UVs changed)")
    if kind in ("animate_preset", "text_to_motion") and "rig" not in kinds:
        errors.append("animations need a finished rig step first")
    if kind == "rig" and "hd_model" in kinds and "retopo" not in kinds[kinds.index("hd_model"):]:
        errors.append("an HD model must be retopologised to the budget before Auto Rig")
    if kind == "texture" and "rig" in kinds:
        warnings.append("retexturing a rigged person drops its applied animations; re-apply them")
    if kind == "edit_mesh" and "texture" in kinds:
        warnings.append("Edit Mesh after texture: the texture must be made again")


def check(step: dict, chain=None) -> dict:
    kind = step.get("kind")
    if kind not in KINDS:
        raise StepError(f"kind must be one of {', '.join(KINDS)} (got {kind!r})")
    label = step.get("label")
    if not isinstance(label, str) or not label:
        raise StepError("label is required (<asset>-<kind>-vNN)")
    errors, warnings, settings, after = [], [], [], []
    if not LABEL_RE.match(label):
        errors.append(f"label {label!r} must look like <asset>-<kind>-vNN")
    p = step.get("params") or {}
    if not isinstance(p, dict):
        raise StepError("params must be an object")
    est_kind, variant = PLANNERS[kind](step, p, settings, after, warnings, errors)
    if chain is not None:
        chain_rules(kind, step, chain, warnings, errors)
    paid = kind not in FREE
    est = estimate(est_kind, variant) if paid else {"credits": 0, "source": "free"}
    if paid:
        settings.append("Read the credit number on the button and the balance in the header "
                        "before the click; read the balance again when the step has finished")
    return {"ok": not errors, "kind": kind, "label": label, "paid": paid, "estimate": est,
            "settings": settings, "after": after, "warnings": warnings, "errors": errors}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step")
    ap.add_argument("--chain", help="assets/<id>.json; its chain is checked against the step")
    a = ap.parse_args(argv)
    try:
        step = _read_json(a.step, "step")
        chain = None
        if a.chain:
            chain = _read_json(a.chain, "asset file").get("chain") or []
        result = check(step, chain)
    except FileNotFoundError as e:
        common.fail(common.EXIT_NOT_FOUND, str(e))
    except StepError as e:
        common.fail(common.EXIT_USAGE, str(e))
    common.emit(result)
    return common.EXIT_CHECK if result["errors"] else common.EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
