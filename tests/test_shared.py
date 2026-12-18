import json
import runpy
from pathlib import Path

from privacyshot.detectors import detect

ROOT = Path(__file__).resolve().parents[1]


def test_shared_reference_cases():
    cases = json.loads((ROOT / "testdata/cases.json").read_text(encoding="utf-8"))
    assert len(cases) >= 78
    for case in cases:
        actual = detect(case["blocks"], case["regions"])
        assert [f.to_dict() for f in actual] == case["expected"], case


def test_generated_kotlin_rules_are_current():
    module = runpy.run_path(str(ROOT / "tools/sync_rules.py"))
    assert module["TARGET"].read_text(encoding="utf-8") == module["render"]()
