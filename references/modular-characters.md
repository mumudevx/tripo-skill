# Characters in parts: one piece, head + body, or modular

When to read this: phase 4 for every character (class `npc`, `hero`, or anything with a face), and when the user asks for swappable outfits or parts. Canvas steps are in `agentic-canvas.md`, slot rules in `studio-ui.md` 5.

Measured on 2026-12-23 with two new characters (an adult courier, a chibi alchemist with a big head), Smart Mesh P2.0, four views, texture 2K with Remove Lighting, one generation each and no picking: one sample per case, so treat the results as a direction, not a law.

## 1. What happened to the face

| | adult courier | chibi alchemist |
|---|---|---|
| one piece, about 5,400 triangles | face soft, few triangles | good, coarse hair |
| one piece, 20,299 / 23,112 triangles | **eyes, brows, mouth and jacket smeared: broken UVs, see below** | **good** |
| head + body, 22,647 / 21,968 triangles | clean face on the same smeared jacket | good; more expression, strap at the back complete |
| head + body, about 8,550 triangles | **clean face and clean jacket** | good |

- A separate head is sharper because of its share of the picture. An adult's head is about a tenth of the image height in a full-body view and gets the same small share of the 2K texture; a chibi head fills almost half. In its own image every head fills the frame.
- **Smeared paint means broken UVs first, not a bad texture run.** The 20,299 body used 17% of the texture (the other three bodies 63 to 67%) and 13.4% of its triangles had no texture area. A second texture (10 credits) kept the same UVs and came out just as streaky. Read `UV_COLLAPSED` in `qa.py` (`metrics.uv.flat_tris_pct`, `fill_pct`) before you pay for a new texture; Smart UV and then a new texture, or a new mesh, are the ways out (neither tried on this model).
- For head + body start with a **body near 5,000**: that gave the cleanest result for the least work. Whether a high count breaks UVs often is unknown (one of two at 20,000 or more).
- Smart Mesh meets the polycount it is given (3000 gave 3,059, 8000 gave 7,991 to 8,581, 20000 gave 20,299 and 23,112). A result near 5,000 whatever you asked means the number was never taken over: `studio-ui.md` 3.

## 2. Choose the route

Three strategies (user's decision, 2026-12-23):

| route | use it for | credits |
|---|---|---|
| **A. One piece** (multiview) | what should be one object: props, crowd NPCs, big-headed stylised characters (head about a third of the height or more) | 100 + 10 = 110 |
| **B. Head + body**, joined in Blender (`join_head.py`) | default for humanoids, above all adults whose face is seen | 220 |
| **C. Canvas parts**, assembled in Blender (`assemble_parts.py`) | only when parts are needed: outfits, hair or armour that change, a close-up hero | 110 per part + 110 for the dressed body that fills the gaps (660 for five parts) |

**Never run the canvas's automatic assembly (AI 3D Lab).** It cost 75 and 69 credits, showed no price first, and both results were unusable. Export the parts and place them in Blender.

Ask once with the prices (K7). B is one body with one head: it does not give swappable clothes. C costs about three times B: never take it only for a better face.

### Which part gets its own generation

What makes a part better is that it fills its own image and gets its own 2K texture. Each one costs 110 credits, a material, open ends to hide, and possible clipping in animation.

| part | separate? | why |
|---|---|---|
| head | yes, for an adult whose face is seen | small in the picture, looked at most |
| weapon, bag, hat, goggles | yes | rigid, bound to one bone (not tried yet) |
| jacket, coat, armour | only if it changes in the game, or for a close-up hero | sharpest clothing of all routes, but needs hand assembly |
| trousers, boots | no, unless they are swapped | the body carries them well |
| hands, forearms | no: with the body or the jacket | the worst spot of the automatic assembly |

Default: **head + dressed body + rigid accessories**. A hero adds the upper garment.

**What is left of K16:** parts drawn from separate prompts do not fit together. What works is parts that all come from **one approved picture**: the head image and its views are made from the full-body image, the canvas parts are extracted from it, and a full-body mesh from the same views is the placement guide.

## 3. References for A and B (images were free: 20 struck through, 0 to pay)

1. Full body, front, A-pose, bare visible neck (`prompting.md` 3).
2. Multi-view of that image: Front, Left, Back, Right.
3. The head, **with the full-body image as input**: "Only the head and full neck of this same character, front view, cut cleanly at the base of the neck, same face, same hair, no clothing, no shoulders, fills 80 percent of the frame, plain light gray background, even lighting."
4. Multi-view of the head image.
5. Compare: same hair, same accessories, same skin tone in both sets. Small marks (a scar) may move: decide which image is right before the paid step.

## 4. Route B: generate and join

1. Two Smart Mesh steps, multiview, Triangle: head 8000, body about 5000 (more only when the budget needs it: check its UVs) (`"part": "body"` and `"part": "head"` in `studio_plan.py`). They can run side by side in two tabs of your own.
2. Texture both, 2K, the same Remove Lighting value. The Texture tool loads the four views by itself.
3. Wait until the texture is finished: an Export dialog opened before that has no Texture Resolution row and stays that way until the page is reloaded. Export both, freeze them in `raw/`, then:
   `bl.py join_head.py -- --body <body.glb> --head <head.glb> --out-model work/<id>-joined.glb`
4. Read the result:

| key | good | otherwise |
|---|---|---|
| `fit_rms_pct` | under 2 | over 6 is refused: wrong yaw, or two different characters |
| `fit_angle_deg` | under about 7 | over 12: check the front axis of both models |
| `color_delta_before` / `_after` | after is 0 | a large difference left: the head texture was made with other lighting |
| `rim_gap_pct` | under 8 (2.8 to 7.9 seen) | null: the neck ends inside clothing, look at it |
| `seam_step_before` / `_after` | after is under 0.01 | over 0.03 also warns: the two skins differ in more than tone. null: too little unshared skin texture at the cut, look at it |
| `beard_z`, `cut_z` | `cut_z` below `beard_z` | the warning "covers the whole neck" means the beard was kept below the cut: check it from the side |
| `skirt_faces` | above 0 when the head came with a white rim | 0 with a white rim still there: it is not near-white, remove it by recipe |
| `warnings` | none | read each one |

5. Render front, 3/4, side and back close-ups of the neck and look at them. The numbers do not show a chewed collar.
6. Rig it in Blender for free: `rig_humanoid.py` (`rigging.md` 4a). `Head` stays its own mesh and is bound rigidly.

What the script does, and why (each point failed once in the demos):

- It cuts at the **head model's own bare neck**, not at the body's narrowest slice: a high collar hides the neck and a plane cut went through the chin.
- It deletes only skin-coloured body faces below the chin, and above it what looks like the part of the new head beside it. A collar, a scarf or a hood stays: a spot of similar colour in the middle of a collar is left alone.
- It splits the big body triangles on a straight line before deleting: without that the seam has jagged holes.
- It lays the lower neck onto the body's skin and matches the skin colour with one gain per channel. Hair keeps its own colour.
- It removes the white skirt Tripo closes a head with, and cuts **under the beard**: the new head's, and the rough one on the body when that hangs lower. The narrowest slice alone cut through a beard without a warning.
- It hides the seam (`neck_seam.py`): both edges on one surface, colour blended by angle around the neck, one set of normals on both sides, skin and beard smears on the collar repainted as cloth. `--no-seam` switches this off, `--no-color` only the colour part.
- What it cannot fix: a renderer that shades the head as skin and the body as cloth. Give both the same skin settings, or the tone difference comes back in the engine.

## 5. Route C: parts

The part images and part meshes were good in both demos; the automatic assembly was not. Always assemble in Blender.

- Name each part by what it includes **and** excludes, and say where it is closed ("closed at neck and wrists"). A part list of 5 was enough for both characters.
- **Hair: never ask for a "closed shell".** That filled the face with hair. Ask for a wig: "the whole face area is an empty opening through which the plain background is visible, hair only on top, sides and back of the skull, no hair below the ears".
- Hair that lies tight on the head (a bun) stays with the head. Loose or swappable hair is its own part on a **bald** head.
- Check every part image before the first mesh: correcting an image is free, a mesh is 100.
- Per part polycounts that Tripo's own template uses: head 4000, hair 8000, dress 12000, legs 5000, one hand 1500, full-body guide 20000.
- Make one hand and mirror it when the pair would be two small shapes in a large empty image.

### Assembling the parts by hand (0 credits)

`bl.py assemble_parts.py -- --plan <place.json> --measure` prints widths per height; write the placement, build with `--out-model`, render, correct the numbers, repeat (the courier took six rounds). The courier's file:

```json
{"parts": [
 {"name": "head", "file": "p_head.glb", "scale": 0.19, "at": [0, 0.01, 0.8]},
 {"name": "jacket", "file": "p_jacket.glb", "scale": 0.42, "at": [0, 0, 0.47]},
 {"name": "hands", "file": "p_hands.glb", "scale": 0.4, "pair": [0.149, 0.02, 0.655], "cut_above": 0.565, "skin_like": "head"},
 {"name": "trousers", "file": "p_trousers.glb", "scale": 0.44, "at": [0, 0.005, 0.09]},
 {"name": "boots", "file": "p_boots.glb", "scale": 0.24, "pair": [0.068, 0.03, 0.13]},
 {"name": "shirt", "file": "body.glb", "scale": 1, "at": [0, 0.018, 0], "stretch": [0.665, 1.5],
  "strip": {"half_width": 0.055, "z": [0.531, 0.822]}}]}
```

1. Measure on the full-body mesh: hem, cuff, collar, belt and sole heights. Scale each part to those, not to its own box.
2. Forearms: put them on the sleeve's axis and **delete everything above the cuff**. Moving a whole forearm into a sleeve does not work, it sticks out at the back or the elbow.
3. **An open jacket needs something under it.** The extracted jacket held only a piece of shirt: a hole was visible down to the belt. A front strip of the dressed body model (shirt and chest) behind the opening filled it. Better: ask for the body without the jacket, fully dressed.
4. Match the skin of hands and neck: separately textured parts differ (the hands were clearly redder).
5. What stayed visible: the end line of the neck piece above the shirt, and a second belt. Let the neck piece reach under the shirt, and name each belt in one part only.
6. Then `qa.py`, `render_sheet.py`, and the rig (`rigging.md` 4a). Keep "head" in the head part's name: the rig binds that object rigidly.
