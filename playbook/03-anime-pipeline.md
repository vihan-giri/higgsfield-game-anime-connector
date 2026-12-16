# 03 — Anime Pipeline

<!-- CHUNK: anime-overview | tiers: S,M,L | est-tokens: 500 -->
<!-- CHUNK: anime-consistency | tiers: M,L | est-tokens: 700 -->
<!-- CHUNK: anime-scene | tiers: M,L | est-tokens: 800 -->
<!-- CHUNK: anime-finish | tiers: S,M,L | est-tokens: 400 -->

Goal: finished anime shots/episodes assembled from generated clips,
with locked character identity and directed camera work. Canon first:
the user's script/character rules override model defaults — if the
script says a power never activates in episode 1, no prompt may
activate it.

## Step-by-step

1. **Canon lock (free).** Episode script, character list with static
   Identity blocks (hair, eyes, outfit, proportions, signature items),
   location list, aspect ratio (e.g. 16:9), dialogue/language plan,
   caption policy (only if the user wants captions). Fresh todo from
   the shot list; tick only with proof.
2. **Character sheets (identity without Soul ID).** Soul ID training is
   website-only, no API endpoint found (RE §6, §8) — so build a locked
   reference sheet per character/state: front / 3-4 / side /
   full-body, one sheet per transformation or outfit. Generate with
   Soul 2/Soul Cinema or reference-image models (refs ≤8), approve
   visually, freeze the sheet. Every later shot passes the sheet as
   references (Seedance 2.5 ≤30 refs; Grok Imagine Video ≤8; image
   models ≤8, RE §2).
3. **Background plates.** Location as image first (16:9, 2k/4k where
   allowed), approve composition, reuse the plate as start frame so
   layout is fixed before motion (RE §7).
4. **Shot generation.** Per shot: Identity block (static, copied
   verbatim) + Motion block (action + one camera move only). Choose
   model by input shape (playbook 01): start+end frames for
   transformation/impact pose (Kling 3 Std/Pro, Kling O1/O3
   first/last); Seedance 2.5 for reference-heavy or ≤30s shots;
   simple start-frame models (Wan, PixVerse, Kling Turbo) for quick
   tests. LTX: never attach a start frame (silently dropped, RE §2).
5. **Camera direction (prompt grammar).** One move per shot —
   locked-off, slow push-in, pull-back reveal, pan, tilt, orbit,
   crane up, tracking, whip pan, crash zoom, dolly zoom, handheld,
   POV, overhead, dutch angle — plus lens feel (35mm/85mm/anamorphic),
   lighting (golden hour, contre-jour, practicals), tempo (single
   shot vs cuts). Cinema Studio preset names are vocabulary only;
   there is no preset API (RE §6–§7).
6. **Long scenes.** Chain Seedance 2.5 Extend/Edit, or last frame of
   clip N as start frame of clip N+1. Keep aspect, resolution, and
   identity references identical across the chain. Download every
   clip immediately with metadata (retention ≥7 days, RE §4).
7. **Audio.** Native audio options exist on Seedance/Kling and others,
   but plan separate voice/music/SFX in the edit for control; there is
   no standalone audio model in the catalog (RE §7). Dialogue language
   and voice character follow the canon lock, not model defaults.
8. **Assembly and QA.** Edit shots in order; check every clip for
   identity drift (face/hair/outfit vs sheet), extra limbs/fingers,
   canon violations, camera-move clarity. Regenerate failed shots
   with one fix at a time; do not blind-retry (RE §7). Proof = the
   assembled file inspected start to finish, not a status message.
9. **Deliver.** Export at the locked aspect/resolution; report shot
   count, models used, what was verified, and known defects plainly.
   Never label an unreviewed assembly final.

## Rules specific to anime

- Consistency is a process, not a feature: same sheet + same Identity
  block + same references, every shot. Drift is fixed by regenerating
  with stronger references, not by hoping.
- Draft 720p/short, estimate before submit, final once (playbook 01).
- If no Higgsfield key/balance: canon, sheets from existing art, shot
  list, and prompts are prepared free; generation waits and is
  reported as waiting — never simulated with fake clips.
- Scope: anime tasks only inside this connector (core rule 1).
