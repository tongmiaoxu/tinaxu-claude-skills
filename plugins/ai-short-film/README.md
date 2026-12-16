# ai-short-film

Rough idea → finished AI short film (30–60s), with Claude Code.

1. **Shape the idea:** Claude asks who it's for, the one story, the ending, length and narrator.
2. **Shot plan:** character references, then a still prompt, motion prompt and narration line for every shot.
3. **Make the pictures:** stills in one Gemini chat, then animate each in Google Flow (or any image-to-video model).
4. **Finish:** Claude generates the narration (free, offline Kokoro TTS), captions, dissolves and music, and builds the MP4 with ffmpeg.

Needs: `ffmpeg`, Python 3, `pip install kokoro-onnx soundfile pillow`.

```
/plugin install ai-short-film@tinaxu-claude-skills
```
Then just say: *"Make a short film about …"*. Worked example: [`examples/markpaw.md`](./skills/ai-short-film/examples/markpaw.md).
