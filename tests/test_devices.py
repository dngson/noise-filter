import pytest

from noise_filter.engine.devices import (
    CABLE_DOWNLOAD_URL, Device, default_output_device, find_cable_input,
    list_input_devices, looks_like_speaker, resolve_input,
)

WASAPI, MME = 1, 0
DEVS = [
    {"name": "Microphone (Realtek Audio)", "hostapi": MME, "max_input_channels": 2, "max_output_channels": 0},
    {"name": "Microphone (Realtek Audio)", "hostapi": WASAPI, "max_input_channels": 2, "max_output_channels": 0},
    {"name": "CABLE Output (VB-Audio Virtual Cable)", "hostapi": WASAPI, "max_input_channels": 2, "max_output_channels": 0},
    {"name": "CABLE Input (VB-Audio Virtual Cable)", "hostapi": WASAPI, "max_input_channels": 0, "max_output_channels": 2},
    {"name": "Speakers (Realtek(R) Audio)", "hostapi": WASAPI, "max_input_channels": 0, "max_output_channels": 2},
    {"name": "Headphones (Realtek(R) Audio)", "hostapi": WASAPI, "max_input_channels": 0, "max_output_channels": 2},
]
APIS = [
    {"name": "MME", "default_input_device": 0, "default_output_device": -1},
    {"name": "Windows WASAPI", "default_input_device": 1, "default_output_device": 4},
]


def q(): return DEVS
def h(): return APIS
def q_without_cable(): return [d for d in DEVS if "CABLE" not in d["name"]]


def test_inputs_exclude_cable_and_non_wasapi():
    assert list_input_devices(q, h) == [Device(1, "Microphone (Realtek Audio)")]


def test_find_cable():
    assert find_cable_input(q, h) == Device(3, "CABLE Input (VB-Audio Virtual Cable)")


def test_find_cable_missing():
    assert find_cable_input(q_without_cable, h) is None


def test_default_output():
    assert default_output_device(q, h) == Device(4, "Speakers (Realtek(R) Audio)")


def test_resolve_saved_name():
    assert resolve_input("Microphone (Realtek Audio)", q, h) == Device(1, "Microphone (Realtek Audio)")


def test_resolve_unknown_falls_back_to_default():
    assert resolve_input("USB mic gone", q, h) == Device(1, "Microphone (Realtek Audio)")


def test_resolve_without_default_takes_first():
    apis = [APIS[0], {**APIS[1], "default_input_device": -1}]
    assert resolve_input(None, q, lambda: apis) == Device(1, "Microphone (Realtek Audio)")


def test_resolve_no_inputs():
    assert resolve_input(None, lambda: [d for d in DEVS if d["max_input_channels"] == 0], h) is None


def test_no_wasapi_host_returns_nothing():
    assert list_input_devices(q, lambda: [APIS[0]]) == [] and find_cable_input(q, lambda: [APIS[0]]) is None


@pytest.mark.parametrize("name,exp", [("Speakers (Realtek(R) Audio)", True), ("Loa ngoài", True),
                                      ("Headphones (Realtek(R) Audio)", False), ("Tai nghe Bluetooth", False),
                                      ("Realtek(R) Audio", True), ("USB Headset", False)])
def test_looks_like_speaker(name, exp):
    assert looks_like_speaker(name) is exp


def test_download_url():
    assert CABLE_DOWNLOAD_URL == "https://vb-audio.com/Cable/"


def test_refresh_reinitialises_portaudio(monkeypatch):
    import sounddevice as sd
    from noise_filter.engine import devices
    calls = []
    monkeypatch.setattr(sd, "_terminate", lambda: calls.append("terminate"))
    monkeypatch.setattr(sd, "_initialize", lambda: calls.append("initialize"))
    devices.refresh()
    assert calls == ["terminate", "initialize"]
