# Video Remix Studio - context for Claude Code

## Media routing and visual design (December 2026)

- `remix/media.py`: stdlib REST adapters for Gemini Omni Interactions and Higgsfield
  Seedance 2.0 text-to-video; scene routing, dry runs, persisted jobs, story attachment.
  `python -m remix media plan|generate|attach`. Generation is dry by default;
  `--execute` is billable. No hardcoded current prices or live quality benchmarks.
- Higgsfield `transport=mcp` is an explicit assistant handoff through the connected
  ChatGPT tools, not a standalone API call. Subscription and API billing differ.
  Discover live models/quotes through the tools before a connected generation.
- `remix/design.py`: cinematic/editorial/minimal layouts; default `auto` varies by
  title. `blue` explicitly retains the old layout. New layouts append 2.8 seconds
  of logo outro after all speech. Never impose the blue frame on every video.
- `remix.story` reads `design` from its spec; `remix.reel` accepts `--design`.
  Local Hebrew rendering requires Pillow with libraqm. See `docs/media-production.md`.
- Resume with the same job directory. Google ambiguous POST outcomes are not retried;
  Higgsfield submissions retain their idempotency key and status URL. Tests mock API
  responses; no paid generation or live-account verification has been performed.

## Default narration voice (Tal's instruction, 2026-12-04)
- SUPERSEDED for Tal (see the two lines below): ElevenLabs "Tal Wallenstein new version" (QnhIuM0YZgN8JJAlhzz8, eleven_v3) sounded robotic to her. Default for Tal is now her HeyGen voice in both languages.
- Always pass text through `python -m remix.pronounce spoken <script> --engine elevenlabs` (lexicon: AI Finance, webinar, Valenshten, סְבַב, meetup) and verify with `python -m remix.pronounce check`. Tal's ear is the final test.
- ElevenLabs returns per-word timings: use them for captions.
- HEBREW too (2026-12-04, Tal: none of the ElevenLabs videos sounded like her): HeyGen 'tal v' TTS with language he; ran the stutter detector (0 hits) and pronounce check (0.97+). Tal's ear is still the final test.
- ENGLISH (Tal, 2026-12-04): the ElevenLabs clone sounds robotic / Indian-accented in English. Use Tal's HeyGen voice 'tal v' (273c988ba7d7431399a2c153ca6e4b6e): audio-only via POST /v3/models/audio/tts {model heygen-voice-1-turbo, voice_id, text, language en} -> data.audio_url (costs ~nothing), avatar inserts via audio_asset_id. Tal: "this sounds like me".
- Premium short design: `python -m remix.shorts_pro spec.json` (large framed avatar, story scenes email/checklist/chat, Hebrew RTL, word-highlight captions, animated bg). Tal rejected the flat chip designs as "generic".
- VARIETY RULE (Tal, 2026-12-05): no two videos in a batch share the same look. Pick a different `theme` (navy / paper / ink), `design` (headline_wall / orbit / ticker) and `hero` (rounded / circle / full) per video, and rotate her avatar looks (look 3 navy blazer 4962..., white shirt 5df8..., office polo 6e98..., office selfie 6fee...; open with one, close with another).
- HEYGEN HEBREW PRONUNCIATION (tested with whisper, Dec 2026): write "AI Finance" in Latin letters inside Hebrew text (Hebrew spelling came out "פיזיננס"); never add niqqud (it made ביקשה -> "בקישה"); rephrase risky verbs instead (ביקשה מכלי -> השתמשה בכלי). Verify every script with `python -m remix.pronounce check --strict` and the stutter detector before any paid avatar render, so wording changes never waste a render.

## What this is
One project that unifies three open-source video engines behind one CLI and one Gradio UI:
- **VACE** (`ali-vilab/VACE`): edit existing videos (V2V, masked V2V, swap/reference anything).
- **Wan2.1** (`Wan-Video/Wan2.1`): base model, `generate.py` for t2v / i2v / vace tasks.
- **WanGP** (`deepbeepmeep/WanGP`): full low-VRAM studio UI (`wgp.py`), headless `--process queue.zip`.

## Architecture (do not break this)
- Engines have conflicting deps (VACE/Wan2.1: Python 3.10 + torch 2.5.1 cu124; WanGP: Python 3.11 + torch 2.10 cu130).
- Each engine is cloned into `engines/<Name>` with its own venv `engines/.venv-<key>` created by `uv`.
- The orchestrator (`remix/`) NEVER imports engine code. It runs them as subprocesses with the engine's own python.
- Shared weights live in `models/`, symlinked into `engines/VACE/models/`. Results are copied into `outputs/`.

## Files
- `remix/registry.py` - engines, models, sizes, VACE task list. Add a new engine here first.
- `remix/runner.py` - setup, download, command builders (`vace_edit_cmd`, `wan_generate_cmd`, `wangp_cmd`), doctor.
- `remix/__main__.py` - CLI (`python -m remix ...`).
- `remix/ui.py` - Gradio UI, Hebrew RTL labels, port 7870 (WanGP keeps its own 7860). `--host 0.0.0.0` / `--share` require `REMIX_UI_PASSWORD`.
- `remix/cloud.py` - cloud client: rewrites file args to remote paths, calls the deployed Modal function, saves the video to `outputs/`. Imports `modal` lazily (dry-run needs no account).
- `remix/heygen.py` - "make it mine": `heygen transcribe` (ffmpeg -> 16 kHz wav -> faster-whisper on CPU, samples passed as numpy to avoid a PyAV incompatibility), `heygen render` (HeyGen API v3: POST /v3/videos, poll GET /v3/videos/{id}, download data.video_url), `heygen avatars|voices|status`. Header X-Api-Key from env HEYGEN_API_KEY. Engine chosen from the look's `supported_api_engines` (prefers heygen-avatar-6). Endpoints verified against developers.heygen.com, Nov 2026.
- `content/` - AI Finance content: `catalog.csv` (20 source videos, verified YouTube ids, presenter, languages), `scripts/<id>.<he|en>.txt` (original ~60s scripts; `#` lines are notes, stripped before sending), `presenters.json` (avatar/voice ids per presenter and language, `consent_confirmed` gate). `heygen batch` renders missing ones to `outputs/aifinance_<id>_<lang>.mp4`. `content/sources/` (third-party captions) is gitignored. YouTube blocks caption download from cloud IPs; `heygen captions` works from a home connection.
- `remix/finish.py` - free local Reel finishing: fit to 1080x1920 (blurred fill for square looks), burn captions from the script text timed by faster-whisper word timestamps, RLM marks for Hebrew. `python -m remix.finish raw.mp4 script.txt --lang he`.
- Instagram Reels pipeline v2 (Nov 2026, after Tal rejected v1 for no gestures, poor Hebrew TTS, weak captions, no design):
  1. Hebrew voice-over in ElevenLabs with Tal's clone 'טל עברית' (voice aCOTFRhimzj4r2TMDgV8, eleven_v3, ~$0.06/video) via the ElevenLabs connector; English names spelled phonetically in the spoken text only.
  2. Upload the mp3 to HeyGen (POST /v3/assets) and render with `audio_asset_id`, engine heygen-avatar-6-turbo, `motion_prompt` for hand gestures, aspect 1:1, look 3 (496216...; shows hands). Real rate ~$0.049/s (a 3 s test misleadingly showed $0.033/s).
  3. `python -m remix.reel avatar.mp4 script.txt --title ... [--name --role] --lang he --out reel.mp4`: brand background, logo, title, rounded frame, jump-cut zooms, word-by-word captions (script words aligned to whisper timings), progress bar, end card. Free, local.
  Budget $1.50 per video incl. tests and audio; keep spoken length <= ~26 s. Every spend goes in `content/costs.csv`.
  v1 (avatar_iii + remix/finish.py) is superseded; videos 01, 03-08 v1 renders are unusable.
- `remix/story.py` - longer Reels from a JSON spec (see `content/intro/*.json`): "old" segments reuse already-rendered avatar sentences, "new" segments are ElevenLabs narration over shots. Shots may be photos (steady Ken Burns) or short video clips (cropped, looped/trimmed, muted). Crossfades (0.4 s) between shots and segments; audio is concatenated so sync holds. No punch-in zooms by default (Tal found them jumpy).
- Higgsfield (subscription, Plus plan, ~1,000 credits on 2026-12-03) for B-roll: measured quotes for a 5 s 9:16 silent clip: seedance_2_5 720p = 35 credits, magi_2 1080p = 12.5 credits; one gpt_image_2_6 still = 0.75 credits. Generate silent clips (narration carries the audio), download, list them in a segment's "photos".
- Explainer videos: narration-only (no avatar) is the cheapest format: ~$0.10-0.20 ElevenLabs per video plus any Higgsfield credits.
- `cloud/modal_app.py` - Modal app. Image is generated from `registry.py` + `runner.install_steps` (one venv per engine, same as local setup). Volumes `remix-models`, `remix-outputs`. Functions: `run_job` (GPU per call), `download_models`, `ui` (web server, secret `remix-ui`).

## Commands
```bash
pip install -r requirements.txt
python -m remix doctor                 # what is installed
python -m remix setup [vace wan21 wangp]
python -m remix download [model ...]
python -m remix --dry-run edit --task depth --video in.mp4 --prompt "..."   # print, don't run
python -m remix ui
python -m remix --dry-run --cloud edit --task depth --video in.mp4 --prompt "..."   # cloud plan
python -m remix cloud deploy|models|url
python -m remix heygen transcribe in.mp4 ; python -m remix --dry-run heygen render in.script.txt
```

## Verified engine arguments (checked against source, Nov 2026)
- `vace/vace_pipeline.py`: `--base wan --task --video --mode --bbox --image --prompt --model_name --size --ckpt_dir` (+ `--save_dir`, `--sample_steps`, ...). Output: `results/<model_name>/<timestamp>/out_video.mp4`.
- `generate.py`: `--task --size --ckpt_dir --prompt --image --src_video --src_mask --src_ref_images --save_file --offload_model --t5_cpu`.
- `wgp.py`: no args opens the UI; `--process <queue.zip>` runs headless; also `--listen`, `--server-port`, `--server-name` (shared/cli_args.py).
- `flash_attn` (in VACE and Wan2.1 requirements) is installed first with `--no-build-isolation`, see `FLASH_ATTN` in registry.py.
Anything after `--` on the CLI is passed through untouched. If an engine renames an argument, update the builder in `runner.py`.

## Requirements to actually generate
NVIDIA GPU (1.3B ~8-12GB VRAM; 14B needs much more), git, uv, ffmpeg recommended.

## Working conventions for this repo
- Keep the orchestrator dependency-light (gradio, huggingface_hub, uv only).
- Test changes with `--dry-run` before running real jobs; real jobs need a GPU.
- User-facing UI text and README are in Hebrew; code and comments in English.

## Ideas / next steps
- Connect to AI Finance Studio (the user's video editor) as a backend for "remix this clip".
- Job queue + history page in the UI.
- Cloud GPU runner: done on Modal (Nov 2026). Not yet run on a real GPU; first `modal deploy` will show whether every install step builds (VACE annotator git deps, flash_attn wheel).
- Optional: WanGP in the cloud (needs CUDA 13 driver), job history page.

