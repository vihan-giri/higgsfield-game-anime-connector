# Higgsfield Reverse-Engineering Map — for the free game+anime connector

Date: 2026-12-16. Scope: Deliverable A only. Sources are (1) the local Open
Higgsfield source at `~/workspace/projects/open-higgsfield` (read directly),
and (2) public Higgsfield pages fetched as text via search/open (no login, no
live-browser visit, no key, no spend). Machine-readable catalog:
`~/workspace/projects/higgsfield-connector/data/catalog.json`.

**Honest frame first.** Nothing here bypasses a paywall or credits, logs into
Higgsfield, or changes Higgsfield server code. The connector can be free; Higgsfield
generation itself still needs a paid platform/API key with balance (Vihan has
none today). A Gemini/other LLM key does not work as a Higgsfield key.

## 1. What the local Open Higgsfield actually is

A Next.js 16 / React 19 studio (one page, `src/app/page.tsx`) that is a
**bring-your-own-key front end over the Higgsfield platform API**, not a model
itself. Verified from source + its README:

- One composer for Image + Video; searchable model picker; `Cmd/Ctrl+Enter` submits.
- **38 models in the bundled catalog: 8 image, 30 video** (counted by compiling
  the catalog and serializing `MODELS`; see Evidence). This is a subset of the
  official API catalog, which Higgsfield publicly describes as 50+ models.
- Per-model settings rail rendered from the catalog allow-list only (aspect
  ratio, resolution, duration, audio, batch, enhance-prompt, etc.). No parallel
  hardcoded settings list in the UI.
- Media inputs by **role** with per-model caps: `start` (start frame), `end`
  (end frame), `reference` (reference image), `video` (input clip), `audio`
  (input track). Asset picker attaches from uploads library or finished runs.
- Batch: up to 4 results per press. Soul models carry a native `batchSize`
  (1 or 4, one request returns that many); every other model is submitted once
  per result.
- Gallery scopes Image / Video / Assets / Favorites; masonry grid; per-tile
  reuse (restores model+settings+prompt), favorite, delete, select; viewer with
  prompt copy, resolved settings, download, Recreate; bulk download/favorite/
  delete; 6-second undo; starter-prompt empty states.
- History persists in browser IndexedDB (60 records; favorites never age out).
  Result URLs are platform CDN URLs, so old history can outlive CDN lifetime.
  Official API docs say generated files stay available at least 7 days — the
  connector must download outputs to user storage promptly.
- Failed / NSFW / canceled runs become failed tiles with reason + retry.
- No camera-preset library, no Soul ID training UI, no Cinema Studio Director's
  Panel in this local studio. Those are higgsfield.ai product features (see §7);
  here, camera work is expressed in the prompt text and via start/end/reference
  media. The connector playbook must therefore teach prompt-level camera
  direction, not pretend preset buttons exist in this API surface.

## 2. Full model catalog (from source, verified)

Settings are allow-lists enforced server-side. Media roles show caps.
Platform path is appended to the API base URL on submit; which variant is used
depends on attached media (see §4).

| id | name | kind | media roles (caps) | settings allow-list (default) | platform path(s) |
|---|---|---|---|---|---|
| `soul-2` | Soul 2 | image | — prompt only | aspectRatio=9:16/16:9/4:3/3:4/1:1/2:3/3:2 (def 1:1); resolution=720p/1080p (def 720p); batchSize=1/4 (def 1); enhancePrompt=bool (def false) | text: `higgsfield-ai/soul/v2/standard` |
| `soul-cinema` | Soul Cinema | image | — prompt only | aspectRatio=9:16/16:9/4:3/3:4/1:1/2:3/3:2 (def 1:1); resolution=720p/1080p (def 720p); batchSize=1/4 (def 1); enhancePrompt=bool (def false) | text: `higgsfield-ai/soul/cinema` |
| `seedance-2.5` | Seedance 2.5 | video | start≤1, end≤1, reference≤30, video≤10, audio≤10 | aspectRatio=16:9/4:3/1:1/3:4/9:16/21:9 (def 16:9); duration=4–30 (def 5); resolution=480p/720p (def 720p); generateAudio=bool (def true); outputFormat=mp4/mov (def mp4) | text: `bytedance/seedance-2.5/text-to-video`, image: `bytedance/seedance-2.5/image-to-video`, reference: `bytedance/seedance-2.5/reference-to-video` |
| `seedance-2.5-edit` | Seedance 2.5 Edit | video | video≤1, reference≤30, audio≤10 | resolution=480p/720p (def 720p); generateAudio=bool (def true); outputFormat=mp4/mov (def mp4) | reference: `bytedance/seedance-2.5/video-edit` |
| `seedance-2.5-extend` | Seedance 2.5 Extend | video | video≤1, reference≤30, audio≤10 | duration=4–30 (def 5); resolution=480p/720p (def 720p); generateAudio=bool (def true); outputFormat=mp4/mov (def mp4) | reference: `bytedance/seedance-2.5/video-extend` |
| `seedance-2` | Seedance 2.0 | video | start≤1, end≤1, reference≤9, video≤3, audio≤3 | aspectRatio=16:9/4:3/1:1/3:4/9:16/21:9 (def 16:9); duration=4–15 (def 5); generateAudio=bool (def true); resolution=480p/720p/1080p/4k (def 720p) | text: `bytedance/seedance-2.0/text-to-video`, image: `bytedance/seedance-2.0/image-to-video`, reference: `bytedance/seedance-2.0/reference-to-video` |
| `seedance-2-fast` | Seedance 2.0 Fast | video | start≤1, end≤1, reference≤9, video≤3, audio≤3 | aspectRatio=16:9/4:3/1:1/3:4/9:16/21:9 (def 16:9); duration=4–15 (def 5); generateAudio=bool (def true); resolution=480p/720p (def 720p) | text: `bytedance/seedance-2.0/fast/text-to-video`, image: `bytedance/seedance-2.0/fast/image-to-video`, reference: `bytedance/seedance-2.0/fast/reference-to-video` |
| `seedance-2-mini` | Seedance 2.0 Mini | video | start≤1, end≤1, reference≤9, video≤3, audio≤3 | aspectRatio=16:9/4:3/1:1/3:4/9:16/21:9 (def 16:9); duration=4–15 (def 5); generateAudio=bool (def true); resolution=480p/720p (def 720p) | text: `bytedance/seedance-2.0/mini/text-to-video`, image: `bytedance/seedance-2.0/mini/image-to-video`, reference: `bytedance/seedance-2.0/mini/reference-to-video` |
| `kling-3-turbo` | Kling 3.0 Turbo | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=3–15 (def 5) | text: `kling-video/v3.0-turbo/text-to-video`, image: `kling-video/v3.0-turbo/image-to-video` |
| `kling-3-std` | Kling 3.0 Standard | video | start≤1, end≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); duration=3–15 (def 5); sound=bool (def true); cfgScale=0–1 (def 0.5); multiShots=bool (def false) | text: `kling-video/v3.0/std/text-to-video`, image: `kling-video/v3.0/std/image-to-video` |
| `kling-3-pro` | Kling 3.0 Pro | video | start≤1, end≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); duration=3–15 (def 5); sound=bool (def true); cfgScale=0–1 (def 0.5); multiShots=bool (def false) | text: `kling-video/v3.0/pro/text-to-video`, image: `kling-video/v3.0/pro/image-to-video` |
| `kling-3-4k` | Kling 3.0 4K | video | start≤1, end≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); duration=3–15 (def 5); sound=bool (def true); cfgScale=0–1 (def 0.5); multiShots=bool (def false) | text: `kling-video/v3.0/4k/text-to-video`, image: `kling-video/v3.0/4k/image-to-video` |
| `kling-3-motion-std` | Kling 3.0 Motion Control | video | start≤1, video≤1 | keepOriginalSound=bool (def true); characterOrientation=video/image (def video) | reference: `kling-video/v3/motion-control/std` |
| `kling-3-motion-pro` | Kling 3.0 Motion Control Pro | video | start≤1, video≤1 | keepOriginalSound=bool (def true); characterOrientation=video/image (def video) | reference: `kling-video/v3/motion-control/pro` |
| `flux-2` | Flux 2 | image | reference≤8 | aspectRatio=auto/1:1/4:3/3:4/16:9/9:16 (def 1:1); resolution=1k/2k/4k (def 1k) | text: `flux-2-pro` |
| `grok-imagine-2` | Grok Imagine 2.0 | image | reference≤8 | aspectRatio=auto/1:1/4:3/3:4/16:9/9:16 (def 1:1); resolution=1k/2k/4k (def 1k) | text: `xai/grok-imagine-image-2.0` |
| `ideogram-4` | Ideogram 4.0 | image | reference≤8 | aspectRatio=auto/1:1/4:3/3:4/16:9/9:16 (def 1:1); resolution=1k/2k/4k (def 1k) | text: `ideogram/v4.0` |
| `recraft-4.1` | Recraft 4.1 | image | reference≤8 | aspectRatio=auto/1:1/4:3/3:4/16:9/9:16 (def 1:1); resolution=1k/2k/4k (def 1k) | text: `recraft/v4.1/text-to-image` |
| `qwen-image-3` | Qwen Image 3 | image | reference≤8 | aspectRatio=auto/1:1/4:3/3:4/16:9/9:16 (def 1:1); resolution=1k/2k/4k (def 1k) | text: `alibaba/qwen-image-3/text-to-image` |
| `z-image-turbo` | Z-Image Turbo | image | reference≤8 | aspectRatio=auto/1:1/4:3/3:4/16:9/9:16 (def 1:1); resolution=1k/2k/4k (def 1k) | text: `z-image/turbo` |
| `wan-3` | Wan 3.0 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `alibaba/wan-3.0/text-to-video`, image: `alibaba/wan-3.0/image-to-video` |
| `wan-3-prime` | Wan 3.0 Prime | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `alibaba/wan-3.0-prime/text-to-video`, image: `alibaba/wan-3.0-prime/image-to-video` |
| `wan-2.7` | Wan 2.7 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `wan/v2.7/text-to-video`, image: `wan/v2.7/image-to-video` |
| `wan-2.6` | Wan 2.6 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `wan/v2.6/text-to-video`, image: `wan/v2.6/image-to-video` |
| `flux-3` | Flux 3 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `blackforestlabs/flux-3/text-to-video`, image: `blackforestlabs/flux-3/image-to-video` |
| `minimax-h3` | MiniMax H3 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `minimax/h3/text-to-video`, image: `minimax/h3/image-to-video` |
| `minimax-hailuo-2.3` | MiniMax Hailuo 2.3 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `minimax/hailuo-2.3/standard/text-to-video`, image: `minimax/hailuo-2.3/standard/image-to-video` |
| `happy-horse-1` | Happy Horse 1.0 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `alibaba/happy-horse/text-to-video`, image: `alibaba/happy-horse/image-to-video` |
| `happy-horse-1.1` | Happy Horse 1.1 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `alibaba/happy-horse/v1.1/text-to-video`, image: `alibaba/happy-horse/v1.1/image-to-video` |
| `kling-2.6` | Kling 2.6 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `kling-video/v2.6/pro/text-to-video`, image: `kling-video/v2.6/pro/image-to-video` |
| `kling-2.5` | Kling 2.5 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | image: `kling-video/v2.5-turbo/standard/image-to-video` |
| `kling-o3` | Kling O3 | video | start≤1, end≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | firstLast: `kling-video/o3/first-last-frame` |
| `kling-o1` | Kling O1 (Omni) | video | start≤1, end≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | firstLast: `kling-video/omni/first-last-frame` |
| `ltx-2.5-fast` | LTX 2.5 Fast | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `lightricks/ltx-2.5/text-to-video/fast` |
| `ltx-2.5-pro` | LTX 2.5 Pro | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `lightricks/ltx-2.5/text-to-video/pro` |
| `grok-imagine-video-1.5` | Grok Imagine Video 1.5 | video | reference≤8, video≤3 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | reference: `xai/grok-imagine-video/v1.5/reference-to-video` |
| `pixverse-6` | PixVerse 6 | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | text: `pixverse/v6/text-to-video`, image: `pixverse/v6/image-to-video` |
| `dop` | DoP | video | start≤1 | aspectRatio=16:9/9:16/1:1 (def 16:9); resolution=720p/1080p (def 720p); duration=4–10 (def 5) | image: `higgsfield-ai/dop/lite` |

Catalog design notes (source: `catalog/types.ts`, `defaults.ts`, `tokens.ts`):

- `ModelEntry = { id, surface, label, roles, settings, paths? }`. Adding an
  entry makes it appear in the picker with its settings rail and roles; no
  studio changes needed. This is exactly the shape the connector should reuse.
- Shared factories: `imageModel()` = reference≤8, aspect
  auto/1:1/4:3/3:4/16:9/9:16, resolution 1k/2k/4k. `videoModel()` = aspect
  16:9/9:16/1:1, resolution 720p/1080p, duration 4–10s. `t2v(path)` derives the
  image-to-video path by replacing a trailing `/text-to-video`.
- Custom entries: Soul 2 / Soul Cinema (prompt-only in this catalog, batch
  1/4, enhancePrompt), Kling 3 family (duration 3–15, sound, cfgScale 0–1,
  multiShots; Motion Control takes start image + driving video), Seedance
  2.0/2.5 families (richest inputs: references + video + audio; 2.5 up to
  30s, 30 references, 10 video, 10 audio; Edit/Extend take a source video).
- **Quirk found:** LTX 2.5 Fast/Pro paths end in `/fast` and `/pro`, so `t2v()`
  derives no image path. They declare `start≤1` but the shared mapper's text
  branch only forwards reference images — a start frame would be silently
  dropped. Recorded as-is in catalog.json; connector should either fix the
  mapping after verifying the real endpoint schema or warn.
- DoP and Kling 2.5 are image-to-video only (no text path); Kling O1/O3 are
  first/last-frame only; Grok Imagine Video 1.5 is reference-to-video only.
  With no media attached, the shared mapper still falls back to the
  image/reference/firstLast path with a prompt-only body — whether the platform
  accepts that is unverified without a key.

## 3. Generation lifecycle

```
compose (prompt + media by role + settings)
  -> assemblePlane()            src/generation/plane.ts
  -> submitGeneration(plane)    server action, src/generation/actions.ts
       getModel + parseSettings (allow-list validation)
       toPlatform(plane)        -> { path, body }   src/generation/to-platform.ts
       POST {HF_API_BASE_URL}/{path}   Authorization: Key id:secret
       <- { request_id, status, status_url, cancel_url }
  -> watchRequest(requestId)    src/generation/poll.ts
       batched status poll every 4s, 10-minute deadline, 3 missed rounds max
       GET /requests/{request_id}/status
       terminal: completed | failed | nsfw | canceled
       completed -> images[].url  or  video.url
  -> history tile (IndexedDB), download / reuse / favorite
```

Details that matter for the connector:

- The browser never calls the generation API. Next.js server actions are the
  only caller, so the key stays server-side. Official docs say the same:
  never call the API from browser/mobile code, the secret would be extractable.
- Polling is batched: all in-flight request ids go in one server action per
  4s round (Next dispatches server actions serially per client, so per-run
  polling would queue ahead of submits). Per-request errors are isolated so one
  failure does not lose the others. Reload re-attaches watches to running rows.
- No cancel call in the local studio, even though submit returns `cancel_url`
  and official docs document `POST /requests/{id}/cancel`. Connector should add
  cancel; stopping polling does not cancel (and presumably does not stop billing
  risk) on the platform.
- No webhook, no cost-estimate call, no idempotency key in local code.
  Official API surface includes an estimate endpoint and webhooks (per public
  docs/help pages); connector should use estimate-before-submit to protect a
  user's balance and show cost before spending.
- Errors: non-2xx becomes `PlatformError(status, body)`; message from
  `body.detail` if present. Missing key throws `MissingCredentialsError` and
  the UI opens the key modal instead of failing silently.

## 4. API surface and request mapping

Local client (`src/generation/platform.ts`) implements exactly two calls:

- `POST /{model-path}` JSON body -> queued generation.
- `GET /requests/{request_id}/status` -> status + media URLs.

Model-path validation: `/^[a-z0-9][a-z0-9._/-]*$/i`, no `..`.

Body mapping (`to-platform.ts`) — the connector's translation layer:

- Shared mapper (`mapByPaths`, 24 models): body = `prompt` + `aspect_ratio` /
  `resolution` / `duration` when present. Path choice priority:
  firstLast (if start or end attached; `first_frame_url`/`last_frame_url`) >
  image (start attached; `image_url`, optional `last_image_url`) >
  reference (refs/videos attached; `image_urls`/`video_urls`) >
  text (refs forwarded as `image_urls`) > bare fallback path.
- Soul: `prompt, batch_size (number), resolution, aspect_ratio, enhance_prompt`.
- Kling 3 Turbo: text vs image path by start frame; aspect only on text path.
- Kling 3 Std/Pro/4K: `sound: "on"/"off"`, `duration`, `cfg_scale`,
  `multi_shots`; image path adds `image_url` + optional `last_image_url`,
  text path adds `aspect_ratio`.
- Kling 3 Motion Control: `image_url` (character) + `video_url` (driving
  motion), `keep_original_sound: "yes"/"no"`, `character_orientation:
  video|image`. This is the motion-transfer pattern: still character + reference
  performance video.
- Seedance: start frame -> image-to-video (`image_url`, `end_image_url`);
  else refs/videos/audios -> reference-to-video (`image_urls`, `video_urls`,
  `audio_urls`, aspect); else text-to-video. Edit/Extend: source `video_url`
  plus reference/audio arrays; Extend adds duration, Edit does not.

Official public API (docs/help, fetched as text):

- Base `https://api.higgsfield.ai`; console/keys at `https://open.higgsfield.ai`;
  docs at `https://docs.higgsfield.ai` (llms.txt index linked from quick start).
- Auth `Authorization: Key <complete copied key>` (id:secret pair; shown once
  at creation; creating a key unlocks 20 concurrent requests).
- Submit/poll/cancel as above; terminal statuses match local code exactly.
- **Uploads differ:** official flow is `POST /files/generate-upload-url`
  `{content_type}` -> `{upload_url, upload_headers, public_url}`, browser PUTs
  the file to `upload_url` with returned headers and no auth header, then uses
  `public_url`. The local studio instead uploads to Vercel Blob (see §5).
  Connector should prefer the official signed-upload flow (no separate storage
  token/account needed).
- Billing: API is a separate product from higgsfield.ai subscription/credits.
  Prepaid USD balance, minimum top-up $5, funds expire after 1 year, video
  priced per second, images per image (DoP per generation), failed generations
  refunded, estimate endpoint returns cost before running. Python
  (`higgsfield-client`) and TypeScript (`@higgsfield/client`) SDKs exist.
- 50+ models in official catalog vs 38 bundled locally; explore page already
  shows newer entries (e.g. Kling 4.x, Happy Wan, MAGI-2) not in local catalog.
  Connector catalog must be refreshable, not frozen at these 38.

## 5. Credentials, upload, polling flows (local studio)

Credentials (`credentials.ts`, `actions.ts`, `key-modal.tsx`):

- Modal: password input, paste `id:secret`; save/replace/remove; error inline.
- Server action stores JSON `{apiKey}` in an **httpOnly cookie** `api_key`,
  SameSite=Lax, Secure in production, 30-day max age. Validation is only
  "contains a colon with non-empty sides" — saving does not prove the key is
  valid or funded. First real submit is the validity test.
- `hasPlatformCredentials()` only reports presence for the topbar lamp.
- API base URL comes from server env `HF_API_BASE_URL` (official value:
  `https://api.higgsfield.ai`). Missing env = hard error on submit/poll.
- Connector lesson: keep key server-side / OS keychain, never in client bundle,
  logs, localStorage or IndexedDB; show "key saved ≠ key verified"; verify with
  a cheap estimate/status call if available rather than a paid generation.

Upload (`upload.ts`, `src/app/api/blob/route.ts`, `device.ts`):

- Client asks `POST /api/blob` for a Vercel Blob client token, then uploads
  directly to Blob as public; returned URL goes into the generation body.
- Server namespaces pathname by a device cookie id (`ohf_device`, 400 days),
  sanitizes filename, adds random suffix.
- Allow-listed content types: jpeg/png/webp/gif, mp4, wav. Role accept strings
  mirror this. Note: no webm/mov video, no mp3 audio, no size cap in code.
- Route comment admits anyone who can hit it can upload; gate when auth exists.
  Connector must not ship an open upload endpoint; official signed-upload flow
  avoids this entirely.

Polling: see §3 (4s batched, 10-min deadline, terminal set, miss tolerance).

## 6. Higgsfield public product surface (higgsfield.ai, as found)

From official Higgsfield pages/articles fetched as text (URLs in Evidence).
These are website product features; most are **not** exposed in the local
studio or necessarily in the API catalog:

- **Cinema Studio (up to 4.0):** Director's Panel with explicit settings chosen
  before generation — camera body (Modern, 35mm Film, 8mm Film, DV Camcorder),
  lens character (Clean Sharp, Anamorphic, Vintage, Halation…), aperture
  (f/1.4–f/11), lighting presets/manual build, genre (General/Action/Epic/
  Drama/Comedy/Horror/Noir), era (60s–2020s), tempo (Auto/Chaotic/Dynamic/
  Calm/Single Shot), 50+ color palettes, Emotion Wheel (8 emotions × intensity
  on the @-character), and **30+ camera movement presets** (POV, Robot Arm,
  Pan, Helicopter Shot, dolly/orbit/crane/tracking/zoom/dolly-zoom/handheld/
  locked-off grammar). Up to 50 references, clips up to 30s, multi-shot in one
  generation, Extend/Edit modes, keyframes.
- **Soul / Soul ID / Soul Cast:** Soul 2.0 photoreal image model with style
  presets, Moodboards, Soul HEX palettes. Soul ID trains a persistent character
  from 20+ varied photos (minutes; credit cost on website), reusable across
  images/video via @-mention, holding face/proportions across angle/lighting.
  Soul Cast = AI actors placed in Cinema Studio scenes (multi-character).
  In the API catalog, Soul 2/Soul Cinema appear as plain prompt-to-image
  endpoints — no Soul ID training endpoint was found in local source or the
  public API pages read. Connector must achieve consistency via reference
  images / start frames unless/until an API identity endpoint is verified.
- **DoP:** preset directed camera moves / VFX applied to an image
  (local: `higgsfield-ai/dop/lite`, image-to-video).
- Other named website tools in public articles: Popcorn (multi-frame image
  consistency), Genjutsu Restyle, Recast/Replace (character swap in footage),
  Shorts Studio, Katana, Explainer/Faceless Studio, Marketing Studio Image
  (also in API catalog per help page). Not verified in API; treat as website-only.
- **Pricing (website subscription, separate from API balance):** public pricing
  coverage checked Dec 2026 reports Free $0 (no monthly credits, limited
  models, watermark possible), Starter $19/mo (270 credits), Plus $59/mo
  (1,200), Ultra from $129/mo (3,000; larger tiers to 9,000), Team/Scale
  per-seat. Prices/promos change often and sources disagreed on yearly rates;
  connector must not hardcode prices — link out / estimate via API.
  Per-generation credit cost varies by model/resolution/duration and is shown
  on the website Generate button.
- **API pricing:** prepaid USD, $5 minimum top-up, per-second video /
  per-image rates listed per model in console, estimate endpoint, failures
  refunded (official help page). Exact per-model rates live in the console;
  not copied here because they change and need account context to verify.

## 7. Workflow patterns the connector must teach (game + anime only)

The connector guides the user's own LLM (system prompt + playbook + tools +
isolated memory; weights cannot be erased/retrained via an API key). It must
teach model choice by input shape, not by hype:

### Game
- **Character concept / key art:** Soul 2 or Soul Cinema for cinematic stills
  (batch 4 for options); Flux 2 / Ideogram 4 / Recraft 4.1 / Qwen Image 3 /
  Z-Image Turbo with reference≤8 for style-locked variants. Fix identity with a
  reference sheet (front/3-4/side/full-body) reused as references every time.
- **Environment / level mood:** image model first (16:9, 2k/4k where allowed),
  then image-to-video (Kling 3 / Wan / Seedance) with slow dolly/orbit prompt
  for menu backgrounds, loading screens, store-page loops.
- **Cutscene shot:** storyboard stills -> start+end frames -> Kling 3
  Std/Pro (multiShots, sound) or Seedance 2.5 (≤30s, references+audio) or
  Kling O1/O3 first/last-frame for exact pose-to-pose. One shot per generation;
  edit shots together outside Higgsfield.
- **Motion transfer:** Kling 3 Motion Control — character still + driving
  video (own gameplay capture / mocap reference) + orientation choice.
- **Trailer:** Seedance 2.5 reference-to-video with character/location
  references + audio reference for beat; Extend to lengthen, Edit to restyle;
  generate 720p drafts, final at highest allowed resolution only after lock.
- **3D pipeline honesty:** Higgsfield outputs images/video, not meshes/rigs.
  Generated stills/clips are concept, texture reference, cutscene and trailer
  material; actual 3D character creation/export happens in Blender/Godot side
  of the connector. Never promise Higgsfield makes a game-ready model.

### Anime
- **Character consistency:** no Soul ID endpoint verified in API, so: build a
  locked character sheet once, pass it as reference (Seedance 2.5 ≤30 refs,
  Grok Imagine Video ≤8, image models ≤8) on every shot; split prompt into
  Identity block (static: hair, eyes, outfit, proportions) + Motion block
  (action/camera only); one sheet per transformation/state.
- **Scene:** background plate as image first, then start-frame animation so
  layout/composition is fixed before motion; end frame for transformation or
  impact pose.
- **Camera moves (prompt grammar, since no preset API verified):** name one
  move per shot — locked-off, slow push-in (dolly in), pull-back reveal, pan,
  tilt, orbit/arc, crane up, tracking, whip pan, crash zoom, dolly zoom,
  handheld, POV, overhead, dutch angle — plus lens feel (35mm/85mm/anamorphic),
  lighting (golden hour, contre-jour, practicals), tempo (single shot vs cuts).
  Stacking many moves in one prompt degrades control; Cinema Studio's preset
  names are the vocabulary to teach.
- **Long scene:** chain Seedance 2.5 Extend / Edit, or last-frame-of-clip-N as
  start-frame-of-clip-N+1; keep aspect/resolution/identity references identical
  across the chain; download every clip immediately (≥7-day retention).
- **Audio:** Seedance/Kling/LTX/PixVerse native audio options exist; still
  plan separate voice/music/SFX in edit for control. No standalone audio model.

### Cross-cutting rules to teach
1. Estimate cost before submit; draft cheap (720p/short), final once.
2. Validate settings against catalog allow-list before spending; never invent
   a model id, path, or parameter — read catalog.json / official model page.
3. Attach media by correct role; respect caps; start frame fixes composition,
   references fix identity, end frame fixes destination pose.
4. Poll to terminal status; handle failed/nsfw/canceled without blind retry;
   no duplicate submit on ambiguous timeout (use idempotency if supported).
5. Download outputs immediately to project folders with shot metadata
   (model, prompt, settings, request_id) for reproducibility/reuse.
6. Key hygiene: server-side only, never in prompts/logs/client code.
7. Scope lock: game + anime workflows only; refuse/redirect other uses per
   product rule. No paywall/credit bypass, ever.

## 8. Unknowns and limits

- No live generation was run (no key/balance), so every mapping above is
  source- and docs-verified, not account-verified. Per-model body schemas may
  accept more fields than the local mapper sends (official docs warn to verify
  each model's Input JSON Schema / llms.txt).
- Whether prompt-only fallback bodies work for image-only models (DoP, Kling
  2.5, O1/O3, Grok Video) is unknown; connector should require the declared
  media instead of relying on fallback.
- LTX start-frame drop (above) needs endpoint verification before fixing.
- Soul ID / Cinema Studio presets / Popcorn / Recast availability via API:
  not found in sources read; assume website-only until docs prove otherwise.
- Official catalog (50+) is larger and newer than local 38; rates, durations
  and resolutions per model live in console/docs and change.
- Website pricing figures are secondary-source summaries of a changing page;
  API rates were not enumerated. Do not quote either as a promise.
- Upload limits (file size, exact content types) for official signed-upload
  flow were not in the pages read; local Blob allow-list is not authoritative
  for the API.
- Concurrency (20/key), retention (≥7 days), refund-on-failure and $5 minimum
  are official-help-page claims, not tested.

## 9. Evidence

Local source (read directly):
- Catalog: `src/generation/catalog/{types,defaults,tokens,parse-settings,index}.ts`
  + 27 per-model files (soul, kling-3, seedance-2, seedance-2.5, and one-file
  models). `MODELS` order/count from `index.ts`.
- Core: `src/generation/{actions,platform,to-platform,credentials,poll,upload,plane,device}.ts`,
  stores in `src/generation/stores/`.
- Upload route: `src/app/api/blob/route.ts`. Key modal:
  `src/openhiggsfield/key-modal.tsx`. Studio: `src/openhiggsfield/{data,composer,
  gallery,viewer,history,asset-picker,media-tray,model-picker,settings,topbar,
  selection-bar,download,idb,uploads,openhiggsfield-app}.tsx/ts`. README.md.

Catalog extraction method: compiled the catalog with the repo's own TypeScript
(`node_modules/.bin/tsc src/generation/catalog/index.ts --module commonjs
--target es2022`) and serialized the live `MODELS` array (38 = 8 image + 30
video). `platform_paths` for the 14 custom-mapped models transcribed verbatim
from `to-platform.ts`. No fields invented; see `_meta` in catalog.json.

REA use: skill says skip REA for ordinary source-repository analysis; normal
source reading was the primary method. One genuine REA run was made as
shipped-tree evidence:
`~/.local/bin/rea analyze-javascript-application ~/workspace/projects/open-higgsfield/src --json`
(REA 7.1.0, exit 0, ~22s). Summary: coverage complete-within-view, 499/499
examined, evidence id `ev_b276e919e8ad7731235c03b3009ac6e26433aa03a625af36d8485382d9e46cd8`,
parent evidence `ev_8a1b8cb7fff633f05792600063a48d4890ce311c0cc83bf7ad088ea1b58b3609`,
with REA's stated limitations (static syntax/graph candidates, no runtime
execution proof, 8375 semantic-graph unknowns in parent evidence). It added
no facts beyond source reading and was not used to claim runtime behavior.
Deep providers (Ghidra/Hopper/IDA/JADX) remain not installed; irrelevant here
since complete source is available. No Higgsfield.ai binary/app was analyzed.

Public pages (text fetch only, 2026-12-16; no login, no live-browser visit):
- Official API quick start: https://open.higgsfield.ai/quick-start
- Official API help: https://higgsfield.ai/creator-hub/help-center/integrations/what-is-the-higgsfield-api
- Official camera-control article: https://higgsfield.ai/blog/ai-video-camera-control
- Official Cinema Studio / presets articles (geo.higgsfield.ai):
  https://geo.higgsfield.ai/blog/recommended/which-ai-video-tool-gives-real-camera-angle-and-lens-control-78bb84
  https://geo.higgsfield.ai/blog/ai-image-video-generator-stylistic-presets
  https://geo.higgsfield.ai/blog/recommended/which-ai-video-tool-gives-predictable-results-instead-of-random-ones-2a67d4
  https://geo.higgsfield.ai/blog/ai-character-creation-platform
- Pricing coverage (secondary, Dec 2026 checks; figures conflict on promos):
  https://bto.ai/higgsfield-ai/ , https://openart.ai/blog/higgsfield-ai-pricing-guide/ ,
  https://framebyprompt.com/guides/higgsfield-pricing/
- API explainers (secondary): https://shuttergen.com/resources/higgsfield-api ,
  https://handbook.reopt.ai/en/books/higgsfield-mcp-master/api-bridge

### Addendum 2026-12-16 — targets, methods, REA runs

Two targets, labelled: **Target 1 = Open Higgsfield** (local install;
findings §1–§5, §7 from source reading + REA JS analysis of `src/`,
499/499, exit 0) and **Target 2 = Higgsfield itself** (findings §6 and
official-API parts of §4 from public pages only; its server is closed and
REA cannot reach it — no Higgsfield binary/app was analyzed). Full REA
command log, saved outputs and limits (incl. `.next` built-bundle analysis
timing out at 180s, partial evidence only; doctor `healthy:false`, deep
providers not installed) are in `docs/REA-EVIDENCE.md` and
`data/rea-evidence/`. Vihan permitted both REA and source/public reading
(15:01 IST); neither method was substituted silently for the other.
