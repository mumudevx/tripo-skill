# Tripo tutorials and Studio, distilled (2026-12-05)

Research note behind the move from tripo-cli to Tripo Studio driven through chrome-live. Read on 2026-12-05 from the Tripo tutorial library (https://www.tripo3d.ai/tutorials#tutorial-library), the vibe-gaming playbook and its changelog, and the live Studio page (signed in, nothing spent while reading). Where a fact went into a reference, the reference is named.

## Sources

- Tripo tutorial library, 2026-11/12: Smart Mesh P2.0 game-character workflow (concept -> P2.0 -> Edit Mesh -> parts -> Smart UV -> texture -> PBR -> Auto Rig -> export -> DCC), game-industry character workflow (stylised knight, one artist, one day, under 30K triangles, quad topology), Agentic Canvas game character, H3.5 naval battle demo, "How to write and troubleshoot text-to-3D prompts".
- Vibe Gaming playbook: `tripo-studio-steps.md` (the Studio steps) and the prompt's changelog 1.0 (2026-09-29) to 1.3 (2026-12-02); every line there comes from a build from an empty folder.
- Live Studio, 2026-12-05: left bar, Generate panel, popovers, prices on buttons, settings that stick (read with `scripts/studio/state.js` and `open_settings.js`).
- The user's sandwich-truck cast (41 characters) and kokushin's NPC build (cited in the playbook).

## What changed in Tripo since the CLI design (2026-10)

- **Smart Mesh P2.0**: quad output with clean edge flow, 500 to 25,000 quads (triangles up to 50,000); 1, 2 or 4 generations for one price (100 on 2026-12-05). P1.0 is triangles only, up to 20K. -> `generation-planning.md` 2-3, `studio-ui.md` 2.
- **HD Model H3.5 Preview** ("True 3D Fidelity"): 150 (80 during the December sale); Ultra Mesh Quality, Part completion, Texture 2K/4K/8K, Remove Lighting, PBR, Polycount 500 to 5M in one popover. Only subscribers can export H3.5 models. -> `studio-ui.md` 2, 7.
- **Edit Mesh (Retry Selection)**: regenerates a boxed region only; the tutorials fix hands, faces and fused parts with it before texture. Replaces many re-rolls. -> `fix-tradeoffs.md` ladder 4b, `generation-planning.md` 4.
- **Smart UV** with free retries and a utilization figure, before texture. **Texture Edit** repaints one area; **Upscale**; **PBR** as its own step (5).
- **Rig**: Auto Rig (20), Mixamo skeleton preset, a free preset library, Text to Motion (20), Multi-Stage Motion. Auto Rig refuses above about 100k triangles.
- **Agentic Canvas** (beta) and a **Tripo MCP** (2026-11-26). The skill uses neither: it keeps one deliberate, priced click per step in the 3D Workspace, and the user chose the web app over API tools.

## Lessons that changed the skill

1. **The image is the highest-leverage step.** Mesh and texture inherit every cue in it; "a detailed texture cannot fix fused geometry". Prompt formula: subject + key parts with materials and positions + style + staging + exclusions. -> `prompting.md`.
2. **One depiction of one object.** Asking for a back view or "the side the camera sees most: on the back ..." drew the hero twice in all eight images. -> `prompting.md` 2, `image-preflight.md` 14.
3. **Hero route**: HD with Ultra at about 200k, PBR, 4K, then Retopology to the budget. Reduced to 5-9% of its triangles a hero looked the same up close, because Retopo keeps textures, PBR and pieces and bakes detail into the normal map. Rig only after Retopo. At most two heroes per game; detail comes from the image prompt, not from higher settings. -> `generation-planning.md` 2.
4. **Polycount**: Smart Mesh never goes below 500; on quad output Studio's Faces counter counts quads (exported triangles about 1.85x). Generate in Parts does not go below 10,000 and gap filling adds about 50%. -> `generation-planning.md` 3, 7.
5. **Settings that stick or reset**: Topology resets to Quad at a default count on every model although the dialog says it saves; Texture Resolution can jump back to 8K after a reload; Remove Lighting, Generate in Parts, Pack UV and export resolution are remembered; the HD popover keeps its last values. Read every setting back before a paid click. -> `studio-ui.md` 4, `studio_plan.py` settings.
6. **Remove Lighting is a project decision**: turned on, a rock lost its dark underside and looked grey next to the other props. Mixing makes a scene uneven. -> `generation-planning.md` 6; `studio_plan.py` refuses a texture step without an explicit value.
7. **Texture prompts repaint the whole model**: describe every colour. A "purple instead of orange" version came back orange with magenta trim. An own-image style is a material swatch with no object in it. Style versions can change UVs; Pack UV repacks differently on every export. -> `prompting.md` 5, `generation-planning.md` 6.
8. **Export**: Number of Animations starts at 0 (exports none) -> Select All; Export Skeleton and Animation stay in Place are on by default (a click turns them off); Pack UV only for a hero with parts; 1K is chosen at export. A re-download lands as `name (1).glb`: take the newest by time. -> `studio-ui.md` 7.
9. **Animation**: one preset at a time, wait for Retargeting; Text to Motion is reliable on the ground, mid-air motions often come out standing; a seated pose is kept in code. Retexturing a person drops applied animations. -> `rigging.md` 4.
10. **Characters**: A-pose or T-pose, empty hands, accessories on the back, nothing loose, a visible neck (a head fused into the shoulders failed the head-weight check twice in sandwich-truck). Heads extracted and generated alone keep more face detail. -> `prompting.md` 3, `rigging.md` 6.
11. **Multiview**: views must agree on height and part count; the Left slot is the side seen on the image's left; three-quarter views go in no slot. -> `studio-ui.md` 5.
12. **Privacy** is members only; on the free plan models are public and not for commercial use. -> `SKILL.md` hard rule 3.

## Driving Studio with chrome-live (found while reading the live page)

- Studio's controls ignore a bare `el.click()`; a pointer/mouse event sequence works. Switch state is `aria-checked`, segmented choices `data-state="on"`, the active Model tab has dark text (`oklab(0 ...`).
- `evaluate_script` with `sourcePath` inside the repo works; a path outside chrome-live's roots is refused.
- The balance sits in the header; real cost = balance before - after. This replaces the CLI dry-run and the credit-lock hook.

## Removed with the CLI

`tripo_plan.py`, `cli_watch.py`, `hooks/tripo_guard.py`, `data/prices.json`, `references/tripo-cli.md`, `references/cli-updates.md`, the golden dry-runs and their tests. The older `_research/` notes on the CLI are kept as history; their numbers (prices, face limits, model ids) no longer apply.

## Open

- Prices not measured yet (null in `studio_prices.json`): H3.1, 4K texture, Smart UV, Edit Mesh, Segment, Fill Parts, Upscale, Texture Edit, image steps.
- GLB vs FBX for rigged exports into Godot: the server-converted 1K GLB came upright with an Armature root, the browser-converted "2k Current" Z-up without one. Record per project.
- Whether Generate in Parts with Simple (not Detailed) lets Retopo reach a hero budget.
