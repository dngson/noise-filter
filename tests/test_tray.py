from noise_filter.ui import icon
from noise_filter.ui.tray import make_icon


def test_icon_file_ships_with_package():
    assert icon.icon_path().is_file()


def test_tray_icon_is_logo_with_status_dot():
    img = make_icon((200, 30, 30))
    assert img.size == (64, 64) and img.mode == "RGBA"
    # status dot sits in the bottom-right corner, in the status colour
    assert img.getpixel((54, 54))[:3] == (200, 30, 30)
    # the rest is the logo (green), not a flat status disc
    r, g, b, a = img.getpixel((20, 20))
    assert a > 200 and g > r and g > b


def test_status_dot_follows_colour():
    assert make_icon((0, 200, 0)).getpixel((54, 54))[:3] == (0, 200, 0)
