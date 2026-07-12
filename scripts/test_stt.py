"""Build step 1: transcribe a static audio file. Run from the repo root:
.venv\\Scripts\\python scripts\\test_stt.py [path-to-audio] [model-size]
"""
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.basicConfig(level=logging.INFO)

from whisperkey.stt import Transcriber  # noqa: E402

audio_path = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).parent / "test_audio.wav")
model_size = sys.argv[2] if len(sys.argv) > 2 else "small"

t = Transcriber(model_size=model_size, device="auto")
t0 = time.monotonic()
text = t.transcribe(audio_path)
elapsed = time.monotonic() - t0

print(f"\ndevice used : {t.loaded_device}")
print(f"elapsed     : {elapsed:.2f}s")
print(f"transcript  : {text}")
