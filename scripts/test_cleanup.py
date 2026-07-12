"""Build step 3: LLM cleanup pass against a messy transcript.
.venv\\Scripts\\python scripts\\test_cleanup.py
"""
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.basicConfig(level=logging.INFO)

from whisperkey import cleanup  # noqa: E402
from whisperkey.config import Config  # noqa: E402

MESSY = ("um so hey team I think we should uh we should probably move the deploy "
         "to thursday also um three things to remember first update the docs "
         "second uh ping the QA folks and third don't forget the um the changelog")

cfg = Config()
print(f"backend: {cfg['llm_backend']} ({cfg['ollama_model']})\n")
print(f"RAW:\n{MESSY}\n")

for tone in (None, "casual", "formal"):
    t0 = time.monotonic()
    out = cleanup.clean(MESSY, cfg, tone=tone)
    print(f"--- tone={tone} ({time.monotonic() - t0:.1f}s) ---\n{out}\n")
