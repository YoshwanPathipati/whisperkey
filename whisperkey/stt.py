"""Local speech-to-text via faster-whisper (CTranslate2)."""
import logging
import os
import sys
import threading
from pathlib import Path

from . import stt_devices

log = logging.getLogger(__name__)

COMPUTE_TYPE = {
    # int8_float16 keeps VRAM low enough to coexist with Ollama on 6 GB
    "cuda": "int8_float16",
    "cpu": "int8",
}


def _register_cuda_dlls() -> bool:
    """Make the pip-installed cuBLAS/cuDNN DLLs findable by ctranslate2.

    On Windows the NVIDIA wheels drop their DLLs inside site-packages and
    nothing adds them to the search path automatically. Returns whether any
    were found.
    """
    base = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    found = False
    for sub in ("cublas", "cudnn"):
        p = base / sub / "bin"
        if p.is_dir():
            os.add_dll_directory(str(p))
            os.environ["PATH"] = str(p) + os.pathsep + os.environ.get("PATH", "")
            found = True
    return found


_HAS_CUDA_DLLS = _register_cuda_dlls()
from faster_whisper import WhisperModel  # noqa: E402


class Transcriber:
    """Lazy-loaded Whisper model, resident once loaded."""

    def __init__(self, model_size="small", device="auto"):
        self.model_size = model_size
        self.device = device
        self._model = None
        self._lock = threading.Lock()
        self._transcribe_lock = threading.Lock()  # interim + final passes share the model

    def _load(self):
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            devices = stt_devices.to_try(
                self.device, getattr(sys, "frozen", False), _HAS_CUDA_DLLS)
            last_err = None
            for dev in devices:
                compute = COMPUTE_TYPE[dev]
                try:
                    log.info("loading whisper %s on %s (%s)", self.model_size, dev, compute)
                    self._model = WhisperModel(
                        self.model_size, device=dev, compute_type=compute
                    )
                    self.loaded_device = dev
                    log.info("whisper loaded on %s", dev)
                    return self._model
                except Exception as e:
                    last_err = e
                    log.warning("whisper load on %s failed: %s", dev, e)
            raise RuntimeError(f"could not load whisper model: {last_err}")

    def preload(self):
        threading.Thread(target=self._load, daemon=True).start()

    def reconfigure(self, model_size, device):
        """Apply new settings; the model reloads on next use."""
        with self._lock:
            if model_size != self.model_size or device != self.device:
                self.model_size = model_size
                self.device = device
                self._model = None

    def transcribe(self, audio, language=None, fast=False) -> str:
        """audio: float32 numpy array at 16 kHz, or a path to an audio file.

        fast=True uses greedy decoding — lower accuracy, ~2-3x quicker; used
        for the live preview passes while the final pass keeps beam search.
        """
        model = self._load()
        with self._transcribe_lock:
            segments, info = model.transcribe(
                audio,
                language=language,
                beam_size=1 if fast else 5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500},
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
        (log.debug if fast else log.info)(
            # Length only: what people dictate must never reach the log file.
            "transcribed %.1fs of speech (lang=%s, fast=%s): %d chars",
            getattr(info, "duration", 0.0), getattr(info, "language", "?"), fast, len(text))
        return text
