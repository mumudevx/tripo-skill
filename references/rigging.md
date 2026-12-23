# Rigging and animation: Studio Auto Rig, animations, Godot checks

When to read this: phase 7 (rig + animation), for characters and anything else that must deform; also in phase 3 when the reference shows a character.

## 1. Order (B18)

```
generation -> geometry fixes in Studio (Edit Mesh) -> Retopo to budget (HD route) -> texture
  -> Auto Rig (20) -> animations (presets 0, Text to Motion 20) -> export with skeleton -> local checks
```

- Rig is the last geometry step: skinning happens on the final mesh. Edit Mesh, Retopo and every geometry fix come first. Local Blender fixes on a rigged model are limited to materials and names (`apply_recipe.py` and `normalize.py` refuse rigged inputs, exit 2).
- A model fixed locally can go back to Studio through `Upload 3D Model` in the Rig tool (OBJ/FBX/STL/GLB, up to 150 MB, facing the camera, T- or A-pose); this is how an assembled character (separate head + body) gets rigged.
- Auto Rig refuses a person above about 100,000 triangles: retopologise an HD model first.
- A new texture removes a person's applied animations: texture before rigging, or re-apply the animations afterwards (presets cost nothing again).

## 2. Pose before generation (B6)

A-pose (arms about 40 degrees from the body, elbows slightly bent, hands open and empty, legs slightly apart, clear gaps) or a strict T-pose. The user's 41 sandwich-truck characters were A-pose and rigged with the Mixamo preset; Tripo's tutorials use T-pose for rig-first characters. Held props are always separate models attached in the engine. Image checks: `image-preflight.md` items 6 and 7; prompt rules: `prompting.md` section 3.

## 3. Auto Rig in Studio (20 credits)

Left bar `Rig`:

1. Type `Humanoid` for people; `Other` for animals and other bodies (a non-person in a game is often better as parts moved in code: `generation-planning.md` section 7).
2. Skeleton preset: **Mixamo** (default; Godot's BoneMapper auto-maps Mixamo names, and free Mixamo clips retarget onto it). Others: UE5 Mannequin, Unity Humanoid Compatible, ActorCore, VRM 1.0 Humanoid. Record the choice in `profile.json` `pinned.rig_skeleton`.
3. `Auto Rig`. Check in the viewport: pelvis at the hips, hand and foot joints inside the mesh, finger joints present (P2.0 rigs reach the fingers).

Then export (section 5) and run the local checks (sections 6-8) before spending anything on animations.

## 4. Animations (K9, B16)

Ask every time a rig is done, once, with the routes and their cost. Suggested wording (Turkish):

> Rig tamam. Animasyon nasıl olsun?
> 1. Tripo: hazır kütüphane 0 kredi (idle, walk, run, jump, slash, shoot, hit, cheer ...), metinden hareket (Text to Motion) 20 kredi.
> 2. Godot'da kendi ya da ücretsiz (Mixamo) kliplerini BoneMap ile uyarla: 0 kredi.
> 3. Blender'da basit idle, walk, run, el sallama: 0 kredi.
> Hangisi, hangi animasyonlar?

### 4a. Rig and simple clips in Blender (0 credits)

Default for characters joined or assembled in Blender, and enough for most game NPCs:

`bl.py rig_humanoid.py -- --model <joined.glb> --out-model export/<id>_rigged.glb [--clips idle,walk,run,wave]`

- Needs a person standing on z = 0, facing -Y (`--yaw` turns it), arms free of the body in the front view.
- 22 Mixamo-named bones, no fingers; at most 4 influences; the head part 100% on `Head`; clips `idle-loop`, `walk-loop`, `run-loop`, `wave`, in place, 24 fps.
- Tried on three characters (head + body adult, five-part adult, chibi with a long coat): all passed `rig_accept` with every bone matched by name.
- Read `clips.*.slide_pct` (a planted foot, 0.12 to 0.41 seen) and `sink_pct` (0 to 0.6 seen), then **look**: render each clip from the front, the side and close to the neck and shoulders.
- Wrong joint? Correct it with `--joints` (values from the result's `joints`, in body heights).
- Known limits: a long coat follows a raised arm (the chibi's flap lifts in `wave`), no cloth or finger motion, clips are plain. For acted motion use Studio Auto Rig (20) or Mixamo clips: the bone names already fit.

### Studio presets (free)

`Rig -> Animate`, filter `All`, search each name and click it; **wait until Retargeting finishes before the next click** (other presets are disabled meanwhile; the first can take a couple of minutes). Names confirmed in the library (vibe-gaming 1.3): `idle`, `walk`, `run`, `jump`, `jump_down`, `fall`, `box_01`, `box_02`, `box_03`, `front_kick_01`, `slash`, `shoot`, `hit_to_body_01`, `hit_to_head`, `defeat_02`, `cheer`.

- The name is only a label: `jump` has a long crouch before take-off, `jump_down` is a drop through the air, `fall` is tripping onto the ground, `defeat_02` is being knocked down. Attacks are slower than a game needs: trim or speed them up in Godot.
- Tripo may rename clips on export (`defeat_02` -> `defeat_03`; a Text to Motion clip is named after the start of its description): match by the closest name.

### Text to Motion (20) and Multi-Stage Motion

- One motion per prompt, up to 10 s, written as "<name>: <who> <does what>" (e.g. "dodge: a small courier rolls forward on the ground and gets back up"). Reliable on the ground; a mid-air motion often comes out standing; seated poses come out wrong (keep a seated person's legs posed in code).
- It appears under the AI Animation tab with a new title; after a new texture re-apply it from there (no credits).
- Multi-Stage Motion blends actions into one clip (walk, then jump, then land).
- A specific prop action (playing a guitar, holding a sandwich) is not something Tripo animations do: sandwich-truck's guitar clip came back as an "offer an open hand" gesture with hands 0.52-0.57 m apart, feet drifting 4.8 cm and a hand 8 cm inside the torso. Use Mixamo or hand keys for such clips.

### Known limits (check every clip)

- Tripo animations are the same for every body shape: on big heads, round bellies or thick clothes arms sink into the hips or chest and pass through the head. Measure arm-vertex penetration per frame against the T-pose (a winding-number test), not by eye; fix by turning the upper arm outward at the shoulder just enough, never when the hands are meant to touch the body.
- "Stay in place" can leave the hips ahead of or behind the feet: centre the hips over the clip. Match walk/run playback speed to the real movement speed so feet do not slide.
- Look for foot sliding, sinking feet and loop pops at the seam.

## 5. Export of a rigged model

`Export`: FBX carries skeleton and animations reliably; GLB works for Godot when `glbstat.py` shows the skin and the clips. `Export Skeleton` on (default on: read it), `Number of Animations` -> `Select All` (starts at 0 = none), `Animation stay in Place` on. Check the file kind (upright with an `Armature` root, or Z-up without: `studio-ui.md` section 7). The rig output may carry a stray helper mesh (`Icosphere*`): drop that object, keep the armature, skin and transforms.

## 6. Head weights and accessories (from sandwich-truck, 41 characters)

- **Auto-rigged heads stretch unless the head is rigid.** The first NPC passed every usual measure (65 bones, max 4 influences, normalised) yet only ~64% of the head parts' weight was on `Head`; in a run cycle with the torso leaning and the head level, the face stretched like rubber. Pose tests must include a torso lean with the head held level, or a run cycle. Rule: head parts (face, hair, hat, eyes, beard) carry at most 2% of their weight off `Head`; accessories below the head (scarf, collar, hood) carry no `Head` weight. Fix by binding head parts 100% to `Head` and moving accessories' Head/Neck weight to the top spine bone.
- A head welded to the body in one island needs the check on the surface above a plane through the head joint, not per island.
- Props the auto-rigger binds to the wrong limb (a shoulder bag on the thigh chain, keys on the knee) are made rigid on one bone (`Hips`, `Spine2`).
- Ray-cast the idle pose from the game camera after weight fixes: collar faces bound to `Head` in front of neck skin bound to `Neck` showed as speckles.

## 7. Bone names and the Godot BoneMap

- Older CLI rigs with the `tripo` naming (not a Studio preset) the prior rig had 27 joints and no animations: `tripo::Root`, `tripo::Spine_0`, `tripo::Head_0..2`, `tripo::1_Right_Limb_0..2` (arms), `tripo::0_*_Limb_0..3` (legs) and unnamed `bone_4`, `bone_8`, `bone_20..26`. This is neither Mixamo nor Godot humanoid naming.
- Godot renames `::` to `__` on import: game code refers to `tripo__1_Right_Limb_0`, not `tripo::1_Right_Limb_0`. Bone attachments and scripts must use the Godot spelling.
- Mixamo naming has no root bone; Godot root motion needs one. Check `single_root` in the Godot rig check.

BoneMap for a `spec=tripo` biped onto `SkeletonProfileHumanoid` (Godot spelling; verified headless on grime-does-pay `crew_worker`, rig v2.5-20260210, 2026-11-03: a T-pose source clip raised the left arm and swung the right leg forward on the worker exactly as on the source):

| profile | Tripo bone | note |
|---|---|---|
| Hips | `tripo__Root` | its rest sits on the ground and carries no weights; there is no pelvis bone |
| Spine | `tripo__Head_0` | the torso, despite the name |
| Neck / Head | `tripo__Head_1` / `tripo__Head_2` | |
| LeftShoulder / RightShoulder | `bone_8` / `bone_4` | clavicles; the arms hang off them |
| Left/Right UpperArm, LowerArm, Hand | `tripo__1_<Side>_Limb_0`, `_1`, `_2` | |
| Left/Right UpperLeg, LowerLeg, Foot, Toes | `tripo__0_<Side>_Limb_0`, `_1`, `_2`, `_3` | |
| (unmapped) | `tripo__Spine_0`, `bone_20` to `bone_26` | childless pelvis and torso helpers parented to the root; they follow the hips |

- Chest and UpperChest stay empty (optional in the profile); every required profile bone is mapped.
- The hips rest on the ground, so Normalize Position Tracks scales hip position tracks by about 0: rotations retarget correctly, but hip bob and root motion from a clip are expected to be nearly flat (untested).

### Godot BoneMap retarget (0 credits)

Godot 4 retargets humanoid clips through a `BoneMap` onto `SkeletonProfileHumanoid` in the scene importer (Advanced Import Settings, select the Skeleton3D, Retarget).

- Auto-mapping matches common English bone names; missing, duplicate or badly parented bones show red or magenta. They do not block the import, but the animations will not share correctly.
- Reference pose: T-pose, facing +Z, Y up, no transform on the root node. **Check the facing first:** the `crew_worker` rig faced +X, and Fix Silhouette then opened its arms forward and backward instead of sideways. Rotate the model to face +Z in Blender (rotate and apply on the armature and its meshes, 0 credits) before retargeting.
- Rest Fixer options: **Fix Silhouette** for A-pose models (filter the feet out if needed); **Overwrite Axis** is the key option for sharing animations (it can damage models whose own bone rest matters); **Normalize Position Tracks** stores `motion_scale` from the hips height (less foot sliding); **Apply Node Transform** fixes exports that skipped Apply Transform.
- Remove Tracks, **Unimportant Positions**: keeps position tracks only on root and hips; on for shared animation libraries.
- **Unique Node** on the skeleton keeps track paths working when the hierarchy changes.
- Name looping clips with a `-loop` suffix (start or end of the clip name).
- Godot's BoneMapper auto-mapping is editor-only: the headless check below cannot run it. A hand-written `BoneMap` resource does apply headless: set it in the GLB's `.import` `_subresources` under `"nodes": {"PATH:<path to Skeleton3D>": {"retarget/bone_map": Resource("res://<map>.tres"), "retarget/rest_fixer/fix_silhouette/enable": true}}` and run `godot --headless --import` (delete the cached import first: Godot does not reimport when only the map changed). The skeleton is renamed to `GeneralSkeleton` and its bones to profile names.

## 8. Godot rig acceptance (headless, 0 credits)

```
python3 scripts/godot_place.py rig_accept <project> export/worker_rigged.glb
```

- Output: `skeletons`, `bones`, `single_root`, `max_influences`, `animations`, `bonemap_auto`, `verdict`, `reasons`.
- `verdict: fail` (exit 5) when the skeleton count is not 1, the skeleton has more than one root bone, or a vertex has more than 4 influences.
- `bonemap_auto` is a name heuristic against `SkeletonProfileHumanoid`, not the editor's BoneMapper. It is reported, never judged: a low count is not a failed rig. A Mixamo-preset rig should map nearly every bone; the old `tripo::` rig mapped 3 of 56.
- Textures are discarded for this check (embedded textures crash Godot 4.7.2 headless).


## 9. Costs at a glance (2026-12-05)

| step | credits |
|---|---|
| Auto Rig | 20 |
| preset animation | 0 |
| Text to Motion | 20 |
| re-applying an animation after a new texture | 0 |
| example: rig + idle + walk + run + one custom motion | 20 + 0 + 20 = 40 |

## 10. Open (record each as a lesson when settled)

GLB vs FBX export of a rigged Studio model in Godot 4 (skin, clip names, root); which export resolution keeps the `Armature` root; the Mixamo preset against Godot's BoneMapper auto-mapping on a Studio rig (expected to map fully: check the red bones once); Studio's bone count and influences.
