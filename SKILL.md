---
name: tripo-game-assets
description: Turns Godot placeholders into game-ready 3D assets by driving the Tripo Studio web app (studio.tripo3d.ai) through chrome-live. Use when the user wants to convert a Godot placeholder into a 3D model ("placeholder'ı modele çevir"), generate a game asset, character or prop with Tripo, check or fix a GLB/FBX that came from Tripo ("bu GLB'yi kontrol et"), rig or animate a model for Godot, or asks about Tripo credits, balance or spending. Writes and reviews reference images and prompts before any credit is spent, plans each paid Studio step (route, polycount, texture, settings to read back) with its price, approves credits by the project's rule, measures and renders every export in headless Blender, offers free Blender fixes against paid Studio fixes, places the approved model in the Godot scene with a diff, and records project lessons. Never uses the Tripo API, MCP or CLI. Also invoked as /tripo-game-assets.
---

# tripo-game-assets

Placeholder in a Godot scene -> reference image and prompt -> one paid Tripo Studio step at a time (chrome-live) -> export -> Blender QA and fixes -> rig (characters) -> placement in Godot -> lessons.

**Paths.** `scripts/` and `references/` live in this skill's folder, `~/.claude/skills/tripo-game-assets/`. Call scripts by that absolute path. `<project>` = the Godot root (folder with `project.godot`); project data lives in `<project>/.claude/tripo/` (`profile.json`, `lessons.md`, `ledger.jsonl`, `assets/<id>.json`). Every script prints one JSON line; exit `0` ok, `2` usage, `3` input not found (the message names it), `4` internal error, `5` check failed or refused. Blender scripts run through `bl.py` (`python3 scripts/bl.py qa.py -- <args>`), which fails loudly and never leaves a stale result.

**Language.** Skill files, scripts, prompts and lessons are English. Everything shown to the user is Turkish (B13).

**Tripo only through the web page.** Studio is driven with chrome-live (`studio-ui.md`). Never the Tripo API, the Tripo MCP or tripo-cli. Paid work happens in the 3D Workspace, one deliberate click per step; the Agentic Canvas is the exception for free reference images, prop sets and swappable parts (`agentic-canvas.md` 1).

## 1. Session start (every time the skill is invoked)

1. Load `<project>/.claude/tripo/profile.json` (missing -> phase 1). Read both lesson files: `<project>/.claude/tripo/lessons.md` and `lessons/general.md` in this skill. A lesson with `status: needs_reverify` is a warning, not a rule. On conflict the project lesson wins.
2. Credit mode from `profile.json` `credits` (section 3): `per_step` (default), `per_task` or `standing` with `cap_per_task`.
3. Only when this session will use Studio (a paid or Studio step is planned): read the `chrome-live` skill, open your own background tab on `https://studio.tripo3d.ai/workspace/generate`, run `scripts/studio/state.js` (`evaluate_script` with `sourcePath`). `balance: null` -> the browser is signed out: ask the user to sign in, free work goes on. Keep the balance for the plan lines. QA-only work (a GLB the user hands over) needs no browser.
4. Resume: if the user names an asset with a state file, `asset_state.py get <project> <id>` and continue from its `phase`. Exit 5 with `"migrate": true` -> say the file is from an older schema and ask before migrating; `"migrate": false` -> newer than this skill, stop and say so. Never guess. A chain entry `running` -> open its model URL (`task_id`) in Studio and read the result before anything else; never start it again.

## 2. Phases (spec 9)

| # | phase (`phase` in state) | scripts and tools | read | ask the user |
|---|---|---|---|---|
| 1 | profile setup (when missing) | `profile.py detect`, then `profile.py init --answers` | `profile-schema.md` | only the keys in `unknown` (and the credit mode) |
| 2 | placeholder (`brief`) | `godot_place.py aabb`, `asset_state.py new` | `godot.md` 1-2 | nothing |
| 3 | reference (`preflight`) | prompt writing; `preflight_ref.py` (pixel work in `preflight_img.py`) + agent eye | `prompting.md`, `image-preflight.md` | if problems: fix the image or "yine de gönder" |
| 4 | plan + generate (`plan`, `generate`) | `studio_plan.py`, then Studio via chrome-live (`state.js`, `open_settings.js`); `asset_state.py ledger` | `generation-planning.md`, `studio-ui.md`; characters: `modular-characters.md`; canvas: `agentic-canvas.md` | one piece or parts (K7, both prices); credits by the credit mode |
| 5 | export + measure + render + QA (`qa`) | Studio Export, `glbstat.py`, `bl.py qa.py`, `bl.py render_sheet.py` | `studio-ui.md` 7, `qa-checklist.md` | nothing (front axis = one line inside the report) |
| 6 | report, options, apply (`fix`) | `bl.py apply_recipe.py`, `bl.py normalize.py`, `bl.py export.py`; paid options via `studio_plan.py` | `fix-tradeoffs.md` | one batched question ("1A, 2B, 3 geç") |
| 7 | rig + animation (`rig`, characters) | `studio_plan.py` (`rig`, `animate_preset`, `text_to_motion`, `export`), `godot_place.py rig_accept` | `rigging.md` | animation: Tripo presets / Text to Motion or Godot BoneMap, which clips (K9, B16) |
| 8 | Godot placement (`place`) | `bl.py export.py`, `godot_place.py plan` -> `apply --expect`, `log_asset.py` | `godot.md` | placement approval, shown as a diff (K6) |
| 9 | lessons (`lessons` -> `done`) | `lessons.py add` (also earlier, whenever a lesson is learned), `lessons.py candidates`, `lessons.py promote --approved` | `lessons-system.md` | one message with general-promotion candidates |

Order rule: **Studio first, then local.** Every Studio geometry and texture step (Edit Mesh, Retopology, Smart UV, Texture, PBR) finishes before any Blender fix; the exported file stays frozen in `raw/<label>/`. Rig is the last Studio step (B18): after rig only materials and names change. A locally edited model goes back to Studio only through `Upload 3D Model` (new UVs and scale): warn when a Blender choice forces that.

Checking a GLB/FBX the user hands over (no placeholder): phases 5 and 6 on that file; the budget comes from `profile.json` `budgets[class]` inside a project, else ask for the class once.

Placeholder **and** a raw result the user already has (made outside this session, e.g. by hand in Studio): phases 1-2 as usual; phase 3 runs **report-only** (findings go into `decisions` and become QA expectations). Phase 4 is replaced by freezing the file: copy it unchanged to `raw/<label>/` (label `<id>-generate-vNN`), make it read-only, and append the chain entry `{"label", "kind": "generate", "source": "user-supplied", "file": "raw/<label>/<name>", "task_id": null, "model": null}` (`status` `done`, `credits` 0). Fill `task_id` (the Studio model uuid) or `model` only when the user states them; **never infer** them from a node or file name. No ledger row. Then phases 5-9.

### Phase notes

- **1 Profile.** `profile.py detect <project>` proposes what it can read (engine, binary, platforms, art source, asset_log format, placement mode, check commands). Ask only for `unknown` in one message, plus the credit mode when the user has not set one (default `per_step`), then `profile.py init <project> --answers '<json>'`; `init` creates `<art_source>/.gdignore` itself (never by hand). The art source is never the project root. Exit 5 with `conflicts` = that folder already holds files Godot uses: propose another folder, or show the conflicts and ask; only after a yes re-run with `--confirm-gdignore` (also on `asset_state.py new`). Never re-ask what the profile answers. The shared style sentence for every prompt goes into `art_style` (`prompting.md` 1).
- **2 Placeholder.** `godot_place.py aabb <project> <res://scene.tscn> <node>` -> `size`, `bottom_center`, `yaw_deg` and `normalize_target_size`. `asset_state.py new <project> <id> --class <budget class> --placeholder-scene <scene> --placeholder-node <node> --brief '<json>' --ref <img>`. Class from the AABB and role: handheld -> `weapon_held` or `small_prop`, furniture and big props -> `large_prop`, scenery -> `env_piece`, vehicles -> `vehicle`, rigged character -> `npc` or `hero` (at most two heroes per game); ask only when two classes fit. `--ref` copies each image into `<asset folder>/refs/`; never copy by hand.
- **Asset folder.** `<art_source>/<kind>/<id>/` with `refs/`, `raw/<label>/` (frozen exports), `work/vNN.blend`, `fixes/<id>.recipe.json`, `qa/raw/` + `qa/vNN/`, `export/`. The QA folder is named after the model checked: `qa/raw/` for the raw export, `qa/vNN/` for `work/vNN`. kind = `--kind` > `brief.kind` > class; pass the same kind to `log_asset.py --kind`.
- **3 Reference.** No image yet: write the prompt by `prompting.md` (subject, parts and materials, the profile's style sentence, staging, exclusions) for the user's image tool, or plan Studio's Image tool as a paid step. Then `preflight_ref.py <images...>` (exit 5 = a `fail`) and the agent-eye list on every view. One Turkish line per problem with a ready English fix prompt. A "yine de gönder" goes into `decisions`.
- **4 Plan and generate.** One step as JSON -> `studio_plan.py '<step>' --chain <project>/.claude/tripo/assets/<id>.json`. Show 2-4 Turkish lines: route and model, input, polycount and the triangles it should give, texture, estimate (`estimate.credits`, or "tahmin yok"), balance. Append the chain entry (`status: planned`) and the ledger row. Then in Studio: set every line of `settings`, read them back with `state.js` / `open_settings.js`, read the price on the button (a higher price than planned -> stop and ask), click once, mark the entry `running` with the model uuid as soon as the URL shows it, wait inside one script, read the balance again. `asset_state.py update <project> <id> --chain-update <label>=<json>` with `task_id`, `credits` (balance before - after) and `status`, plus a second ledger row with the real `consumed`. With 2 or 4 generations look at every result (wireframe, all sides) and record which one was kept.
- **5 Export and QA.** Export per `studio_plan.py` `export` (GLB, 2K or 1K; rigged: skeleton on, all animations). Move the newest download to `raw/<label>/<label>.glb`, read-only. `glbstat.py` (triangles vs plan, up axis, root, skins). `qa.py`: `--budget` from `profile.json` `budgets[class]`; `--front` from the confirmed front with `--front-confirmed` (until confirmed, propose one and leave the flag off: `BACK_COPY` is then `tentative` and info). `--symmetric x` only once left/right lies on world X. `render_sheet.py`: same `--front`, `--game-cam` from `game_camera`. Save `qa.json`, `sheet.png` and `report.md` under the model's QA folder; look at the sheet yourself before reporting.
- **6 Fix.** Free fixes are prepared as a recipe preview without asking; applying them and every paid option wait for the one batched answer. Local flaws are fixed in Studio before texture when possible (Edit Mesh), otherwise by recipes replayed from the raw model (`apply_recipe.py`, ops in `fixkit/ops.py`, normals kept by `fixkit/normals.py`), never one-off scripts. QA again after every fix, before/after side by side.
- **7 Rig.** Joined or assembled characters: `bl.py rig_humanoid.py` in Blender with simple clips, 0 credits (`rigging.md` 4a). Studio Auto Rig (20) for fingers or acted motion: only on the final mesh (retopologised to the budget; Auto Rig refuses above ~100k triangles). `studio_plan.py` `rig` with `pinned.rig_skeleton` (Mixamo), then export, `godot_place.py rig_accept <project> <glb>` and the head-weight check (`rigging.md` 6) before any animation. Ask the animation question once (K9). Presets: one at a time, wait for Retargeting. A new texture drops applied animations.
- **Lessons, when learned (spec 17).** A project lesson is written the moment it is learned: after a paid step's real numbers (triangles vs polycount, credits vs button price), after each QA/fix decision, after any user correction, after a Studio control behaved differently from `studio-ui.md`, after a placement plan teaches something. `lessons.py add --project ...` without asking; `--cli studio-YYYY-MM --model <P2.0|H3.5|...>`, or `any` when not version-bound. A task that stops early keeps its lessons. General promotion waits for the end-of-task message and explicit approval (K4).
- **8 Placement.**
  - Normalize before export (and, for characters, before rig when the model went through Blender). With a recipe, its first step is the `normalize` op (`target_size`, `yaw`, `pivot`, `name`), then `bl.py export.py -- work/vNN.blend --out-model export/<id>.glb` (add `--max-texture 1024` when `TEXTURE_OVERSIZE` was answered with A). Without one: `bl.py normalize.py -- <raw glb> --out-model export/<id>.glb --yaw <deg> --target-size <normalize_target_size> --pivot bottom_center --name <id>`.
  - The target size is always `normalize_target_size` (from `aabb` or the plan's `before_after`), written `X,Y,Z`, **never the raw Godot `size`** (Blender is Z up). Tripo's scale is arbitrary: never trust it.
  - Always `godot_place.py plan <project> <asset.json> export/<id>.glb` first. Show `scene_diff` (or, in `generator_script` mode, your own diff of the generator file from `generator_hint`), the `before_after` table and its warnings; `copy_to_exists: true` -> say "var olan dosyanın üzerine yazılacak", or pass `--copy-to` elsewhere. Ask once. Exit 2 on a naming pattern it cannot fill -> pass `--copy-to <res path>` to both `plan` and `apply`.
  - After approval: `godot_place.py apply <project> <asset.json> export/<id>.glb --expect <plan_sha256>` with the `plan_sha256` the user saw (`--expect` is required). Exit 5 = refused or a check failed: show `step`, `tail`, `written`; nothing rolls back.
  - Then `log_asset.py <project> <asset.json> --glb export/<id>.glb --kind <kind> --tool-version studio-YYYY-MM`; `create_needed: true` -> ask once, then `--create`. A re-run adds no second row.

## 3. Approval rules (spec 18, K5, K14)

- Free, reversible work is done without asking: writing prompts, image review, opening Studio panels and reading them, measuring, rendering, preparing a Blender fix as a preview, exporting (free).
- Ask only for: credits (by the credit mode below), a scene change, a global lesson, two truly equal options, applying a Blender fix (inside the batched question).
- **Credit modes** (`profile.json` `credits.approval`):
  - `per_step` (default): before every paid click one Turkish line: step, key settings, the button's price, balance, label. Click only after a yes.
  - `per_task`: one approval for the asset's whole plan with the total; ask again for any step outside that plan, or when the spend would pass the approved total.
  - `standing`: the user said once that Studio may be used without asking (record the sentence and date in a project lesson; change the profile with `profile.py init --answers '{"credits": ...}' --force`). No question per step; stop and ask when the task's spend would pass `cap_per_task`. Report the spend after each step.
- A "no" is final for that step: do not retry it, record it in `decisions`, offer the free alternative.
- Multi-part objects: ask "tek parça mı, parçalı mı?" once with both prices (K7). Parts come from Tripo, from splitting one model, or from one approved picture (head from the full body, canvas extraction), never from independently made images (K16). Three strategies: one piece (110) for what should be one object; head + body joined in Blender (220) for humanoids; canvas parts always assembled in Blender, never by the canvas itself; a garment only when it changes in the game or for a close-up hero (part table: `modular-characters.md` 2).
- Every rig: ask the animation question once (K9). Every placement: diff first (K6). Never write a general lesson without approval (K4). Never re-ask what `profile.json` answers.

## 4. Report format (K10)

- On screen: 2-3 Turkish lines, one table, one batched question. Details go to `qa/vNN/report.md` (`qa/raw/report.md` for the raw model).
- The **first line of the first QA report confirms the front axis**, suggested from a feature ("Kapı bu tarafta, ön -Y mi?"). Record the answer in `decisions` and pass `--front <axis> --front-confirmed` from then on.
- When that answer sets or changes the front, the batched answer does **not** approve side-specific rows (`BACK_COPY`, any `flatten_region`/`delete_region`/`mirror_half`/`clone_part` box): re-run QA with `--front-confirmed`, re-preview those rows and show them again. Side-independent rows go ahead.
- Table: `# | sorun | ciddiyet | A (Blender, 0 kredi) | B (Tripo Studio, kredi) | öneri`, most severe first; `info` rows only when they matter. One question for all rows, answered like "1A, 2B, 3 geç".

```
Ham model 17.430 üçgen (bütçe 15.000), arka yüzde ön detay kopyası olabilir. Kapı bu tarafta, ön -Y mi?
| # | sorun | ciddiyet | A | B | öneri |
| 1 | bütçe aşımı 1,16x | S1 | - | Retopology 35 | B |
| 2 | arka yüzde ön kopyası | info (ön onaylanana kadar geçici) | flatten_region (geometri düzelir, boya kalır) | yeniden doku 10 | B |
| 3 | alt yüzde delik | S1 | fill_holes | Edit Mesh (bölgesel) | A |
Hangileri? (ör. "1A, 2B, 3 geç")
```

## 5. State

- Update `assets/<id>.json` after every phase (`asset_state.py update <project> <id> --phase <phase> [--set ...] [--append ...] [--chain-update ...]`): chain entries (with the Studio model uuid as `task_id`), QA summaries, recipe path, every user decision.
- A cut-off session resumes from `asset_state.py get`: read `phase`, `chain`, `decisions`; never redo a paid step that is `done` or `running`.
- Every paid step is in `ledger.jsonl` (planned, then real from the balance difference). `asset_state.py ledger <project> [--asset <id>]` gives the totals; the Studio header gives the account balance.
- Never edit the state files by hand; only through `profile.py` and `asset_state.py`.
- Orchestrator contract (spec 8.2): the brief lives in `assets/<id>.json`; outputs are the placed GLB path, the `.blend`, `provenance.json`, the QA summary and the scene diff.

## 6. Hard rules

1. Plan every paid step with `studio_plan.py` (`ok: true`); set every listed setting and **read it back** before the click (the polycount from the slider after reopening the popover, never from the box; Topology resets, the HD popover and Texture Resolution stick, 8K starts on: `studio-ui.md` 4).
2. One paid click per `evaluate_script` call, after reading the balance and the button's price; read the balance again after the step. A price above the approved one, or a balance drop larger than the price, stops the work until the user answers.
3. One Studio tab of your own; never act in a tab the user or another session opened. Never click Upgrade, top-up, plan, Lucky Draw, deal, Delete, Publish or Share. Set Privacy to Private before generating (members); on the free plan say once that models are public and not for commercial use.
4. Name every step `<asset>-<kind>-vNN` (bump `vNN` for every new paid attempt) and every export file after its label.
5. Exports go to `<art_source>/<kind>/<id>/raw/<label>/`, read-only; take the newest download by time, never by name alone (`name (1).glb`).
6. Re-roll cap: 2 regenerations per asset (B11). A local flaw is Edit Mesh, not a re-roll; a defect from the image means fixing the image first.
7. Front axis: confirmed in the first QA report line; never apply a side-specific fix before that, nor one previewed on a front the answer changed.
8. Remove Lighting is one decision per project (a project lesson), the same for every asset in a scene; `studio_plan.py` refuses a texture step without it.
9. Ship 2K or 1K textures; 4K/8K only as repaint sources or when the profile says so.
10. Normals are never recomputed globally (B7). Direction, scale and pivot are set locally, never in Studio.
11. Failures:

| symptom | action |
|---|---|
| insufficient credits | stop, tell the balance and the price; never top up |
| a job seems stuck | wait inside one script (up to ~5 min per call), then reload the model URL once and read Assets; never click Generate again |
| a failed generation | report it; a new attempt is a new paid step (re-roll cap) |
| signed out, captcha, unknown dialog | stop paid work, tell the user what the page shows |
| chrome-live hangs | one `list_pages`; still dead: stop paid work, report; free work goes on |

## 7. Script map

| script | use |
|---|---|
| `studio_plan.py` | check, price and list the UI settings of one Studio step; uses `scripts/data/studio_prices.json` |
| `studio/state.js` | chrome-live helper: balance, model id, tab, button price, switches, privacy, panel text (read-only) |
| `studio/open_settings.js` | chrome-live helper: open the settings popover, read toggles, choices and polycount, close it |
| `studio/canvas_wait.js`, `studio/canvas_nodes.js`, `studio/canvas_images.js` | Agentic Canvas helpers: wait for the Agent, read node settings and prices, full-size image URLs (read-only) |
| `profile.py` | `detect`, `init` (budgets from `scripts/data/budgets.json`) |
| `asset_state.py` | `new`, `get`, `update`, `ledger` |
| `preflight_ref.py` | reference image checks; drives `blender/preflight_img.py` |
| `glbstat.py` | quick GLB/glTF stats, no Blender |
| `bl.py` | Blender runner for every `blender/*.py` script |
| `blender/qa.py` | QA metrics and findings (thresholds in `scripts/data/qa_thresholds.json`) |
| `blender/render_sheet.py` | the render sheet the agent looks at |
| `blender/normalize.py` | weld, yaw, uniform scale, pivot, names |
| `blender/apply_recipe.py` | replay a fix recipe from the raw model |
| `blender/join_head.py` | put a separately generated head on its body: fit, cut under the beard, hide the seam, match the skin |
| `blender/assemble_parts.py` | put canvas parts together by a placement file: scale, pairs, cuts, skin match |
| `blender/rig_humanoid.py` | rig an A- or T-pose person (Mixamo names) and add idle, walk, run, wave |
| `blender/export.py` | `.blend` -> Godot GLB + `export.sh` |
| `godot_place.py` | `aabb`, `plan`, `apply`, `rig_accept` (headless helpers `godot/aabb.gd`, `godot/rig_accept.gd`) |
| `log_asset.py` | `provenance.json` + the project's asset_log row |
| `lessons.py` | `add`, `candidates`, `promote`, `stale` |

Internal modules, never called directly: `common.py` (exit codes, project and profile lookup), `blender/_io.py` and its shim `blender/skill_io.py` (load any format, write JSON, fail cleanly), `blender/neck_seam.py` (the invisible head/body joint, used by `join_head.py`), `blender/fixkit/normals.py` (NormalKeeper), `blender/fixkit/ops.py` (recipe operators).

## 8. End of task

1. Most project lessons are already written. Add what is still missing (triangles vs polycount, real credits vs the button price, which generation of 4 won and why, a recipe that fixed a finding, an image or prompt problem and its fix, a Studio control that moved, a user preference the profile lacks): `lessons.py add --project <project> --title ... --rule ... --evidence "<asset, model uuid, date>" --cli studio-YYYY-MM --model <Studio model>`; the same title confirms instead of duplicating. Run this section also when the task stops before placement.
2. `lessons.py candidates --project <project>` -> every candidate in **one** Turkish message ("Bu dersler genel olsun mu? 1) ... 2) ..."). Promote only the approved ones with `lessons.py promote ... --approved`; note refusals in `decisions` and never ask again.
3. Changes to the skill's own logic (a moved Studio control, a missing QA check, a wrong threshold, an outdated reference) are proposals, not lessons: write `<skill>/docs/proposals/<YYYY-MM-DD>-<topic>.md` with the reason, the evidence and the diff. Applied and committed only when the user asks.
4. Close your Studio tab. `asset_state.py update <project> <id> --phase done` only when placement was applied (or the user dropped the asset); a task that stopped earlier keeps its phase.
