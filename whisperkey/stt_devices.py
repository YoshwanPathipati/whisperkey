"""Which devices to load Whisper on, in order."""


def to_try(device: str, frozen: bool, has_cuda_dlls: bool) -> list[str]:
    if device != "auto":
        return [device]
    if frozen and not has_cuda_dlls:
        return ["cpu"]
    return ["cuda", "cpu"]
