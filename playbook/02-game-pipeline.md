# 02 — Game Pipeline

<!-- CHUNK: game-overview | tiers: S,M,L | est-tokens: 500 -->
<!-- CHUNK: game-assets | tiers: M,L | est-tokens: 800 -->
<!-- CHUNK: game-cutscene-trailer | tiers: M,L | est-tokens: 700 -->
<!-- CHUNK: game-verify | tiers: S,M,L | est-tokens: 400 -->

Goal: a playable game in Godot (Lite/Pro default; Unity/Unreal optional
add-ons the user installs). Higgsfield supplies concept art, key art,
cutscenes, menu loops, and trailer material. It does **not** supply
meshes, rigs, or code (RE §7). Playable truth is verified in the
engine, on the target device where possible.

## Step-by-step

1. **Design lock (free, no key needed).** One-page design: genre,
   core loop, controls (movement/camera/jump/interact; vehicle
   accelerator/brake/steering/handbrake if driving), win/lose, mission
   or level list with an ending, art direction references. Fresh todo
   from this list; tick only with proof (core rule 4).
2. **Character concept (Higgsfield image or existing art).** Soul 2 /
   Soul Cinema batch 4 for options, or reference-image models
   (Flux 2 / Ideogram 4 / Recraft 4.1 / Qwen Image 3, refs ≤8) for
   style-locked variants (RE §2, §7). Lock identity with a reference
   sheet: front / 3-4 / side / full-body, reused as references every
   time. Save sheet + prompt + settings in the project.
3. **Environment concept.** Image model first (16:9, 2k/4k where
   allowed), then image-to-video (Kling 3 / Wan / Seedance) with one
   slow dolly/orbit move for menu backgrounds, loading screens,
   store-page loops (RE §7). Draft 720p; final once.
4. **3D characters and props (tool layer, playbook 04).** Concept sheet
   → Forma blockout (Lite) or Blender model/sculpt (Pro) → UV/texture
   (Higgsfield stills as texture reference only) → rig → animation →
   glTF export → Godot import. Each step ends with a verifiable
   artifact: file + screenshot/render inspected before ticking.
   Never claim a Higgsfield clip is a game-ready model.
5. **Gameplay build (Godot first).** Scaffold project, import assets,
   implement controls/camera/collision/HUD/minimap/missions in small
   verified slices: move → camera → interact → one full mission →
   ending. Run headless checks + a recorded playthrough as proof.
   Unity/Unreal only if the user already has them; Godot is the free
   default and the fallback.
6. **Cutscenes.** Storyboard stills → start+end frames → Kling 3
   Std/Pro (multiShots, sound) or Seedance 2.5 (≤30s, references +
   audio) or Kling O1/O3 first/last-frame for exact pose-to-pose
   (RE §7). One shot per generation; edit shots together outside
   Higgsfield. Camera: one named move per shot (playbook 01 grammar).
7. **Motion transfer.** Kling 3 Motion Control: character still +
   driving video (own gameplay capture or performance reference),
   choose `character_orientation` video/image, keep-original-sound
   on/off (RE §4). Verify the result actually follows the driving
   motion before ticking.
8. **Trailer.** Seedance 2.5 reference-to-video with character/location
   references + audio reference for beat; Extend to lengthen, Edit to
   restyle; 720p drafts, highest allowed resolution only after picture
   lock (RE §7). Download every clip immediately (≥7-day retention).
9. **Package.** Godot export for the target (Windows/Android).
   Verify the exported build launches and the first mission completes
   on the target class of device; report exactly what was tested.
   No "final" label before that (core rule 6).

## Rules specific to games

- Draft cheap, final once — estimate before every submit (01).
- Identity consistency comes from the reference sheet, not Soul ID
  (website-only, RE §6). Same sheet, same Identity block, every shot.
- Generated video is presentation material; gameplay animation comes
  from rigs in Blender/Godot. Do not fake gameplay with a clip.
- If no Higgsfield key/balance: steps 1, 4 (Forma/Godot/Blender),
  5, 9 proceed free; concept/cutscene/trailer generation waits, and
  placeholder art is labelled placeholder.
- Scope: game tasks only inside this connector (core rule 1).
