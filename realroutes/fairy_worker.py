"""Fairy's voice for horror mode: Kokoro, an offline neural voice, run by BeamDeck next to the Piper worker.

One JSON request per line on stdin:  {"id": 3, "text": "...", "blend": [["af_nicole", 0.5], ["bf_emma", 0.5]],
                                      "speed": 0.95, "out": "/path/3.wav"}
One JSON reply per line on stdout:   {"id": 3, "ok": true} or {"id": 3, "ok": false, "error": "..."}
The blend is a weighted mix of Kokoro voices (their style vectors added up), which gives a voice of its own.

    python fairy_worker.py <kokoro-v1.0.onnx> <voices-v1.0.bin>
"""
import hashlib
import json
import os
import shutil
import sys
import wave

import numpy as np
from kokoro_onnx import Kokoro

try:
    import lowprio
    lowprio.limit()
except ImportError:
    pass


def main():
    kokoro = Kokoro(sys.argv[1], sys.argv[2])
    print(json.dumps({"ready": True}), flush=True)
    for line in sys.stdin:
        try:
            req = json.loads(line)
        except ValueError:
            continue
        try:
            key = hashlib.sha1(json.dumps([req["text"], req["blend"], req.get("speed")]).encode()).hexdigest()[:16]
            cached = os.path.join(os.path.dirname(req["out"]), "fairy-" + key + ".wav")
            if os.path.exists(cached):                          # her lines repeat: no need to synthesise them again
                shutil.copyfile(cached, req["out"])
                print(json.dumps({"id": req.get("id"), "ok": True}), flush=True)
                continue
            style = sum(float(w) * kokoro.get_voice_style(str(n)) for n, w in req["blend"])
            samples, rate = kokoro.create(str(req["text"]), voice=style, speed=float(req.get("speed", 1.0)), lang="en-us")
            pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
            with wave.open(req["out"], "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(int(rate))
                w.writeframes(pcm.tobytes())
            shutil.copyfile(req["out"], cached)
            print(json.dumps({"id": req.get("id"), "ok": True}), flush=True)
        except Exception as e:  # one bad line must not stop the worker
            print(json.dumps({"id": req.get("id"), "ok": False, "error": str(e)}), flush=True)


if __name__ == "__main__":
    main()
