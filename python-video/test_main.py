from pathlib import Path

import main


def test_telugu_font_detection_prefers_noto(monkeypatch):
    calls = []
    monkeypatch.setattr(Path, "exists", lambda self: True)

    def fake_truetype(path, size):
        calls.append(path)
        return object()

    monkeypatch.setattr(main.ImageFont, "truetype", fake_truetype)
    main.find_font(32, "హైదరాబాద్")
    assert "NotoSansTelugu" in calls[0]


def test_english_font_uses_dejavu_first(monkeypatch):
    calls = []
    monkeypatch.setattr(Path, "exists", lambda self: True)

    def fake_truetype(path, size):
        calls.append(path)
        return object()

    monkeypatch.setattr(main.ImageFont, "truetype", fake_truetype)
    main.find_font(32, "Hyderabad")
    assert "DejaVuSans-Bold.ttf" in calls[0]


def test_title_card_renders_expected_dimensions(tmp_path):
    output = tmp_path / "title.jpg"
    main.make_title_card("Hyderabad at sunrise", output, (360, 640), 0)
    with main.Image.open(output) as image:
        assert image.size == (360, 640)
        assert image.format == "JPEG"


def test_supported_aspect_ratios_have_dimensions():
    assert main.WIDTH_HEIGHT["9:16"] == (720, 1280)
    assert main.WIDTH_HEIGHT["16:9"] == (1280, 720)
    assert main.WIDTH_HEIGHT["1:1"] == (720, 720)
