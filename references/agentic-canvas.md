# Agentic Canvas: when it pays, how to drive it

When to read this: before any step on `https://studio.tripo3d.ai/canvas`. The 3D Workspace stays the default; the canvas is the exception below. Which character route to take is in `modular-characters.md`.

Everything here was measured on 2026-12-23 with three canvases (two modular characters, one prop set). The canvas is marked Beta: check labels before trusting them.

## 1. Use it or not

| job | canvas? | why |
|---|---|---|
| reference images: concept, multi-view, head from the full body, part images | **yes** | 0 credits (20 to 120 shown struck through), results chain into each other |
| a set of small props in one style | **yes** | one sheet image -> Cutout -> one mesh + texture each; four props matched and cost 110 each, the same as in the Workspace |
| parts that must be swapped in the game (outfits, hair, armour) | yes, for the **parts** | Element Extraction gives clean closed parts from one picture |
| assembling those parts with AI 3D Lab | **not as a finished result** | both one-shot assemblies failed (section 5); place the parts in Blender |
| one character with a good face | no | head + body in the Workspace: 220 credits against 719 and 825 |
| one prop | no | same price, more steps |

## 2. Map

- Project `/canvas/projects/<uuid>`, template `/canvas/templates/<uuid>`. Cloning a template is free and shows Tripo's own settings and prompts (`canvas_nodes.js` reads them).
- Add Node: Upload; Generate Image, Element Extraction, Cutout, Multi-view; HD Model, Smart Mesh, Segmentation, Retopology, Smart UV, Texture Generation, PBR, Rigging, Animation; Generative Node (AI 3D Lab: free instruction plus connected references).
- Templates worth reading: Modular Game Character Assembly, Multi-View Game Character and Weapon Set, Game Asset Iteration, Modular Asset Generation.

| node | credits |
|---|---|
| Generate Image, Multi-view, Element Extraction, Cutout, Smart UV | 0 (a sale: read the button) |
| Smart Mesh | 100, for 1, 2 or 4 generations |
| Texture Generation 2K | 10 |
| AI 3D Lab | **no price before the run** (the button says 0); 75 and 69 charged. The node shows `Last compile · N credits` afterwards |

## 3. Drive the Agent

The chat panel builds and runs the nodes. Rules that saved a run:

1. **Mode `Control`**, never `Auto`: it stops for a confirmation before each step.
2. **Watch the money yourself.** The Agent cannot see prices; "stop if it is not free" makes it lock up. Say "I explicitly allow these steps even if they cost credits", and check the balance at every confirmation (`canvas_wait.js`). Set a balance floor before starting and stop at it.
3. **One kind of paid work per message.** Ask for meshes only; when they are done, ask for textures. "No texture" for the mesh step and "then texture them" in one message made it refuse twice, and an explanation did not help. A new message starting "Forget the earlier constraints. New task:" did.
4. Write each step with its count and settings ("one Smart Mesh P2.0 per part image, Triangle, polycount 3000, 1 generation"), then "each exactly once", then "Then stop."
5. It sometimes proposes work nobody asked for (redo an extraction that is right). Refuse it.
6. A vague question ("How far do you want to take this?") waits for an answer: pick the option, then `Continue`.
7. A failed node is not charged. `Run Again` repeats only that node and needs a real mouse click. When one texture fails three times, the mesh is the problem: make a new mesh, do not retry.
8. **Read its closing report.** It named both bad assemblies itself ("forearm ends are exposed", "scalp coverage is incomplete").
9. Clicking a node attaches it to the chat box: remove the chip (`Remove`) before sending.

Several canvases can run side by side in tabs of your own. They share one balance: book the cost per node, not from the balance difference.

## 4. Look at images and export models

- Thumbnails are 600 px. `canvas_images.js` returns the signed full-size URL of each image node.
- Model: click the node, `Preview` (it appears only on the selected node), `Export`, GLB, 2K. The preview also shows the triangle count. An untextured mesh has no Texture Resolution row.
- The canvas passes the polycount on correctly: 3000 gave 2,799 to 3,128, 8000 gave 8,167, 12000 gave 12,439.
- An assembly exports as one GLB with one mesh and one 2K material per part (12 to 13 MB), facing +X, parts named `Mesh_0..n` whatever names were asked for.

## 5. AI 3D Lab assembly: what came out

Input: five textured parts, a full-body guide mesh, the original image, and an instruction naming every overlap. One run each.

| character | result |
|---|---|
| adult courier | head, jacket, trousers and boots about right; both forearms beside the sleeves, not in them; neck skin through the collar |
| chibi alchemist | both hands behind the coat, off the sleeves; hair too small, bare skull at the back; neck through the coat |

**Do not run it again.** Assembled by hand in Blender the same courier parts gave the best clothing of all routes. The canvas is for part images, part meshes and prop sets; stop there, export the parts, and go on with `assemble_parts.py` (`modular-characters.md` 5). When the Agent offers to assemble, answer that the parts are final.
