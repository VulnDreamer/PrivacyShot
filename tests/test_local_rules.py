import json
import hashlib

import pytest
from PIL import Image
from privacyshot import ocr, rules
from privacyshot.cli import main
from privacyshot.detectors import detect, TextBlock


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(rules, "default_path", lambda: tmp_path / ".privacyshot/rules.json")


def test_local_lifecycle():
    block = TextBlock("ABcd42", [0, 0, 60, 20])
    item = {"text": "  abCD42 "}
    rules.save_rules([item])
    hit, = detect([block], rules=rules.load_rules())
    assert hit.kind == "custom" and hit.text == "******" and not hit.block_text
    assert hit.bbox == [-12, 0, 72, 20]
    for field in ({"enabled": False}, {"case_sensitive": True}):
        assert not detect([block], rules=[dict(item, **field)])
    rules.save_rules([])
    assert not detect([block], rules=rules.load_rules())


def test_regex_and_overlap():
    block = TextBlock("ABcd42 13812345678", [0, 0, 180, 20])
    hits = detect([block], rules=[{"text": r"cd\d+", "mode": "regex"}, {"text": "3456"}])
    assert sorted(h.kind for h in hits) == ["custom", "custom", "phone"]
    assert hits[0].bbox == [8, 0, 72, 20]
    assert "3456" not in str(hits)
    assert detect([block], rules=[{"text": "x*", "mode": "regex"}])[0].kind == "phone"


@pytest.mark.parametrize("item", [{"text": "private42[", "mode": "regex"},
                                 {"text": " "}, {"text": "x", "enabled": "no"}])
def test_invalid_rule_is_safe(item, capsys, tmp_path):
    rules.save_rules([{"text": "good"}])
    with pytest.raises(rules.RuleError):
        rules.save_rules([item])
    assert rules.load_rules() == [{"text": "good"}]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps([item]))
    assert main(["scan", "input.png", "--rules", str(path)]) == 1
    assert "private42" not in str(capsys.readouterr())
    assert not detect([TextBlock("private42", [0, 0, 90, 20])], rules=[item])


def test_cli_no_rule_disclosure_or_overwrite(tmp_path, capsys):
    value = "FakeUID42"
    source = tmp_path / (value + ".png")
    Image.new("RGB", (400, 100), "white").save(source)
    before = hashlib.sha256(source.read_bytes()).digest()
    blocks = tmp_path / (value + ".json")
    blocks.write_text(json.dumps([{"text": value, "bbox": [12, 10, 112, 40]},
                                  {"text": "a " + value + " end", "bbox": [0, 55, 300, 90]}]))
    rules.save_rules([{"text": value, "name": value}])
    args = [str(source), "--blocks", str(blocks)]
    assert main(["scan", *args, "-o", str(source)]) == 1
    assert main(["scan", *args]) == 0
    out = capsys.readouterr()
    assert value not in str(out)
    assert len(json.loads(out.out)["findings"]) == 2
    assert main(["redact", *args, "--rules", str(rules.default_path())]) == 0
    assert value not in str(capsys.readouterr())
    image = Image.open(tmp_path / "PrivacyShot_redacted.png")
    assert not image.crop((12, 10, 112, 40)).getbbox()
    assert not image.crop((40, 55, 220, 90)).getbbox()
    assert hashlib.sha256(source.read_bytes()).digest() == before


def test_rapid_geometry(monkeypatch):
    monkeypatch.setattr(ocr, "find_spec", lambda _: True)
    rows = [([[2.4, 4], [92, -1], [103, 22], [3, 25]], "Example", .98)]
    monkeypatch.setattr(ocr, "_engine", lambda: lambda image: (rows, None))
    blocks, status = ocr.extract_blocks(Image.new("RGB", (100, 40)))
    assert status["backend"] == "rapidocr"
    assert blocks == [TextBlock("Example", [2, 0, 100, 25], .98)]


def test_rapid_failure_and_missing(monkeypatch):
    monkeypatch.setattr(ocr.shutil, "which", lambda _: None)
    for spec in [None, True]:
        monkeypatch.setattr(ocr, "find_spec", lambda _: spec)
        monkeypatch.setattr(ocr, "_engine", lambda: 1 / 0)
        blocks, status = ocr.extract_blocks(Image.new("RGB", (100, 40)))
        assert not blocks and not status["available"]
