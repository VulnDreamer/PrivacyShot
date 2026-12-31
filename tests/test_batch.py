"""Local batch preview regression checks."""
import base64
import io
import zipfile

from PIL import Image
import pytest

from privacyshot.web import _encode_image, api_archive, qr_boxes


def test_numbered_archive_round_trip():
    images = [_encode_image(Image.new("RGB", (9, 7), color))
              for color in ("black", "white")]
    data = api_archive({"images": images})["archive"]
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(data))) as archive:
        assert archive.namelist() == ["PrivacyShot-01.png", "PrivacyShot-02.png"]
        for name, original in zip(archive.namelist(), images):
            assert archive.read(name) == base64.b64decode(original)


@pytest.mark.parametrize("images", [[], ["AAAA"], ["AAAA"] * 21])
def test_reject_invalid_archive(images):
    with pytest.raises(ValueError):
        api_archive({"images": images})


def test_qr_locator():
    pytest.importorskip("cv2")
    qr = pytest.importorskip("qrcode")
    image = qr.make("sample").convert("RGB")
    boxes = qr_boxes(image)
    assert len(boxes) == 1
    x, y, right, bottom = boxes[0]
    assert x < image.width / 2 < right and y < image.height / 2 < bottom


def test_tall_screenshot_coordinates(monkeypatch):
    from privacyshot import ocr
    from privacyshot.detectors import TextBlock
    tiles = iter([[TextBlock("first", [1, 1900, 80, 1930])],
                  [TextBlock("first", [1, 44, 80, 74]), TextBlock("last", [1, 900, 80, 935])]])
    monkeypatch.setattr(ocr, "_rapid_tile", lambda tile: next(tiles))
    result = ocr._rapid_blocks(Image.new("RGB", (100, 3000)))
    assert [b.bbox for b in result] == [[1, 1900, 80, 1930], [1, 2756, 80, 2791]]
