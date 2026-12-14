import pytest

from whisperkey import cleanup


def cfg(**over):
    base = {"cleanup_enabled": True, "tone_by_app": True, "llm_backend": "ollama"}
    base.update(over)
    return base


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Sure, here is the cleaned text:\nHello team.", "Hello team."),
        ("Here's the cleaned text:\nShip it Thursday.", "Ship it Thursday."),
        ("Cleaned text:\n- Update the docs", "- Update the docs"),
        # Real content that happens to end in a colon must survive.
        ("Three things to remember:\n- Docs\n- QA", "Three things to remember:\n- Docs\n- QA"),
        ("Single line, no preamble.", "Single line, no preamble."),
    ],
)
def test_strip_preamble(raw, expected):
    assert cleanup._strip_preamble(raw) == expected


def test_disabled_cleanup_returns_transcript_untouched(monkeypatch):
    monkeypatch.setattr(cleanup, "_ollama", lambda *a: pytest.fail("LLM should not be called"))
    assert cleanup.clean("um hi", cfg(cleanup_enabled=False)) == "um hi"


def test_blank_transcript_skips_llm(monkeypatch):
    monkeypatch.setattr(cleanup, "_ollama", lambda *a: pytest.fail("LLM should not be called"))
    assert cleanup.clean("   ", cfg()) == "   "


def test_tone_hint_added_for_known_tone(monkeypatch):
    seen = {}

    def fake(text, system, c):
        seen["system"] = system
        return "ok"

    monkeypatch.setattr(cleanup, "_ollama", fake)
    cleanup.clean("hey", cfg(), tone="casual")
    assert cleanup.TONE_HINTS["casual"] in seen["system"]


def test_tone_hint_skipped_when_tone_by_app_off(monkeypatch):
    seen = {}

    def fake(text, system, c):
        seen["system"] = system
        return "ok"

    monkeypatch.setattr(cleanup, "_ollama", fake)
    cleanup.clean("hey", cfg(tone_by_app=False), tone="casual")
    assert seen["system"] == cleanup.SYSTEM_PROMPT


def test_empty_llm_output_falls_back_to_transcript(monkeypatch):
    monkeypatch.setattr(cleanup, "_ollama", lambda *a: "")
    assert cleanup.clean("keep me", cfg()) == "keep me"


def test_unknown_backend_raises():
    with pytest.raises(cleanup.CleanupError):
        cleanup.clean("hi", cfg(llm_backend="nope"))
