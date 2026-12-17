from PIL import Image

from privacyshot.redact import apply_redactions, normalize_box


def _img():
    return Image.new("RGB", (100, 60), (255, 255, 255))


def test_black_changes_inside_not_outside_and_input_untouched():
    img = _img()
    out = apply_redactions(img, [[20, 20, 60, 40]], style="black", padding=0)
    assert out.getpixel((40, 30)) == (0, 0, 0)
    assert out.getpixel((5, 5)) == (255, 255, 255)
    assert img.getpixel((40, 30)) == (255, 255, 255)  # original object untouched


def test_mosaic_and_blur_change_pixels():
    for style in ("mosaic", "blur"):
        img = _img()
        # put a sharp black/white edge inside the box so mosaic/blur must change it
        for x in range(20, 40):
            for y in range(20, 40):
                img.putpixel((x, y), (0, 0, 0))
        out = apply_redactions(img, [[20, 20, 60, 40]], style=style, padding=0)
        assert out.getpixel((45, 30)) != (255, 255, 255), style
        assert out.getpixel((5, 5)) == (255, 255, 255), style


def test_padding_and_clamping():
    assert normalize_box([-10, -5, 500, 500], 100, 60, padding=2) == (0, 0, 100, 60)
    assert normalize_box([10, 10, 20, 20], 100, 60, padding=3) == (7, 7, 23, 23)
    assert normalize_box([50, 50, 50, 50], 100, 60) is None


def test_unknown_style_rejected():
    import pytest
    with pytest.raises(ValueError):
        apply_redactions(_img(), [[0, 0, 10, 10]], style="sparkles")
