# Prompting: reference images and text prompts that model well

When to read this: phase 3, whenever a reference image has to be made or remade (in the user's image tool or in Studio's Image tool), and before any text-to-3D step. Checking a finished image is `image-preflight.md`.

The reference decides most of the result. Tripo's tutorials name it the highest-leverage step of the whole pipeline: the mesh and texture inherit every geometric and material cue the image carries, and "a detailed texture cannot fix fused geometry". Credits spent on a better image are always cheaper than a regeneration.

Prompts stay in English (image models follow English best). Everything shown to the user is Turkish.

## 1. Image prompt formula

**subject + key parts and their materials + style + view and staging + exclusions**, in that order.

- **Subject first**, one object: "a wooden treasure chest". Never a scene: "next to a horse and a campfire in a forest" fused a horse into the knight and blurred the rest.
- **Parts with their materials and positions**, prioritising what you would regenerate for if it came out wrong: "a rounded lid, two dark iron bands, a single brass lock centered on the front panel". Name counts and positions ("four visible wheels, standing on all four wheels"); a part that is not named may be missing.
- **Assign materials to parts**: "a black iron frame and frosted glass panels", not "made of iron and glass". Say "matte wooden planks" when wood comes out shiny like metal.
- **Describe the model, not the render**: surfaces and parts stay with the model ("brushed steel helmet with fine scratches"); rim light, glow and dramatic lighting do not and get baked in as paint.
- **Intended use as visible shape**: "flat base so it stands on a shelf", "standing upright" (a barrel came out lying down without it), "clear opening, straight vertical outer ends" for a modular arch.
- **A shared style sentence** for every asset of a project, copied word for word (store it in the profile's `art_style` or a project lesson): e.g. "stylized hand-painted game prop, chunky proportions, saturated colors". Adding the same phrase to two props changes both the same way.
- **Staging for 3D** at the end: "single isolated object, centered, whole object in frame with margin, on a plain white (or light gray) background, soft even studio lighting, no cast shadows, no ground, no text". Geometric cues ("orthographic 3/4 front view", "neutral light gray background", "soft studio lighting") gave cleaner geometry than decorative wording.
- **Exclusions**: first say what you want in the place ("empty hands"); then exclusions ("no weapon, no cape, no base, no background, no text, no logos, no lettering"). Unwanted symbols and letters are a common slip: "blank sign panel, no letters".
- Keep it short: every prompt in Tripo's guide is under 200 characters for props; the Studio box takes 1,000. Hero prompts are longer because they carry materials and small details.
- Iterate one change at a time and compare from the same angle.

## 2. What a good 3D reference looks like

- One object, plain flat background, even neutral light, no cast shadows or strong highlights (they bake into the texture and into the shape).
- The object fills 70-90% of the frame; at least 1K on its long side (`LOW_RES` below 768 px).
- Front or 3/4-front view for single-image input; true orthographic views for multiview.
- Clear silhouette, no occlusion: hidden parts are guessed and come out as lumps. No heavy shadow that hides form, no ambiguous detail.
- Remove floating extras first (halo, birds, a tag on the floor): HD models rebuild everything in frame.
- Glass and see-through parts drawn opaque; thin parts drawn thicker than real, with clear gaps.
- Details on the side the camera sees most (the back of a vehicle the player follows), described as part of one view of one object. **Never ask for a back view or several views in one image**: "on the back: ..." made the image model draw the hero twice in all eight pictures. A picture showing the subject twice is rejected.
- Hidden or interior surfaces that will be seen (a lid that opens): show them, e.g. the lid partly open, or add a view from above.

## 3. Characters

From the user's sandwich-truck cast (41 Tripo characters) and Tripo's tutorials:

- **Pose**: A-pose with arms about 40 degrees from the body, elbows slightly bent, fingers separated, legs slightly apart, clear gaps between arms, legs and body; or a strict T-pose. Front view, full body, head to toe with margin. Decide the pose before generating.
- **Hands empty and touching nothing.** Anything that touches an arm or hand is welded to it and the surface behind it is never modelled (a shoulder bag under the hand tore open when the arm lifted). Weapons, tools and held props are separate models, attached in the engine.
- **Accessories on the back or flat on the chest**, never at the hip, on a forearm or in a hand. At most one bag; not every character gets the same bedroll because one reference had it.
- **Nothing loose** that would flap or stick out: long scarves, capes, long hair strands, bandana tails, strings, wires. Ask for "a few thick smooth locks, no loose strands".
- **A visible neck** and nothing past the shoulder line: a head fused into the shoulders fails the head-weight check (two sandwich-truck regenerations).
- **Proportions for rigging** (vibe-gaming playbook): head no more than a third of the height, arms reaching mid-thigh, body no wider than the shoulders.
- State the skin tone twice when it matters (it drifted ~15% more saturated once); put glasses at eye level.
- Keep one face per character ("a face of its own"); one style reference image (an approved character's head crop) carries the cast's look.
- Design-sheet prompts that worked for H3.5 heroes: "Full body 3D character design sheet of <who>, standing in a strict symmetrical T-pose, arms extended straight out horizontally, legs slightly apart, front view, <clothes with materials>, neutral even studio lighting, clean solid background, orthographic view".
- Several characters in one style from sketches (kokushin's 20 NPCs): a person checks the front/side/back sketches before any credit; draw horizontal lines so heights match across the three views (sketches that did not line up gave broken models); a second AI, not the one that drew them, reviews every outfit.

## 4. Props and parts

- Props: one object, the use stated as shape, the shared style sentence, staging. Generate the prop alone, never as a small object in a bundle.
- Movable parts in one image: each part a main colour of its own and a visible gap between parts; a central body clearly its own piece. Keep the list to 6 parts or fewer.
- Modular pieces: "straight vertical outer ends, flat base", decoration "confined to the front face".
- Length-variable parts (cables, ropes between things, long rails) are built locally, not generated.

## 5. Colour versions and styles

- A texture prompt repaints the whole model: describe the whole object with every colour.
- An "own image" style is a close-up swatch of the material (colours and surface), with no creature or object in it: a one-line material description produced ice dragons.

## 6. Text-to-3D troubleshooting (when a generation misses)

Rotate the model and find the first detail that differs from the intent; change only the words for that detail and regenerate (or Edit Mesh when it is local):

| result | change |
|---|---|
| part on the wrong side | add its position: "a single brass lock centered on the front panel" |
| wood looks like metal | "matte wooden planks with dark iron bands" |
| part missing | name it with count and position: "four visible wheels, standing on all four wheels" |
| several objects | remove the scene; one subject; combine in the engine |
| an accessory sticks out | describe the area ("empty hands, plain belt"), then exclusions |
| prop lies down | "standing upright", check where it touches the ground |
| faceted, low-poly-looking surface on HD | denoise the reference; retry (intermittent) |
| fine detail missing | cleaner, larger reference; higher polycount; Ultra Mesh Quality |
| shadows baked into the shape | relight the reference evenly (Edit Image) |
