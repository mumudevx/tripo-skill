# tripo-game-assets

A Claude Code skill that turns Godot placeholders into game-ready 3D assets by driving the [Tripo Studio](https://studio.tripo3d.ai) web app through chrome-live.

It writes and reviews reference images and prompts before any credit is spent, then plans and prices one paid Studio step at a time, sets every setting and reads it back before the click, and books the real cost from the balance. Every export is measured and rendered in headless Blender, and you get free Blender fixes next to paid Studio fixes. The approved model goes into the Godot scene as a diff, and lessons are recorded per project.

```
Godot placeholder -> reference image + prompt -> one paid Studio step at a time (chrome-live)
                  -> export -> Blender QA and fixes -> rig (characters) -> placement in Godot -> lessons
```

The skill's own files are in English. Everything it says to the user is in Turkish. It never uses the Tripo API, the Tripo MCP or tripo-cli.

## What it does

- **Prompts and image preflight (0 credits).** Writes image prompts by a fixed formula (subject, parts and materials, shared style, staging, exclusions; `references/prompting.md`) and checks every reference before it goes to Studio, with a ready fix prompt for each problem.
- **Planning and pricing.** Each step goes through `studio_plan.py`: route (Smart Mesh P2.0 by default, HD H3.5 + Retopology for heroes), polycount (quads vs exported triangles), texture, the exact Studio settings to set and read back, the price from `scripts/data/studio_prices.json`, and what to check afterwards.
- **Credits by rule.** The project profile says how paid clicks are approved: per step (default), per task, or a standing approval with a cap. The balance and the button's price are read before every click and the balance again after; the difference goes into the ledger.
- **Studio through chrome-live.** Helpers in `scripts/studio/` read the page state (balance, tab, price, switches, privacy) and the settings popovers. Settings that stick or reset between models are listed in `references/studio-ui.md`.
- **Automatic QA (0 credits).** Headless Blender measures the triangle budget, normals, UVs, texture size, front axis and back-face copies, and renders a lit sheet the agent looks at.
- **Fix options.** Each finding gets an A option (a Blender recipe, 0 credits) and a B option (a Studio step: Edit Mesh, Retopology, Smart UV, Texture, with its price), answered in one batched question such as `1A, 2B, 3 geç`. Fixes are recipes replayed from the frozen raw export.
- **Rig and animation.** Studio Auto Rig (Mixamo skeleton) on the retopologised mesh, presets and Text to Motion, a Godot rig acceptance check and a head-weight check. You are asked about animation every time.
- **Godot placement.** Normalizes size, yaw and pivot, exports the GLB and shows the scene change as a diff. It is applied only after you approve that diff.
- **Lessons.** Project lessons are written as soon as they are learned, tagged with the Studio snapshot and model (`studio-2026-12`, `P2.0`). A lesson is promoted to the general file only after you say yes.

## Requirements

- [Claude Code](https://claude.com/claude-code) with the chrome-live browser tools and its skill
- A Tripo account signed in to studio.tripo3d.ai in that browser (a subscription for private models, H3.5 export and commercial use)
- Python 3.9+
- Blender, for QA, rendering and fixes (default `/opt/homebrew/bin/blender`)
- Godot 4, for placement and rig checks

## Install

Full steps are in [`docs/install.md`](docs/install.md). In short:

1. Link the repo as a skill: `ln -s <path to this repo> ~/.claude/skills/tripo-game-assets`
2. Copy `lessons/general.example.md` to `lessons/general.md` (gitignored, private to you).
3. Sign in to Tripo Studio in the chrome-live browser.

## Usage

Inside a Godot project, ask Claude Code something like:

- "Bu sahnedeki `Crate` placeholder'ını modele çevir, referans `refs/crate.png`"
- "Bu GLB'yi kontrol et: `raw/chest.glb`"
- "Karakteri rigle ve Godot'ya yerleştir"
- "Tripo kredim ne kadar kaldı?"

You can also call it as `/tripo-game-assets`. The full workflow, approval rules and hard rules are in [`SKILL.md`](SKILL.md).

Project data is stored in `<project>/.claude/tripo/` (`profile.json`, `lessons.md`, `ledger.jsonl`, `assets/<id>.json`). Raw Studio exports are kept frozen and read-only under the project's art source folder.

## Layout

| path | contents |
|---|---|
| `SKILL.md` | the skill itself: phases, approval rules, hard rules, script map |
| `references/` | docs the skill reads per phase (Studio UI, prompting, planning, preflight, QA, fixes, rigging, Godot, lessons) |
| `scripts/` | Python tools; `scripts/studio/` chrome-live helpers, `scripts/blender/` runs inside Blender via `bl.py`, `scripts/godot/` headless GDScript helpers |
| `scripts/data/` | Studio prices, budgets and QA thresholds |
| `lessons/` | general lessons template |
| `tests/` | unit and integration tests, plus an end-to-end agent check |
| `docs/` | design doc, plan, calibration and e2e records, install guide |
| `_research/` | the research notes behind the design (the tripo-cli era notes are kept as history) |

## Tests

```
python3 -m unittest
```

The suite takes about 4 minutes and never opens a browser or spends credits. Blender and Godot tests skip when the binary is missing. See [`tests/README.md`](tests/README.md).
