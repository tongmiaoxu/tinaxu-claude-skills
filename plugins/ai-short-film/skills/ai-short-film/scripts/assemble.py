#!/usr/bin/env python3
"""Build the finished film from shots.json with ffmpeg.

  python assemble.py shots.json            # -> <title>.mp4 and <title>.srt

Each shot is stretched (last frame frozen) if its voice line is longer than the clip,
images get a slow zoom, shots join with cross-dissolves, narration is placed on each
shot, captions are burned in, and optional music is mixed underneath.
Needs: ffmpeg/ffprobe on PATH, pip install pillow (only for the end card).
"""
import json, os, re, subprocess, sys

W, H, FPS = 1920, 1080, 30
VOICE_DELAY = 0.3   # seconds after a shot is fully on screen
TAIL = 0.6          # breathing room after a line ends


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def probe(path, entry):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", entry,
                                   "-of", "csv=p=0", path], text=True).strip()
    return out


def duration(path):
    return float(probe(path, "format=duration"))


def has_audio(path):
    return bool(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a",
                                         "-show_entries", "stream=index", "-of", "csv=p=0", path], text=True).strip())


def is_image(path):
    return path.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))


def end_card(text, path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (W, H), (250, 243, 230))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 64)
    except OSError:
        font = ImageFont.load_default(size=64)
    words, lines, cur = text.split(), [], ""
    for w in words:  # wrap at ~1400 px
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) > 1400 and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    lines.append(cur)
    y = H / 2 - len(lines) * 45
    for ln in lines:
        d.text((W / 2, y), ln, font=font, fill=(60, 40, 30), anchor="mm"); y += 90
    img.save(path)


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"


def caption_chunks(text, start, dur, max_chars=48):
    """Split a long line at sentence breaks, timing each part by its length."""
    parts = [p.strip() for p in re.split(r"(?<=[.?!])\s+", text) if p.strip()]
    if len(text) <= max_chars or len(parts) == 1:
        return [(start, start + dur, text)]
    total, t, out = sum(len(p) for p in parts), start, []
    for p in parts:
        d = dur * len(p) / total
        out.append((t, t + d, p)); t += d
    return out


def main():
    plan = json.load(open(sys.argv[1]))
    root = os.path.dirname(os.path.abspath(sys.argv[1]))
    os.chdir(root)
    title = plan.get("title", "film")
    fade = plan.get("fade", 0.5)
    clip_vol = plan.get("clip_volume", 0.3)
    vdir = plan.get("voice_dir", "voice")
    durs = json.load(open(f"{vdir}/durations.json")) if os.path.exists(f"{vdir}/durations.json") else {}
    shots = list(plan["shots"])
    if plan.get("end_card"):
        os.makedirs("build", exist_ok=True)
        end_card(plan["end_card"], "build/end_card.png")
        shots.append({"id": "end", "file": "build/end_card.png", "hold": 3})

    os.makedirs("build", exist_ok=True)
    segs, lens = [], []
    for i, s in enumerate(shots):
        src, sid = s["file"], str(s["id"])
        need = VOICE_DELAY + durs.get(sid, 0) + TAIL + (fade if i else 0) + fade
        out = f"build/seg_{i}.mp4"
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p"
        if is_image(src):
            D = max(s.get("hold", 4), need)
            frames = int(D * FPS)
            vf = (f"scale={W*2}:{H*2},zoompan=z='min(zoom+0.0006,1.15)':d={frames}"
                  f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},format=yuv420p")
            run(["ffmpeg", "-y", "-loop", "1", "-i", src, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-vf", vf, "-t", f"{D}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                 "-c:a", "aac", "-shortest", out])
        else:
            a, b = s.get("trim", [0, duration(src)])
            D = max(b - a, need)
            pad = max(0, D - (b - a))
            vf += f",tpad=stop_mode=clone:stop_duration={pad:.3f}"
            cmd = ["ffmpeg", "-y", "-ss", f"{a}", "-t", f"{b-a}", "-i", src]
            if has_audio(src):
                af = f"volume={clip_vol},aresample=48000,apad"
                cmd += ["-vf", vf, "-af", af]
            else:
                cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-vf", vf]
            cmd += ["-t", f"{D}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                    "-c:a", "aac", "-ac", "2", "-ar", "48000", out]
            run(cmd)
        segs.append(out); lens.append(D)
        stretched = not is_image(src) and D > (b - a) + 0.01
        print(f"shot {sid}: {D:.2f}s" + ("  (last frame held so the line fits)" if stretched else ""))

    # start time of each shot in the final film (dissolves overlap neighbours)
    starts, t = [], 0.0
    for D in lens:
        starts.append(t); t += D - fade
    total = t + fade

    # captions + voice placement
    srt, voice_in, n = [], [], 1
    for i, s in enumerate(shots):
        sid = str(s["id"])
        if sid not in durs:
            continue
        vs = starts[i] + (fade if i else 0) + VOICE_DELAY
        voice_in.append((f"{vdir}/line_{sid}.wav", vs))
        for a, b, txt in caption_chunks(s["line"], vs, durs[sid]):
            srt.append(f"{n}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n"); n += 1
    open(f"{title}.srt", "w").write("\n".join(srt))

    # one ffmpeg graph: dissolves, clip audio, voice, music, captions
    cmd, fc = ["ffmpeg", "-y"], []
    for p in segs:
        cmd += ["-i", p]
    vl, al = "[0:v]", "[0:a]"
    for i in range(1, len(segs)):
        off = starts[i]
        fc.append(f"{vl}[{i}:v]xfade=transition=fade:duration={fade}:offset={off:.3f}[v{i}]")
        fc.append(f"{al}[{i}:a]acrossfade=d={fade}[a{i}]")
        vl, al = f"[v{i}]", f"[a{i}]"
    mix, k = [al], len(segs)
    for path, at in voice_in:
        cmd += ["-i", path]
        fc.append(f"[{k}:a]aresample=48000,adelay={int(at*1000)}:all=1[vo{k}]")
        mix.append(f"[vo{k}]"); k += 1
    if plan.get("music"):
        cmd += ["-stream_loop", "-1", "-i", plan["music"]]
        mv = plan.get("music_volume", 0.15)
        fc.append(f"[{k}:a]aresample=48000,volume={mv},atrim=0:{total:.3f},"
                  f"afade=t=out:st={max(0, total-2):.3f}:d=2[mu]")
        mix.append("[mu]"); k += 1
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first[aout]")
    style = "FontName=Arial,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=0,MarginV=40"
    fc.append(f"{vl}subtitles={title}.srt:force_style='{style}'[vout]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", f"{title}.mp4"]
    run(cmd)
    print(f"\n{title}.mp4  ({total:.1f}s)\n{title}.srt")


if __name__ == "__main__":
    main()
