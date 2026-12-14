import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="SendInput is Windows-only")


@pytest.fixture
def captured(monkeypatch):
    from whisperkey import inject

    sent = []
    monkeypatch.setattr(inject, "_send", lambda events: sent.extend(events))
    monkeypatch.setattr(inject.time, "sleep", lambda s: None)
    return inject, sent


def units(inject, sent):
    downs = [e for e in sent if not e.union.ki.dwFlags & inject.KEYEVENTF_KEYUP]
    return [e.union.ki.wScan for e in downs if e.union.ki.dwFlags & inject.KEYEVENTF_UNICODE]


def test_ascii_is_one_unit_per_char(captured):
    inject, sent = captured
    inject.type_text("hi")
    assert units(inject, sent) == [ord("h"), ord("i")]
    assert len(sent) == 4  # key down + key up per char


def test_emoji_uses_surrogate_pair(captured):
    inject, sent = captured
    inject.type_text("😀")
    assert units(inject, sent) == [0xD83D, 0xDE00]


def test_newline_is_enter_key(captured):
    inject, sent = captured
    inject.type_text("a\r\nb")
    vks = [e.union.ki.wVk for e in sent]
    assert inject.VK_RETURN in vks
    assert units(inject, sent) == [ord("a"), ord("b")]
