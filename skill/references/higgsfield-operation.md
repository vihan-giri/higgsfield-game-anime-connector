# Higgsfield Operation (summary of playbook/01)

Grounding: `docs/REVERSE-ENGINEERING-MAP.md` + `data/catalog.json`
(38 models: 8 image, 30 video; official catalog 50+ and newer — treat the
local catalog as refreshable data). Official API base
`https://api.higgsfield.ai`, console `https://open.higgsfield.ai`.
Generation needs the user's platform `id:secret` key with prepaid balance;
an LLM key (Gemini/OpenAI/etc.) is not a Higgsfield key.

**This build is dry-run only:** `hf_generate` / `hf_estimate` /
`hf_upload` / `hf_status` / `hf_poll` / `hf_cancel` / `hf_download`
validate and plan; nothing is submitted or spent. Real submission is a
later stage behind the user's funded key. No credit/paywall bypass.

## Choosing a model by input shape (never by hype)

- Prompt-only image: Soul 2, Soul Cinema (batch 1/4, 720p/1080p) —
  character concept / key art.
- Reference image (≤8 refs): Flux 2, Grok Imagine 2.0, Ideogram 4.0,
  Recraft 4.1, Qwen Image 3, Z-Image Turbo — style-locked variants.
- Rich video: Seedance 2.5 (≤30s, ≤30 refs; Edit/Extend need a source
  video), Seedance 2.0/Fast/Mini (≤15s, ≤9 refs) — cutscenes, trailers,
  identity-heavy anime shots.
- Start/end-frame video: Kling 3.0 Std/Pro/4K; Kling O1/O3 first/last
  frame only — exact pose-to-pose.
- Motion transfer: Kling 3.0 Motion Control Std/Pro — character still +
  driving video.
- Simple start-frame video: Wan, Flux 3, MiniMax, Happy Horse, Kling
  Turbo/2.6, PixVerse 6 — loops, menu backgrounds, quick tests.
- Image-to-video only: DoP, Kling 2.5 (no text path — image required).
- Reference-to-video only: Grok Imagine Video 1.5.
- LTX 2.5 Fast/Pro: start frame would be silently dropped by the known
  mapper — blocked by validation; use text prompt or another model.

Always confirm with `hf_catalog_list` / `hf_model_info`; settings are
allow-lists, media roles are capped per model
(start/end/reference/video/audio).

## Lifecycle (real, funded stage)

1. Validate locally (`hf_generate` dry-run) — role caps + allow-lists.
2. Signed upload for local media: `POST /files/generate-upload-url`
   `{content_type}` → PUT to `upload_url` with returned headers, no auth
   header → use `public_url`. Never ship an open upload endpoint.
3. Estimate before submit; show cost; draft 720p/short, final once.
4. Submit `POST /{platform-path}` with `Authorization: Key id:secret`
   (secure storage only). No duplicate submit on ambiguous timeout.
5. Poll `GET /requests/{id}/status` batched, 4s interval, 10-minute
   deadline; terminal: completed | failed | nsfw | canceled.
   Cancel = `POST /requests/{id}/cancel` (stopping polling ≠ cancel).
6. Download immediately with shot metadata (model, prompt, settings,
   request_id); retention guaranteed ≥ 7 days only.
7. Failed/nsfw/canceled: report plainly, one fix at a time, no blind
   retry. Failures are refunded per official help.

## Camera grammar (Cinema Studio is website-only)

One named move per shot — locked-off, slow push-in, pull-back reveal,
pan, tilt, orbit, crane up, tracking, whip pan, crash zoom, dolly zoom,
handheld, POV, overhead, dutch angle — plus lens feel (35mm/85mm/
anamorphic), lighting, tempo. Preset names are vocabulary, not an API.
Identity comes from the locked reference sheet + verbatim Identity block,
not Soul ID (website-only).
