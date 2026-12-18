import json
from pathlib import Path

import pytest
from PIL import Image

from privacyshot.detectors import detect
from privacyshot.ocr import extract_blocks

ROOT = Path(__file__).resolve().parents[1] / "testdata"


def test_offline_reference_images():
    pytest.importorskip("rapidocr_onnxruntime")
    for case in json.loads((ROOT / "images.json").read_text(encoding="utf-8")):
        with Image.open(ROOT / case["file"]) as image:
            blocks, status = extract_blocks(image, "rapidocr")
        assert status["backend"] == "rapidocr"
        found = detect(blocks, rules=case.get("rules", []))
        assert sorted(hit.kind for hit in found) == case["expected"], case["file"]
