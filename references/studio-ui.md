# Tripo Studio through chrome-live: map, recipes, traps

When to read this: before the first browser call of a session, and whenever a Studio step does not behave as described. Read the `chrome-live` skill first (`~/.claude/skills/chrome-live/SKILL.md`): few large `evaluate_script` calls, text over screenshots, no polling.

Studio (`https://studio.tripo3d.ai`) changes often. Every label here was seen on 2026-12-05 or in Tripo's own tutorials of 2026-11/12. When a control is not where this page says, look nearby, do the step, and write a project lesson with what changed (and a proposal for this page, SKILL.md section 8).

The skill drives Studio only through the web page. It never calls the Tripo API, the Tripo MCP or tripo-cli.

## 1. Session rules

- **Own tab.** Open a new tab (`new_page` with `background: true`) on `https://studio.tripo3d.ai/workspace/generate`; never reuse a Studio tab the user or another session has open, and close yours at the end. Two sessions on one account share the balance: a balance change you did not cause means someone else is working, so say so instead of booking it to your step.
- **Signed in.** `state.js` returns `balance: null` and no left bar when the page is signed out: stop and ask the user to sign in in that browser.
- **Read before and after.** Run `scripts/studio/state.js` before a paid click (balance, tab, price on the button, switches, privacy) and again when the step has finished. Real cost = balance before - balance after. This replaces the CLI's dry-run and credit lock.
- **Helpers by path.** `evaluate_script` with `sourcePath: <skill>/scripts/studio/<file>.js` runs a helper as is. If the path is refused (outside chrome-live's roots), read the file and pass its text as `function`.
- **Never click** Upgrade, Lucky Draw, GET THE DEAL, a top-up, a plan change, Delete, Publish or Share. Privacy is the one account setting the skill changes (to Private).

## 2. Page map

Header: `Agentic Canvas` (beta), `3D Workspace` (dropdown: High Detail Model, Smart Topology Mesh, Generate Image), `Assets`, the credit balance next to `Upgrade`, `DCC Bridge`.

Left bar of the 3D Workspace (top to bottom), with sub-items that open under them:

| item | sub-items | what it does |
|---|---|---|
| Image | (model shown under it, e.g. GPT Image 2.5) | Generate Image, Edit Image, templates (T Pose, Head Extraction, Character Extraction, Asset Extraction, 3D Enhance, Multi-view Generation) |
| Model | | the Generate panel: tabs `HD Model` / `Smart Mesh` |
| Segment | Part completion (Fill Parts) | split a model, then fill the gaps |
| Retopology | | reduce or remesh to a target count (Quad/Triangle, Smart Mesh on) |
| Smart UV | | Unwrap UV, free retries, Utilization |
| Texture | Edit, Upscale, PBR | texture generation, local repaint, upscale, PBR maps |
| Rig | Animate | Auto Rig, preset library, Text to Motion, Multi-Stage Motion |
| App | | other tools |

Right panel: `Assets` (every generation, newest first; `Upload 3D Model` OBJ/FBX/STL/GLB up to 150 MB) and `Property`. Viewport tools on the right edge: lighting, camera, wireframe (`#` icon), help.

A model's page is `https://studio.tripo3d.ai/workspace/generate/<uuid>`: the uuid is the model id the skill records as the chain entry's `task_id` (`state.js` returns it as `model_id`).

### Generate panel

Input row (icons left to right): single image, multiview (cube), batch images (up to 10), text (pencil, 1000 characters). Upload accepts JPG/PNG/WEBP up to 20 MB, at least 256 px.

**HD Model tab** (H series): `General Settings -> Geometry & Texture` opens a popover with `Ultra Mesh Quality`, `Part completion`, `Texture`, `Texture Quality 2K / 4K / 8K`, `Remove Lighting`, `PBR`, `Polycount` (500 to 5,000,000, triangles only). Outside the popover, under `Members Only`: `Generate in Parts`, `8K Texture`, `Privacy`. `AI Model`: H3.5 Preview (newest, "True 3D Fidelity"), H3.1 and older. Button `Generate <price>`.

**Smart Mesh tab** (P series): `General Settings -> Topology` popover with `Quad` / `Triangle` and `Polycount` (500 to 25,000 quads on P2.0; 50,000 triangles), `Use Same Polygon Count` or `Customize Poly Counts`; `Privacy`; `Number of Generation` 1 / 2 / 4 (one price for any number); `AI Model` P2.0 (P1.0: triangles only, 20K). Button `Generate 100` on 2026-12-05.

## 3. Driving the controls

Studio's buttons ignore a bare `el.click()`. Send the full pointer sequence (`open_settings.js` has the same helper):

```js
const tap = (el) => { const r = el.getBoundingClientRect();
  const o = { bubbles: true, cancelable: true, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2, pointerId: 1, isPrimary: true, button: 0 };
  for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'])
    el.dispatchEvent(t.startsWith('pointer') ? new PointerEvent(t, o) : new MouseEvent(t, o)); };
const vis = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
const norm = (t) => (t || '').replace(/\s+/g, ' ').trim();
// the innermost visible element whose whole text is `t`
const leaf = (t) => [...document.querySelectorAll('body *')].filter((e) => vis(e) && norm(e.innerText) === t)
  .sort((a, b) => b.querySelectorAll('*').length - a.querySelectorAll('*').length).pop();
```

- **State is in the DOM.** Switches are `[role=switch]` / `button[aria-checked]` (`aria-checked="true"` = on). Segmented choices (2K/4K/8K, Quad/Triangle) are buttons with `data-state="on"`. The active HD Model / Smart Mesh tab has dark text (`color` starts `oklab(0 `). Read these; never trust a click.
- **Text fields** (Polycount, prompts): **focus the field first**, set the value through the native setter, fire `input`, then blur:
  ```js
  const set = (el, v) => { el.focus(); Object.getOwnPropertyDescriptor(el.constructor.prototype, 'value').set.call(el, String(v));
    el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); el.blur(); };
  ```
  Studio takes the number over **on blur**, and `blur()` on a field without focus fires nothing. Without `el.focus()` the box shows your number while Studio generates with the default 5,000 (2026-12-23: 20,000 and 8,000 asked, 5,358 and 4,627 delivered, four meshes paid twice). So never trust the box: close the popover, open it again and read the slider (`open_settings.js` -> `sliders`). Out-of-range values are clamped (under 500 becomes 500).
- **A switch that is already in the wanted state is never clicked** (a click turns it off). Read, then click only when it differs, then read again.
- **Uploads** go through chrome-live `upload_file` on the file input (find its uid with a targeted `take_snapshot`); there is no drag and drop. Multiview has one input per slot. Check the thumbnail appeared in the right slot before going on.
- **Waiting.** Smart Mesh finishes in under a minute; HD H3.5 in 1 to 10 minutes; texture a few minutes; retargeting a minute or two. Wait inside one script (loop on a selector or on the button becoming enabled, at most ~5 minutes per call) and return the result; do not poll with many small calls. A long job keeps running if the tab reloads: reopen the model URL.
- **Screenshots** only to look at a model (the viewport is a canvas: text tools cannot see it). Turn on wireframe with the `#` viewport button for topology checks. For real QA, export and render locally (`qa-checklist.md`).

## 4. Settings that stick, reset or surprise (check every time)

| setting | behaviour | what to do |
|---|---|---|
| Smart Mesh Topology and Polycount | resets to Quad / a default count between models although the popover says it saves | set and read back on every model, from the slider after reopening the popover (section 3) |
| HD Geometry & Texture popover | keeps the last values across models and sessions (seen 2026-12-05: Ultra on, 8K, Remove Lighting on, PBR on, Polycount 5,000,000) | read every toggle and the polycount before every HD generation |
| `8K Texture` switch (HD tab) | was on | off unless the step asks for an 8K repaint source |
| Texture Resolution (Texture tool) | remembers the last choice, can jump back to 8K after a reload | read back before Generate Texture |
| Remove Lighting | remembered between models | a decision per project, the same for every asset in a scene (`generation-planning.md` section 6) |
| Generate in Parts, Pack UV, export resolution | remembered | read back |
| Privacy | Smart Mesh starts at `Sharing Only`; HD keeps the last choice; Private is members only | set Private before Generate; on the free plan models are public and not for commercial use: say so once |
| Generate 3D from an image | may open on HD Model with Generate in Parts already on | switch to the planned tab and read it back |

## 5. Multiview slots

- Slots: Front, Left, Back, Right. The Left slot's icon faces image-left: put the view whose visible side is on the image's left there (sandwich-truck batch 1). When unsure, compare the slot icons with the view.
- **Fill the slots last to first: Back, Right, Left, Front.** A filled slot loses its file input, so in any other order the next image lands in the wrong slot (2026-12-23: the left view went into Right, caught on the thumbnails). Look at the four thumbnails before the click.
- The canvas Multi-view node's "Left" output is the image for the Left slot.
- Three-quarter views are not side views: leave that slot empty rather than fill it with a turned view. Front + back only is a valid input.
- A symmetric object can use the same image for front and back with the sides empty.
- All views must agree on height, proportions, part count and colours; a disagreeing back view is the main cause of a wrong back. Check before the paid click (`image-preflight.md`).

## 6. Reading a finished generation

- With 2 or 4 generations, every result is in the Assets list; the page opens one of them. Look at each (wireframe on, front, back, side, top) and keep the best: the opened one is not necessarily it.
- Studio's `Faces` counter counts quads on quad output: exported triangles are about 1.75 to 1.95 times it (21,432 faces -> 39,164 triangles; 6,829 -> 12,027). On triangle output Faces equals triangles. Vertex counts never match a DCC (UV seams split vertices); compare triangles only.
- Rejected generations stay in Assets; they cost nothing more. Never re-roll for a local flaw: Edit Mesh (Retry Selection) regenerates only the boxed region.

## 7. Export

`Export` (bottom bar or Assets item): format GLB / FBX / OBJ / STL / 3MF, texture resolution, presets (Blender, Mixamo, 3ds Max), and for rigged models `Export Skeleton`, `Number of Animations`, `Animation stay in Place`; `Pack UV` only for split models.

- **GLB** for every static asset; GLB or FBX for rigged ones (FBX carries skeleton and animations reliably; check GLB with `glbstat.py`).
- **Texture: 2K** by default, **1K** for small props (choose 1K at export, generate at 2K). Never ship 4K/8K unless the profile says so.
- Rigged: `Export Skeleton` on (default on: read, do not click), `Number of Animations` -> `Select All` (it starts at 0 = no animations), `Animation stay in Place` on (default on).
- `Pack UV`: on only for a hero with parts (one material instead of 28 to 40); off otherwise. Pack UV repacks differently on every export.
- **Two kinds of file.** sandwich-truck found that a resolution Studio converts on its server (e.g. `<id>_1k.glb`) came upright with an `Armature` root, while a resolution converted in the browser ("2k Current") came Z-up without an armature root. Run `glbstat.py` on every export (up axis, root node, skins) and record which kind the project uses as a project lesson.
- **Downloads** land in `~/Downloads`. A second download of the same name becomes `<name> (1).glb`: take the newest by mtime, move it to `raw/<label>/` as `<label>.glb`, make it read-only. Never pick a file by name alone.
- Only subscribers can export H3.5 models (tutorial, 2026-11). DCC Bridge (Blender 4.1+, Unity, Unreal, Maya, Godot plugin) needs the receiving app open; the skill uses file export.

## 8. Recovering

| symptom | action |
|---|---|
| button disabled after the click, no progress | wait inside one script up to 5 min; then reload the model URL once and read the Assets list (the job usually finished) |
| "insufficient credits" | stop; tell the user the balance and the step's price; never top up |
| a failed generation | report it; a new attempt is a new paid step (re-roll cap) |
| a balance drop larger than the price | another session or a hidden extra (e.g. 8K on); stop and report before the next step |
| chrome-live hangs | one `list_pages`; if still dead, stop paid work and tell the user; there is no HTTP fallback for paid Studio steps |

## 9. Helpers in `scripts/studio/`

| file | spends | returns |
|---|---|---|
| `state.js` | nothing | `url`, `page`, `model_id`, `balance`, `tab`, `buttons` (labels with prices), `switches`, `privacy`, `chosen`, `popover`, `panel` text, `toasts` |
| `canvas_wait.js` | nothing | Agentic Canvas: waits up to 55 s, returns why it stopped (`confirmation`, `idle`, `timeout`), `balance`, chat tail, nodes |
| `canvas_nodes.js` | nothing | Agentic Canvas: settings and prices of every node |
| `canvas_images.js` | nothing | Agentic Canvas: signed full-size URL of every image node (thumbnails are 600 px) |
| `open_settings.js` | nothing | opens the current tab's settings popover, returns `text`, `toggles` (row, on), `chosen` (segmented), `inputs` (values), closes it |

Setting values and clicking Generate stay inline in your own `evaluate_script` (section 3), so every paid click is a visible, single, deliberate call.
