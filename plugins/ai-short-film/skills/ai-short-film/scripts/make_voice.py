#!/usr/bin/env python3
"""Generate narration with Kokoro (free, offline TTS).

  python make_voice.py samples "A test line." [--out voice]   # 4 voice samples to pick from
  python make_voice.py lines shots.json --voice bm_george     # one file per shot line

Writes voice/line_<shot>.wav and voice/durations.json.
Setup: pip install kokoro-onnx soundfile   (model files download on first run, ~350 MB)
"""
import argparse, json, os, sys, urllib.request
import numpy as np, soundfile as sf

CACHE = os.path.expanduser("~/.cache/kokoro")
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
SAMPLE_VOICES = ["am_michael", "am_adam", "bm_george", "bm_lewis", "af_heart", "bf_emma"]


def load():
    from kokoro_onnx import Kokoro
    os.makedirs(CACHE, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        p = os.path.join(CACHE, f)
        if not os.path.exists(p):
            print(f"downloading {f} ...", file=sys.stderr)
            urllib.request.urlretrieve(BASE + f, p)
    return Kokoro(os.path.join(CACHE, "kokoro-v1.0.onnx"), os.path.join(CACHE, "voices-v1.0.bin"))


def speak(k, text, voice, speed):
    lang = "en-gb" if voice.startswith("b") else "en-us"
    a, sr = k.create(text, voice=voice, speed=speed, lang=lang)
    thr = 0.01 * np.max(np.abs(a))
    idx = np.where(np.abs(a) > thr)[0]
    return a[max(0, idx[0] - int(0.03 * sr)): idx[-1] + int(0.12 * sr)], sr  # trim silence


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["samples", "lines"])
    ap.add_argument("src", help="sample text, or path to shots.json")
    ap.add_argument("--voice", default="bm_george")
    ap.add_argument("--speed", type=float, default=0.9)
    ap.add_argument("--out", default="voice")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    k = load()
    if a.mode == "samples":
        for v in SAMPLE_VOICES:
            audio, sr = speak(k, a.src, v, a.speed)
            sf.write(f"{a.out}/sample_{v}.wav", audio, sr)
            print(f"{a.out}/sample_{v}.wav")
        return
    plan = json.load(open(a.src))
    durs = {}
    for s in plan["shots"]:
        if not s.get("line"):
            continue
        audio, sr = speak(k, s.get("say") or s["line"], a.voice, a.speed)
        path = f"{a.out}/line_{s['id']}.wav"
        sf.write(path, audio, sr)
        durs[str(s["id"])] = round(len(audio) / sr, 2)
        print(f"{path}  {durs[str(s['id'])]}s  {s['line']}")
    json.dump(durs, open(f"{a.out}/durations.json", "w"), indent=1)


if __name__ == "__main__":
    main()
