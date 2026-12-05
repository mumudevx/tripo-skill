# Lessons: format, scope, promotion, staleness

When to read this: at session start (read both lesson files), whenever a step teaches something (write the project lesson then), and in phase 9 (end of task: fill gaps, offer promotions); also when Studio's UI or models change (a new model version, a moved control).

## 1. Two layers (spec 17.1)

| layer | file | written |
|---|---|---|
| project | `<project>/.claude/tripo/lessons.md` | by default, without asking: project scope, reversible |
| general | `<skill>/lessons/general.md` (user-private, git-ignored; created from `lessons/general.example.md`) | only by `lessons.py promote --approved`, after the user said yes in this session (K4) |

Reading order: at every session start read the project file, then the general file, and apply each lesson in its phase. When they conflict, **the project lesson wins**. A lesson marked `needs_reverify` is read as a warning, never as a rule, until it is confirmed again.

## 2. Block format (exactly what `scripts/lessons.py` parses)

```
## L<n>: <title>
- rule: <one line>
- evidence: <asset, task_id, date>
- scope: project | general
- cli: <Studio snapshot, e.g. studio-2026-12, or any>
- model: <Studio model, e.g. P2.0, H3.5, or any>
- confidence: <times confirmed>
- status: active | promoted | needs_reverify
- date: <YYYY-MM-DD, last confirmed>
- source: <project L<n>>            (general.md only)
```

- Never hand-write a block: `lessons.py` numbers it, keeps the key order and keeps lines it does not own. A hand-made block that differs from this format is silently skipped by `candidates` and `stale`.
- `cli` names the Studio snapshot the lesson was learned on (`studio-2026-12`; the key keeps its old name) and `model` the Studio model (`P2.0`, `H3.5`, `H3.1`; `Mixamo` for a rig lesson). A lesson that holds for every version uses `any` for both (also accepted: `-`, `none`, `n/a`); `stale` skips those.
- Keep the rule to one line, in English, stated as an instruction ("Set Smart Mesh polycount to budget / 1.85 on quad topology").
- Evidence names the asset, the Tripo task id and the date, with the measured number when there is one ("news_kiosk, ad2f2c4a..., 2026-12-05: 39164 tris for 20000 quads").

## 3. Commands

```
python3 scripts/lessons.py add --project <P> --title "<title>" --rule "<rule>" --evidence "<asset, task_id, date>" --cli studio-2026-12 --model P2.0 [--scope general]
python3 scripts/lessons.py candidates --project <P>
python3 scripts/lessons.py promote --project <P> --id <n> --approved
python3 scripts/lessons.py stale --cli <studio snapshot> --model <Studio model> [--model <Studio model> ...] [--project <P>]
```

Every command also takes `--state FILE` and `--general FILE` (tests use them so the real skill state is never touched). Output is one JSON line.

- **add** appends a block to the project file. A lesson with the same title is **confirmed** instead: `confidence` + 1, `evidence`, `cli`, `model` and `date` refreshed, `needs_reverify` back to `active`. It also registers the project in `<skill>/.state.json` `projects` (used for the repeat check).
- **candidates** lists the project's `active` lessons that may become general:
  - the title and rule contain no game-specific term: words of `profile.json` `art_style`, words of `naming.model_pattern` (placeholders and extension removed), asset ids (file names under `assets/`), the game's name (`config/name` in `project.godot`, and the folder name), and budget numbers from `profile.json` `budgets`; evidence is not scanned, since it always names an asset;
  - or the same title or rule appears in another registered project's `lessons.md`, even with game terms in it.
  - `excluded` lists the rest with the terms that kept them out.
- **promote** refuses without `--approved` (exit 2) and an unknown id exits 3. It appends the lesson to `general.md` (or confirms the one with the same title there), with `source: <project L<n>>`, and marks the project copy `promoted`.
- **stale** marks `active` lessons `needs_reverify` in `general.md`, in every registered project and in `--project`, when the lesson's `cli` differs from `--cli`, or when its `model` is the same family in another version (Studio `H3.1` vs `H3.5`, `P2.0` vs `P2.1`; dated API ids `v3.1-20250101` vs `v3.1-20260211`). Lessons of other model families are untouched. `promoted` project copies are skipped (the general copy carries the status).

## 4. When to write a lesson (when it is learned, spec 17)

A project lesson is written at the moment it is learned, without asking, never saved for the end: a session can stop before placement (no approval, the user ends it) and an unwritten lesson is lost. Checkpoints:

- after a paid step, once its real triangles and credits are known;
- after each QA/fix decision: the Tripo defect, what fixed it or why nothing could (a reference at 700 px that still gave a usable mesh is a lesson too);
- after any user correction: a front axis, a profile value, a preference;
- after a placement plan: a uniform fit that shrank the model because the placeholder's aspect differs, a collision shape that no longer fits.

Phase 9 then adds what is still missing (`add` with the same title confirms, it never duplicates) and asks the one promotion question. A task that stops early still runs phase 9's promotion question before the session ends, or at the next session start for that asset. What to write, whenever a step taught something measurable:

- a measured number that differs from the plan (triangles vs the Studio polycount, real credits vs estimate or the button price);
- a QA finding that a recipe fixed, and the recipe that did it;
- an image problem that caused a defect (and the prompt that fixed it);
- an open question settled (`rigging.md` section 10, Remove Lighting for this project, which export kind keeps the armature root);
- a Studio control that moved or changed behaviour (also a proposal for `studio-ui.md`);
- a user preference that the profile does not hold.

Not a lesson: anything already in `profile.json` (budgets, naming, style), a one-off accident, a fact already in the references.

## 5. Promotion (spec 17.2 rule 2, K4)

At the end of the task, run `candidates` and put every candidate into **one** Turkish message ("Bu dersler genel olsun mu? 1) ... 2) ..."), answered in one reply. Promote only the ones the user approves, with `--approved`. Never promote silently, never promote because a candidate looks general, never ask twice for a lesson the user declined (note the refusal in the asset's `decisions`).

## 6. Staleness (spec 17.2 rule 4)

When Studio ships a new model version the skill uses (e.g. P2.1, H3.6) or the UI changes a step, run `stale` with the new snapshot name and the current Studio models. Marked lessons stay as warnings until a later run confirms them with `add` (same title).

## 7. Lessons vs skill patches (spec 17.3)

A lesson changes what the agent does for one project or user. A change to the skill itself ("add this check to the QA list", "this threshold is wrong", "this reference is out of date") is a **proposal**: write `<skill>/docs/proposals/<YYYY-MM-DD>-<topic>.md` with the reason, the evidence and the diff. It is applied and committed only when the user asks (no AI attribution in the commit).

## 8. Seed lesson

`lessons/general.md` starts with one user-sourced lesson (K16): parts come only from Tripo (Generate in Parts, or one piece + Segment), never from one image and one generation per part, because such parts did not fit together or look like one family. It uses `scope: general`, `cli: any`, `model: any`, `status: active`.
