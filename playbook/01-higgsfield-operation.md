# 01 — Higgsfield Operation

<!-- CHUNK: hf-overview | tiers: S,M,L | est-tokens: 500 -->
<!-- CHUNK: hf-models | tiers: M,L (S: catalog slice only) | est-tokens: 800 -->
<!-- CHUNK: hf-lifecycle | tiers: S,M,L | est-tokens: 700 -->
<!-- CHUNK: hf-camera-grammar | tiers: M,L | est-tokens: 600 -->

Grounding: RE map §1–§8 and `data/catalog.json`. Open Higgsfield is a
BYOK Next.js studio over the Higgsfield platform API, not a model
(RE §1). Official API: base `https://api.higgsfield.ai`, console
`https://open.higgsfield.ai`, docs `https://docs.higgsfield.ai`
(RE §4). Generation needs the user's platform `id:secret` key with
prepaid balance (minimum top-up $5 per official help; failures
refunded; 20 concurrent requests per key — official claims, untested,
RE §4, §8). A Gemini/other LLM key is not a Higgsfield key.

## Model kinds and choosing by input shape (RE §2, §7)

Catalog: 38 models — 8 image, 30 video. Official catalog is 50+ and
newer; treat catalog.json as refreshable data, re-check before use.

- **Prompt-only image:** Soul 2, Soul Cinema (batch 1/4, enhancePrompt,
  720p/1080p). Use for character concept/key art; batch 4 for options.
- **Reference image (≤8 refs):** Flux 2, Grok Imagine 2.0, Ideogram
  4.0, Recraft 4.1, Qwen Image 3, Z-Image Turbo (1k/2k/4k). Use for
  style-locked variants from a reference sheet.
- **Rich video (start/end/reference/video/audio):** Seedance 2.5
  (≤30s, ≤30 refs, ≤10 video, ≤10 audio; Edit/Extend take a source
  video) and Seedance 2.0/Fast/Mini (≤15s, ≤9 refs). Use for cutscenes,
  trailers, long anime scenes, identity-heavy shots.
- **Start/end-frame video:** Kling 3.0 Std/Pro/4K (3–15s, sound,
  cfgScale, multiShots), Kling O1/O3 (first/last-frame only). Use for
  exact pose-to-pose shots.
- **Motion transfer:** Kling 3.0 Motion Control Std/Pro — character
  still (`image_url`) + driving video (`video_url`),
  `character_orientation: video|image`, keep-original-sound option
  (RE §4). Use with own gameplay capture / performance reference.
- **Simple start-frame video:** Wan 3.0/Prime, Wan 2.7/2.6, Flux 3,
  MiniMax H3/Hailuo 2.3, Happy Horse 1.0/1.1, Kling 3.0 Turbo/2.6,
  PixVerse 6 (mostly 4–10s, 720p/1080p). Use for environment loops,
  menu backgrounds, quick tests.
- **Image-to-video only:** DoP (`higgsfield-ai/dop/lite`, preset camera
  moves/VFX on an image), Kling 2.5. No text path — require the image.
- **Reference-to-video only:** Grok Imagine Video 1.5 (≤8 refs, ≤3 video).
- **LTX 2.5 Fast/Pro — quirk:** declares `start≤1` but paths end
  `/fast`/`/pro`, no image path is derived, and a start frame would be
  silently dropped by the known mapper (RE §2). Do not attach a start
  frame to LTX; warn the user; use text prompt only until the real
  endpoint schema is verified.

Settings are allow-lists enforced server-side (aspect ratio,
resolution, duration, audio, batch, enhance-prompt, etc., RE §2).
Validate against catalog.json before submit; unknown keys are dropped
and invalid values throw — never invent a value to "try".

Media roles and caps (RE §1–§2): `start` start frame, `end` end frame,
`reference` reference image, `video` input clip, `audio` input track.
Start fixes composition, references fix identity, end fixes destination
pose. Respect per-model caps exactly.

## Lifecycle: submit → poll → download (RE §3–§5)

1. **Upload (signed flow preferred):** `POST /files/generate-upload-url`
   `{content_type}` → `{upload_url, upload_headers, public_url}`; PUT
   the file to `upload_url` with the returned headers and **no auth
   header**; use `public_url` in the generation body (RE §4). Do not
   use the local studio's Vercel Blob route as the design (separate
   account/token; openly callable route, RE §5). Upload size/type
   limits for the official flow are unknown (RE §8) — on rejection,
   report the platform's error, don't guess.
2. **Estimate** before submit when available; show cost; draft at
   720p/short duration, final once at locked settings (RE §7).
3. **Submit:** `POST /{model-path}` with `Authorization: Key id:secret`
   and the mapped body (prompt + role media URLs + allow-listed
   settings; path variant chosen by attached media — text/image/
   reference/firstLast, RE §4). Response: `request_id`, `status`,
   `status_url`, `cancel_url`. On ambiguous timeout, check status
   before any resubmit — no duplicate spends.
4. **Poll:** `GET /requests/{request_id}/status`, batched across
   in-flight requests, every 4s, 10-minute deadline, tolerate a few
   missed rounds (RE §3). Terminal: `completed | failed | nsfw |
   canceled`. Completed returns `images[].url` or `video.url`.
5. **Cancel** with `POST /requests/{id}/cancel` when the user stops a
   run; merely stopping polling does not cancel (RE §3).
6. **Handle failure** without blind retry: read the reason
   (`body.detail` when present), fix prompt/media/settings, then ask or
   retry once with the fix. Failed generations are refunded per
   official help (RE §4).
7. **Download immediately** to the project folder with metadata
   (model, prompt, settings, request_id, date). Retention ≥7 days only
   (RE §4); history URLs can outlive CDN lifetime (RE §1).
8. **Batch:** up to 4 results per press; Soul models use native
   `batchSize` 1/4 in one request, others submit once per result
   (RE §1). Mind concurrency (20/key claimed) and cost per result.

Key hygiene: key stays server-side / in secure storage; the browser
never calls the generation API; never in client bundle, logs,
localStorage, IndexedDB, or prompts (RE §3, §5).

## Camera grammar (Cinema Studio is website-only)

Cinema Studio 4.0's Director's Panel, 30+ camera movement presets,
lens/aperture/lighting controls, and Soul ID training have no API
endpoint found (RE §6, §8). Teach the vocabulary as prompt grammar
instead — one move per shot; stacking moves degrades control (RE §7):

- Moves: locked-off, slow push-in (dolly in), pull-back reveal, pan,
  tilt, orbit/arc, crane up, tracking, whip pan, crash zoom, dolly
  zoom, handheld, POV, overhead, dutch angle. (Cinema Studio preset
  names — Robot Arm, Helicopter Shot, etc. — are vocabulary, not API
  buttons.)
- Lens feel: 35mm / 85mm / anamorphic; aperture feel f/1.4 shallow vs
  f/11 deep; film feel 35mm/8mm/DV when the look demands it.
- Lighting: name it — golden hour, contre-jour, practicals, neon,
  overcast softbox. Genre/era/tempo words (action/epic/noir; calm/
  dynamic/single shot) steer mood the way Cinema Studio panels do.
- Identity without Soul ID: locked reference sheet (front / 3-4 /
  side / full-body) passed as references on every shot; prompt split
  into Identity block (static: hair, eyes, outfit, proportions) +
  Motion block (action/camera only); one sheet per transformation or
  outfit state (RE §7).
