import pytest

from noise_filter.config import ATTEN_MAX_DB, Settings, load_settings, save_settings


def test_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    save_settings(Settings(input_device="Realtek Mic", atten_db=55.0, autostart=True), p)
    assert load_settings(p) == Settings(input_device="Realtek Mic", atten_db=55.0, autostart=True)


def test_save_creates_parent_folder(tmp_path):
    p = tmp_path / "a" / "b" / "s.json"
    save_settings(Settings(monitor=True), p)
    assert load_settings(p) == Settings(monitor=True)


def test_missing_file_gives_defaults(tmp_path):
    assert load_settings(tmp_path / "nope.json") == Settings()


@pytest.mark.parametrize("content", ["", "{not json", "[]", '{"atten_db": "loud"}'])
def test_corrupt_file_gives_defaults(tmp_path, content):
    p = tmp_path / "s.json"
    p.write_text(content, encoding="utf-8")
    assert load_settings(p) == Settings()


def test_atten_clamped(tmp_path):
    p = tmp_path / "s.json"
    p.write_text('{"atten_db": 500}', encoding="utf-8")
    assert load_settings(p).atten_db == ATTEN_MAX_DB


def test_unknown_keys_ignored(tmp_path):
    p = tmp_path / "s.json"
    p.write_text('{"foo": 1, "monitor": true}', encoding="utf-8")
    assert load_settings(p) == Settings(monitor=True)


def test_vietnamese_device_name_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    save_settings(Settings(input_device="Micrô (Tai nghe Bluetooth)"), p)
    assert load_settings(p).input_device == "Micrô (Tai nghe Bluetooth)"


def test_shortcuts_for_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    save_settings(Settings(shortcuts_for=r"D:\Apps\NoiseFilter.exe"), p)
    assert load_settings(p).shortcuts_for == r"D:\Apps\NoiseFilter.exe"


@pytest.mark.parametrize("content", ["[" * 100_000, '{"a":' * 100_000])
def test_deeply_nested_json_gives_defaults(tmp_path, content):
    p = tmp_path / "s.json"
    p.write_text(content, encoding="utf-8")
    assert load_settings(p) == Settings()


@pytest.mark.parametrize("field", ["input_device", "shortcuts_for"])
def test_unwritable_strings_give_defaults(tmp_path, field):
    p = tmp_path / "s.json"
    p.write_text('{"%s": "Mic\\ud800"}' % field, encoding="utf-8")   # JSON escape for a lone surrogate
    assert load_settings(p) == Settings()


def test_echo_cancel_is_on_for_settings_saved_before_it_existed(tmp_path):
    p = tmp_path / "s.json"
    p.write_text('{"filter_enabled": false}', encoding="utf-8")
    assert load_settings(p).echo_cancel is True


def test_echo_cancel_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    save_settings(Settings(echo_cancel=False), p)
    assert load_settings(p).echo_cancel is False
