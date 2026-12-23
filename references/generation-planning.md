# Generation planning: route, budget, texture, parts

When to read this: phase 4 (generation plan), after the image preflight passed or the user said "yine de gönder". The UI steps are in `studio-ui.md`; image and prompt writing in `prompting.md`.

The plan ends in one `studio_plan.py` step that prints `ok: true`, shown to the user as 2-4 Turkish lines (route and model, input, polycount and the triangles it should give, texture, estimate and balance). Then the agent sets the settings in Studio, reads them back, reads the price on the button, and clicks.

Sources: Tripo's tutorials of 2026-11/12 (`_research/tripo-tutorials-2026-12.md`), the Tripo vibe-gaming playbook and its changelog, and the user's own runs (sandwich-truck, grime-does-pay, patina).

## 1. Inputs that decide the plan

| input | where it comes from |
|---|---|
| asset class | the brief (`assets/<id>.json` `class`): `small_prop`, `large_prop`, `env_piece`, `weapon_held`, `npc`, `hero`, `vehicle` |
| triangle budget | `profile.json` `budgets[class]` (defaults below) |
| art style | `profile.json` `art_style` |
| PBR | `profile.json` `pbr` (default `false`) |
| route defaults | `profile.json` `pinned` (`smart_mesh_model`, `hd_model`, `rig_skeleton`) |
| references | 1 image, or 2 to 4 views, after `image-preflight.md` |
| close camera | hero, held weapon, or anything the camera stays close to |
| multi-part | movable or detachable parts seen in preflight (K7) |
| will be rigged | class `npc`/`hero`, or the brief says so |

Default LOD0 budgets (`scripts/data/budgets.json`; starting points, not limits):

| class | mobile | pc |
|---|---|---|
| small_prop | 800 | 3000 |
| large_prop | 3000 | 15000 |
| env_piece | 2000 | 10000 |
| weapon_held | 3000 | 10000 |
| npc | 5000 | 20000 |
| hero | 10000 | 50000 |
| vehicle | 15000 | 30000 |

Budgets are triangles. Tripo's polygon counts on quad output are quads (about 1.85 triangles each). Set a budget from the closest camera shot and the number of copies on screen, then validate in the game (Tripo polycount guide): a prop seen dozens of times needs a lower count than the same prop in the player's hand.

## 2. Route: Smart Mesh or HD Model

Two different products, not two steps of one:

| route | model | what it gives | use it for |
|---|---|---|---|
| **Smart Mesh** (default) | P2.0 (P1.0 if P2.0 is not on the plan) | clean low-poly topology in seconds, quad or triangle, 500 to 25,000 quads / 50,000 tris, editable (Edit Mesh), 100 credits for 1-4 results | props, environment pieces, buildings, vehicles, NPCs, anything a game shows at normal distance, anything to be rigged at a low budget |
| **HD Model** then **Retopo** | H3.5 (newest), H3.1 | dense, faithful detail (up to 5M tris), PBR at 4K, then Retopo to the budget keeps textures, PBR and pieces and bakes detail into the normal map | at most two heroes per game: the player's character or vehicle and the main enemy; organic, soft or sculptural forms (statues, rocks, plush, clay) |

Rules:

1. Default to **Smart Mesh P2.0**. In the user's Red Scarf comparison P-series gave clean hard edges, H-series softer surfaces; sandwich-truck made 30+ street models with P2.0 at 6,000-20,000 quads, most "good" or "very good" on the first try.
2. **Hero**: HD Model (H3.5, Ultra Mesh Quality on, polycount about 200,000, Texture 4K, PBR on), then Retopo to the budget. Reduced to 5-9% of its triangles a hero looked the same as the full version up close and in the game (vibe-gaming changelog 1.1). Auto Rig refuses a person above about 100,000 triangles, so a hero person is rigged only after Retopo.
3. **Soft, rounded people or creatures** (clay, plush, chubby toy style): HD H3.1/H3.5 can look better than Smart Mesh; everything else stays the same (retopo to budget).
4. **Low-poly art style**: Smart Mesh P2.0 Triangle at the budget, or Quad for later editing; P1.0 only for far background pieces.
5. **Text input** only for quick look exploration; production assets start from an approved reference image (`prompting.md`). A text prompt that names a scene ("next to a horse in a forest") makes several fused objects.

## 3. Polycount on the Smart Mesh route

- Studio's minimum is 500 (it silently raises lower values). A budget under ~1,000 triangles needs Triangle topology at 500 or a local decimate.
- Quad topology: polycount = budget / 1.85, rounded (`studio_plan.py` does this from `budget_tris`). Measured exports: 6,000 quads -> 12,000-12,800 tris; 10,000 -> 18,000-21,900; 20,000 -> 37,000-40,000.
- Triangle topology: polycount = budget. Quad output is the editable choice (loop cuts, symmetry, Edit Mesh, clean LODs); triangle output is final.
- **Number of Generation 4 costs the same as 1.** For a new kind of asset, spread four polycounts across a range (e.g. 4K, 5K, 7K, 9K) with `Customize Poly Counts`, keep the winner and reuse that count for the family (the P2.0 character tutorial: 7K won among 5K-9K for a stylized head). For a known kind, four at the same count give four shape variants to choose from.
- After every generation measure (`glbstat.py` `tris`) and report requested vs measured. `qa.py --budget` reports `OVER_BUDGET`.
- LODs: spend credits on LOD0 only; Godot builds LODs on import, or decimate locally.

## 4. Local flaw or wrong shape

| what is wrong | fix | cost |
|---|---|---|
| a hole, a broken bow, a fused small part, one bad region | **Edit Mesh**: box the region with some healthy surface around it, Retry Selection; check the seam | local (price not measured) |
| a missing or wrong part (no wheels, lock on the side) | fix the prompt or image (name the part, its count and position), then regenerate | a regeneration |
| the overall shape is wrong (proportions, a three-quarter look, a copied back) | fix the image or views first; a new generation from the same image repeats the defect | a regeneration |
| over budget | Retopology to the budget, or a local decimate (Blender, free) | 35, or 0 |
| holes or non-manifold edges after everything | Blender (free) first; Studio `Auto Fix` (3D Print panel, 10, once per model) | 0 or 10 |

Do Edit Mesh before Smart UV and texture: regional regeneration can move nearby geometry and a later texture must be made again. Re-roll cap: 2 regenerations per asset (B11).

## 5. UVs

- Smart Mesh output usually has usable UVs, not always: one 20,299 triangle character had 13% of its triangles without texture area, and every texture on it smeared. `qa.py` reports it as `UV_COLLAPSED`; a new texture alone does not help. Run **Smart UV** when the texture will be repainted, tiled or reskinned (variants, decals, trim sheets): large structure-aligned islands, three more layouts are free retries, pick by Utilization and by whole panels staying whole.
- Smart UV and Retopo change UVs: generate the texture after them, never before.
- Any later UV change in a DCC: duplicate the model first, the Tripo texture is bound to the original UVs.

## 6. Texture

- **Resolution: generate at 2K**, export 2K (or 1K for small props, chosen at export). 8K only as a repaint source for a hero, never shipped: it costs about 16x the memory of 2K for no visible gain at game distance.
- **Remove Lighting is one decision per project**, stored as a project lesson after the first asset and applied to every asset in the same scene. On: textures react to the game's lights (a PBR scene with its own day/night light); sandwich-truck uses it on. Off: keeps the reference's painted shading (hand-painted style) and keeps undersides dark; Tripo's playbook keeps it off for every model so a scene is shaded evenly. Mixing on and off in one scene looks uneven (a rock lost its dark underside and looked grey beside the other props). `studio_plan.py` refuses a texture step without an explicit value.
- For a hand-painted hero both versions can be kept: the Remove Lighting pass as the flat base, the other for detail it washed out (P2.0 character tutorial).
- **PBR**: opt-in by `profile.pbr` or for heroes. Generate PBR from the accepted base colour; it adds normal, roughness and metallic. A face that shines metallic in the engine: drop the metallic map. Keep every map a model comes with when importing.
- **Texture Edit** for local defects (a smear, colour spill, an unresolved patch): it paints only the side facing the camera; turn the view first. It is a patch tool, not a repaint.
- **A texture prompt repaints the whole model**: describe the whole object with every colour, never "the same but red". A one-colour prop is tinted in code or by `base_color_adjust`, not retextured.
- **Styles** (Create Your Own Texture Style, 25 each): a style can change UVs; a hero style comes without the metal-rough map (Generate PBR again, 5). Export each style as `<id>_<style>` and compare its UVs with the default file.
- Hidden faces (interiors, undersides, the inside of an opening lid) come out least resolved: plan a Texture Edit or a local repaint when the player will see them.

## 7. One piece or parts (K7, K16)

Ask once, only for objects with movable or detachable parts (doors, lids, wheels, drawers), with both prices in the same message:

| route | how | credits |
|---|---|---|
| one piece | Smart Mesh, then split in Blender (`separate_parts`) and set pivots | 100 + 10 |
| one piece, split by Tripo | generation, then Segment (Balance first, merge over-split pieces) and Fill Parts (AI Completion) | 100 + 10 + segment (not measured) |
| parts at generation | HD Model, Generate in Parts (Simple), Polycount at least 10,000, then Segment -> Fill Parts, texture, Retopo | 150 + texture + 35 |

- Never one **independently made** image and one generation per part (K16, lesson L1): such parts do not fit together or look like one family. Parts made from one approved picture do (head from the full body, or Element Extraction on the canvas): `modular-characters.md`.
- Expect pieces named `tripo_part_N`, not one per listed part; small neighbours merge. Keep a parts list to 6 or fewer. A split model costs about 1.5x its budget in triangles after gap filling.
- Write the image so each part has its own main colour and a gap between parts (`prompting.md`).
- Pivots (hinge, hub, grip) are set locally: a lid's origin goes on its rear hinge axis, not its bottom centre.

## 8. Characters and anything to be rigged

- Pose: the reference passes `image-preflight.md` item 7 (A-pose at about 40 degrees or T-pose, empty hands, clear gaps, nothing loose that flaps: scarves, capes, long hair, bandana tails). Held props and weapons are separate models.
- **Split for detail**: a character with adult proportions whose face is seen gets its head as a second generation (own image, own four views, own texture), joined locally with `join_head.py`: 220 instead of 110 credits. Body near 5,000, head 8,000. Crowd NPCs and big-headed stylised characters stay one piece. Routes, reference prompts and the join: `modular-characters.md`.
- Rig and animations come after generation and every geometry fix (`rigging.md`).

## 9. Image pre-steps in Studio (paid, optional)

When the user has no reference: Generate Image (about 10) with the prompt rules, then Edit Image to clean the background, lighting or a floating piece, and Generate Multi-View for the side and back. Check every generated view against the others before the model step: generated views are inferred and can change leg counts, thickness, colours or part counts. The user's own image tool (free) comes first; mention these as the paid alternative.

## 10. Never at generation time

Direction, scale and pivot are set locally from the placeholder (`normalize.py`, `godot.md`). Tripo normalises every model to its own unit scale and does not know the object's real size; never try to fix size or facing in Studio.

## 11. Files and labels

```
<art_source>/<kind>/<id>/
  refs/                 reference images (hashed into provenance.json)
  raw/<label>/          the exported file, frozen and read-only
  work/vNN.blend        editable source, one per fix-recipe run (+ vNN.glb, export.sh)
  fixes/<id>.recipe.json
  qa/raw/, qa/vNN/      qa.json, sheet.png, report.md
  export/               the GLB that goes to Godot
```

- Labels: `<asset>-<kind>-vNN` (`crate-smart_mesh-v01`, `crate-texture-v01`, `crate-export-v01`). Bump `vNN` for every new paid attempt.
- State: after the plan, `asset_state.py update <project> <id> --phase plan --append chain=<entry>` with `{"label", "task_id": null, "kind", "model", "credits": null, "status": "planned", "params"}`; after the step, `--chain-update <label>=<json>` with `task_id` (the Studio model uuid), `credits` (balance before - after) and `status`.

## 12. Worked plans (2026-12-05 prices)

| asset | plan | credits |
|---|---|---|
| hard-surface large prop, 4 views, PC 15,000 | Smart Mesh P2.0 Quad 8,000, 4 generations, multiview; texture 2K | 100 + 10 = 110 |
| small prop, 1 image, mobile 800 | Smart Mesh P2.0 Triangle 800, 4 generations; texture 2K, export 1K | 110 |
| new prop family, unknown budget | Smart Mesh P2.0 Quad, Customize Poly Counts 3K/5K/7K/9K; keep the winner for the family | 110 |
| chest with an opening lid, close camera | P2.0 Quad 7,000 from a multiview with the lid half open; Edit Mesh for holes; Smart UV; texture 2K; split lid locally, pivot on the hinge | 110 + edit + UV |
| hero character | HD H3.5 Ultra 200,000, Texture 4K + PBR; Retopo Triangle to the budget; Auto Rig; animations | 150 + 35 + 20 + presets (0) |
| adult character with a visible face | body and head as two multiview Smart Meshes (Triangle, 5,000 and 8,000), texture 2K each; `join_head.py`; `rig_humanoid.py` | 220 |
| rigged NPC | Smart Mesh P2.0 from an A-pose image at the budget; texture 2K; Auto Rig (Mixamo); presets | 110 + 20 |
