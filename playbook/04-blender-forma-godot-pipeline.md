# 04 — Forma / Godot / Blender Pipeline

<!-- CHUNK: tools-overview | tiers: S,M,L | est-tokens: 500 -->
<!-- CHUNK: tools-character | tiers: M,L | est-tokens: 800 -->
<!-- CHUNK: tools-export | tiers: S,M,L | est-tokens: 600 -->

The tool layer is where 3D truth lives. Higgsfield makes images/video;
Forma/Blender make meshes; Godot makes the game run (RE §7).

## Tiers and honest limits

- **Forma (Lite, ~1.7MB):** headless modeling — primitives/blockout,
  transforms, simple mesh edits, UV basics, glTF/OBJ export. No
  sculpting, no rigging/animation authoring, no render engine. It is
  not full Blender and must never be described as such.
- **Godot (Lite + Pro, latest stable preinstalled):** default engine,
  free and open source. Project scaffold, asset import, scenes,
  scripting, headless checks, Windows/Android export.
- **Blender (Pro desktop, GPL, ~1.3GB, not Android):** full modeling,
  sculpting, rigging, animation, texture baking, rendering, glTF/FBX
  export. Driven headless (`blender -b --python <script>`) by the
  connector; every op returns an artifact + proof render/screenshot.
- **Unity/Unreal (optional):** user-installed add-ons. Connector
  exports to them and documents import; never bundles or requires
  them. Free alternative is always Godot.

## Character pipeline (step-by-step)

1. **Concept sheet** from playbook 02/03 (front/3-4/side/full-body),
   frozen and saved with prompts/settings.
2. **Blockout:** Forma (Lite) or Blender (Pro) — proportions against
   the sheet, silhouette check from front/side screenshots. Tick only
   after inspecting the screenshots.
3. **Model/sculpt:** Blender Pro for real characters (correct eyes,
   hands, feet, hair as separate geometry/cards). In Lite, Forma
   blockout + Godot-side refinement is the ceiling — say so, and offer
   the Pro path instead of pretending parity.
4. **UV + texture:** unwrap, bake where needed; Higgsfield stills may
   guide palette/texture reference but are not auto-applied game
   textures. Check for mirrored text/signs and stretched UVs in a
   proof render.
5. **Rig:** armature with named bones, skinning weights checked by
   posing (T-pose, walk extremes, crouch) in screenshots.
6. **Animate:** idle/walk/run/jump/interact (+ vehicle enter/exit if
   driving) as separate clips; verify forward motion matches facing
   (no backward-walk), feet plant without skating, hair/cloth move
   independently where the design requires it.
7. **Export:** glTF (Godot default) or FBX (Unity/Unreal) with
   animations; record file path + size. Export existing is not export
   correct — import is the test.
8. **Engine import + verify:** import into Godot, place in a test
   scene, run, screenshot/record. Check scale, orientation, materials,
   animation playback, collision. Only then tick the character done.
9. **Iterate by defect class:** when the user names a defect (mirrored
   sign, plastic trees, crab walk), fix that class everywhere it
   occurs, then show fresh proof — never an old screenshot/video.

## Environment / prop pipeline

Blockout in Forma/Blender → modular kit pieces → UV/texture →
export glTF → Godot scene assembly → collision shapes → lighting pass
→ playthrough screenshot. Generated environment stills (playbook 02)
are mood/composition reference; geometry is built, not generated.

## Connection rules

- Blender connection = headless ops + file exchange (glTF/FBX/OBJ) +
  proof renders. If Blender is absent (Lite/Android), route to Forma
  and state the limit; do not simulate Blender output.
- Every tool op returns: artifact path, size, and proof (render,
  screenshot, import log, or run check). No proof, no tick
  (core rule 4).
- Keep source files (.blend, Forma project, Godot project) in the
  project folder; exports are derived, sources are truth.
- Versions pinned per release (Godot latest stable at packaging time,
  Blender version recorded); record versions in project metadata so
  exports are reproducible.
