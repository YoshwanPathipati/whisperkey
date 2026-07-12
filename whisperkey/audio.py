"""Microphone capture via sounddevice (PortAudio -> WASAPI on Windows)."""
import logging
import threading

import numpy as np
import sounddevice as sd

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000  # what Whisper expects


def default_wasapi_input():
    """Index of the WASAPI host API's default input device, or None to let
    PortAudio pick the global default (often MME)."""
    try:
        for api in sd.query_hostapis():
            if "WASAPI" in api["name"]:
                dev = api["default_input_device"]
                if dev is not None and dev >= 0:
                    return dev
    except Exception:
        log.exception("WASAPI device lookup failed")
    return None


class Recorder:
    """Open-on-demand input stream; frames are buffered while recording."""

    def __init__(self):
        self._frames = []
        self._stream = None
        self._stream_rate = SAMPLE_RATE
        self._cached_rate = None   # rate that worked last time — try it first
        self._lock = threading.Lock()

    @property
    def recording(self):
        return self._stream is not None

    def _candidate_rates(self, device):
        """16 kHz first, then the device's native rate, then common rates.
        WASAPI shared mode can reject anything but the native rate — and the
        rejection sometimes only surfaces at stream *start*, not open."""
        rates = [SAMPLE_RATE]
        try:
            info = sd.query_devices(device if device is not None else sd.default.device[0])
            native = int(info["default_samplerate"])
            if native not in rates:
                rates.append(native)
        except Exception:
            pass
        for r in (48000, 44100):
            if r not in rates:
                rates.append(r)
        if self._cached_rate in rates:
            rates.remove(self._cached_rate)
            rates.insert(0, self._cached_rate)
        return rates

    def _open_stream(self, device):
        """Return a *started* stream: opening can succeed and start still fail."""
        last_err = None
        for rate in self._candidate_rates(device):
            stream = None
            try:
                stream = sd.InputStream(
                    samplerate=rate,
                    channels=1,
                    dtype="float32",
                    device=device,
                    callback=self._on_audio,
                )
                stream.start()
                self._cached_rate = rate
                return stream, rate
            except sd.PortAudioError as e:
                last_err = e
                log.info("mic open failed (device=%s, %d Hz): %s", device, rate, e)
                if stream is not None:
                    try:
                        stream.close()
                    except Exception:
                        pass
        raise last_err

    def start(self):
        with self._lock:
            if self._stream is not None:
                return
            self._frames = []
            try:
                stream, rate = self._open_stream(default_wasapi_input())
            except sd.PortAudioError:
                # WASAPI device refused every rate — let PortAudio pick the
                # default host API/device instead (MME resamples happily).
                log.info("WASAPI input unusable, falling back to default device")
                stream, rate = self._open_stream(None)
            self._stream, self._stream_rate = stream, rate
            if rate != SAMPLE_RATE:
                log.info("recording at %d Hz, will resample to %d", rate, SAMPLE_RATE)

    def _on_audio(self, indata, frames, time_info, status):
        if status:
            log.warning("audio stream status: %s", status)
        self._frames.append(indata.copy())

    def snapshot(self) -> np.ndarray:
        """Audio captured so far, without stopping — for live preview.
        List append is atomic under the GIL, so copying the frame list is safe."""
        frames = list(self._frames)
        if not frames:
            return np.zeros(0, dtype=np.float32)
        audio = np.concatenate(frames)[:, 0]
        if self._stream_rate != SAMPLE_RATE:
            audio = _resample(audio, self._stream_rate, SAMPLE_RATE)
        return audio

    def stop(self) -> np.ndarray:
        """Stop capturing and return mono float32 audio at 16 kHz."""
        with self._lock:
            if self._stream is None:
                return np.zeros(0, dtype=np.float32)
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
            if not self._frames:
                return np.zeros(0, dtype=np.float32)
            audio = np.concatenate(self._frames)[:, 0]
            self._frames = []
            if self._stream_rate != SAMPLE_RATE:
                audio = _resample(audio, self._stream_rate, SAMPLE_RATE)
            return audio


def _resample(audio: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Linear-interpolation resample — plenty for speech recognition."""
    if len(audio) == 0 or src_rate == dst_rate:
        return audio
    n_out = int(round(len(audio) * dst_rate / src_rate))
    x_out = np.linspace(0.0, len(audio) - 1, n_out)
    return np.interp(x_out, np.arange(len(audio)), audio).astype(np.float32)
