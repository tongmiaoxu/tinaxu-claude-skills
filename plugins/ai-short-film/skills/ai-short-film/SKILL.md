---
name: ai-short-film
description: Turn a rough idea into a finished 30–60s AI short film — pitch video, commercial, story, explainer. Plans the shots, writes the image and video prompts (Gemini stills → Google Flow or any image-to-video model), then generates narration with free offline TTS, captions, transitions and music, and assembles the final MP4 with ffmpeg. Use when the user wants to make a short video or film with AI-generated visuals.
---

# AI short film: rough idea → finished video

Four stages. The user makes the pictures in their own tools (stage 2); you do the planning and the final assembly.

## Stage 0 — Shape the idea (always ask first)

The user may give only a rough idea. Before writing any prompts, agree on these with them, one short round of questions:

1. **Audience & purpose** — who watches it, and what should they feel or do? (For a pitch: investor, customer, recruit.)
2. **The one story** — a single situation or use case. One clear story beats several points.
3. **Ending** — the ask, payoff or punchline in the last shot.
4. **Length & tone** — default 30–40s, 5–7 shots; funny, warm, cinematic…
5. **Narrator** — a character voice (e.g. the dog tells it) is more memorable than a neutral one.

Then give the project a short folder name from the idea (e.g. `markpaw-charlie`).

## Stage 1 — Shot plan

Fill in `templates/shot-plan.md`. Write in this order:

1. **Character references** — one image prompt per recurring character (full body, plain background, fixed outfit/colors).
2. **Per shot: still prompt + motion prompt + narration line.** Rules that make it work:
   - Every still prompt says *"the same dog from image 1 / the same woman from image 2, in the same <style> look"* and describes only the new scene.
   - Keep one style line identical across all prompts (e.g. "Pixar-style 3D animation, warm golden-hour palette").
   - Show humans from behind, hands only, or in soft focus — AI faces drift between shots.
   - Screens, app UIs and anything with text: **still image only**, never video; keep text short and add a small "Prototype" label later.
   - Motion prompts: one simple action, camera move, "No dialogue" (narration is added later).
   - If two shots feel disconnected, add a **bridge shot**: start frame = still A, end frame = still B.
   - Narration ≈ 2.5 words per second; a 4–5s shot fits ~10 words.

See `examples/markpaw.md` for a complete plan.

## Stage 2 — Make the pictures (user does this; you guide)

- **Stills: Gemini, all in ONE conversation.** Attach the character reference images to every request. Check collar/outfit/colors before animating — regenerating a still is cheap, a video clip is not.
- **Clips: Google Flow** (or any free image-to-video model). Video → **Frames** mode, start frame = the still, paste the motion prompt. Set outputs to **x1** to save credits. Clips come out 4–8s; trimming happens in stage 3.
- Download everything into `<project>/clips/`, named by shot (`1.mp4`, `2.mp4`, `4.png`…).

## Stage 3 — Voice, captions, assembly (you do this)

Write `<project>/shots.json` (format in the template). Then:

```bash
pip install kokoro-onnx soundfile pillow      # ffmpeg must be installed (brew install ffmpeg)
python scripts/make_voice.py samples "<first narration line>"   # 6 voices → let the user pick
python scripts/make_voice.py lines shots.json --voice bm_george --speed 0.9
python scripts/assemble.py shots.json          # → <title>.mp4 + <title>.srt
```

- **Pronunciation:** if a name is misread (brand names!), add `"say": "Mark Paw"` to that shot; captions still use `"line"`.
- `assemble.py` automatically holds a clip's last frame when its line is longer than the clip, slow-zooms images, adds 0.5s dissolves, burns in captions, keeps clip sound at 30%, and mixes optional `music` at 15%.
- Check a few frames (`ffmpeg -ss <t> -i film.mp4 -frames:v 1 f.jpg`), fix, re-run. Hand over the .mp4 and the .srt.
- Optional polish in an editor (剪映/CapCut, iMovie): import the .mp4. Don't try to script 剪映 drafts — 6.0+ drafts are encrypted.
- For a class or public upload, suggest noting the AI tools used in the video description.
