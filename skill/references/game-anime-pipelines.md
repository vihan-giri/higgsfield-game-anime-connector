# Game + Anime Pipelines (summary of playbook/02–04)

Full text: `playbook/02-game-pipeline.md`, `03-anime-pipeline.md`,
`04-blender-forma-godot-pipeline.md`, or MCP `playbook_load`.

## Game (Godot default; Unity/Unreal optional user add-ons)

1. Design lock (free): genre, core loop, controls, win/lose, mission/level
   list with an ending, art direction. Fresh todo; tick with proof.
2. Character concept: Soul batch 4 or reference-image models; lock a
   reference sheet (front/3-4/side/full-body), reused as references always.
3. Environment concept still → slow dolly/orbit image-to-video for menu /
   loading loops. Draft 720p, final once.
4. 3D characters/props: sheet → Forma blockout (Lite) or Blender
   model/sculpt (Pro) → UV/texture (Higgsfield stills = reference only) →
   rig → animate → glTF → Godot import. Proof artifact every step. A
   Higgsfield clip is never a game-ready model.
5. Gameplay in Godot slices: move → camera → interact → one full mission →
   ending. Headless checks + recorded playthrough as proof.
6. Cutscenes: storyboard stills → start+end frames → Kling 3 / Seedance
   2.5 / Kling O1-O3; one shot per generation, one camera move per shot.
7. Motion transfer: Kling 3 Motion Control with own gameplay capture.
8. Trailer: Seedance 2.5 reference-to-video (+Extend/Edit); download
   immediately.
9. Package: Godot Windows/Android export; verify launch + first mission
   on the target device class. No "final" before that.
No Higgsfield key: steps 1, 4, 5, 9 proceed free; placeholders labelled.

## Anime (canon first; user script overrides model defaults)

1. Canon lock (free): script, Identity blocks, locations, aspect ratio,
   dialogue/caption policy.
2. Character sheets per character/state (Soul ID is website-only); approve
   visually, freeze, pass as references every shot.
3. Background plates: location image first, reuse as start frame.
4. Shot generation: Identity block verbatim + Motion block (action + one
   camera move); model by input shape; never a start frame on LTX.
5. Camera direction via prompt grammar (see higgsfield-operation.md).
6. Long scenes: Seedance 2.5 Extend/Edit or last-frame chaining; identical
   aspect/resolution/references; download immediately with metadata.
7. Audio in the edit (voice/music/SFX) for control.
8. Assembly + QA: identity drift, limbs/fingers, canon violations, camera
   clarity; one fix per regeneration.
9. Deliver: locked aspect/resolution; report shot count, models, verified
   items, known defects. Unreviewed ≠ final.

## Tool layer (where 3D truth lives)

- Forma (Lite, ~1.7MB): primitives/blockout, transforms, simple edits, UV
  basics, glTF/OBJ export. No sculpting/rigging/animation/render.
- Godot (Lite+Pro): scaffold, import, scenes, headless checks, export.
  Free default; Unity/Unreal are optional and never required/bundled.
- Blender (Pro desktop, ~1.3GB, not Android): model/sculpt/rig/animate/
  bake/render, driven headless (`blender -b --python`); artifact + proof
  render per op.
- Character chain: sheet → blockout (silhouette screenshots) → sculpt
  (correct eyes/hands/feet/hair) → UV/texture → rig (pose checks) →
  animate (forward = facing, feet plant, hair/cloth independent) → glTF
  export (path + size) → Godot import + test scene screenshot. Only then
  tick done. Fix defect classes everywhere; show fresh proof, never old.
- MCP helpers: `tools_detect`, `forma_op`, `godot_project`,
  `godot_import`, `godot_run_check`, `blender_op`, `pipeline_export`,
  `export_checklist` — detect/plan/checklist in this build; they execute
  nothing and install nothing, and say so.
