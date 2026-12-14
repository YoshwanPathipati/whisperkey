import json

from whisperkey import config


def use_tmp(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")


def test_defaults_when_no_file(monkeypatch, tmp_path):
    use_tmp(monkeypatch, tmp_path)
    c = config.Config()
    assert c["hotkey"] == "right ctrl"
    assert c["llm_backend"] == "ollama"


def test_unknown_keys_on_disk_are_ignored(monkeypatch, tmp_path):
    use_tmp(monkeypatch, tmp_path)
    (tmp_path / "config.json").write_text(json.dumps({"hotkey": "f8", "evil": 1}))
    c = config.Config()
    assert c["hotkey"] == "f8"
    assert c.get("evil") is None


def test_corrupt_file_falls_back_to_defaults(monkeypatch, tmp_path):
    use_tmp(monkeypatch, tmp_path)
    (tmp_path / "config.json").write_text("{not json")
    assert config.Config()["whisper_model"] == "small"


def test_save_round_trip(monkeypatch, tmp_path):
    use_tmp(monkeypatch, tmp_path)
    c = config.Config()
    c["hotkey_mode"] = "toggle"
    c.save()
    assert config.Config()["hotkey_mode"] == "toggle"


def test_api_keys_are_never_stored(monkeypatch, tmp_path):
    use_tmp(monkeypatch, tmp_path)
    config.Config().save()
    on_disk = json.loads((tmp_path / "config.json").read_text())
    assert not any(k.endswith("_api_key") for k in on_disk)
