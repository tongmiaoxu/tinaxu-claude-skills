# Shot plan: <title>

**Audience & purpose:** …
**The one story:** …
**Ending / ask:** …
**Length & tone:** …   **Narrator:** …
**Style line (paste into every prompt):** …

## Character references (Gemini, make these first)
- **Image 1, <character>:** …
- **Image 2, <character>:** …

## Shots
| # | Still prompt (Gemini, attach images 1–2) | Motion prompt (Flow, start frame = still) | Narration |
|---|---|---|---|
| 1 | Using the same … from image 1, in the same … look: … | … No dialogue. | … |
| 2 | … | … | … |

## shots.json (for stage 3)
```json
{
  "title": "my_film",
  "end_card": "Product: one-line tagline.",
  "music": "music.mp3",
  "shots": [
    {"id": 1, "file": "clips/1.mp4", "line": "First narration line."},
    {"id": 2, "file": "clips/2.mp4", "trim": [0.5, 5.0], "line": "Second line."},
    {"id": 3, "file": "clips/3.png", "hold": 4, "line": "Line over a still image."},
    {"id": 4, "file": "clips/4.mp4", "line": "Find it on MarkPaw.", "say": "Find it on Mark Paw."}
  ]
}
```
Optional keys: `trim` [start, end] seconds · `hold` seconds for images · `say` spoken spelling · top level `fade` (0.5), `clip_volume` (0.3), `music_volume` (0.15), `voice_dir` ("voice"). Leave out `line` for a silent shot.
