"""Capture actual detector inputs from the reference suite. Synthetic data only."""
import json
import sys
from pathlib import Path

import pytest
from privacyshot import detectors

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "testdata" / "cases.json"
original = detectors.detect
cases = []


def record(blocks, regions=None):
    blocks = [b if isinstance(b, detectors.TextBlock) else detectors.TextBlock.from_dict(b)
              for b in blocks]
    findings = original(blocks, regions)
    case = {"blocks": [vars(b) for b in blocks],
            "regions": sorted(detectors.normalize_regions(regions)),
            "expected": [f.to_dict() for f in findings]}
    if case not in cases:
        cases.append(case)
    return findings


if __name__ == "__main__":
    detectors.detect = record
    result = pytest.main(["-q", *[str(ROOT / f"tests/test_{name}.py") for name in
                         ("phones", "ids", "detectors_global", "coverage_safety", "cli_and_web", "redact")]])
    if result:
        sys.exit(result)
    for text in ["🤝 Name: Mary Jane Watson", "Passport No: AB12345", "张三 上海市 101 号",
                 "Name:Zhang WeiPhone:13812345678", "姓名：王小明", "密码：test-1234",
                 "收件地址：北京市海淀区中关村大街1号", "test@example.org", "US +1 415 555 0132",
                 "token=example-0001", "2099-12-31", "身份证号：11010519491231002X"]:
        record([detectors.TextBlock(text, [1, 3, 852, 35], 0.94)])
    CASES.parent.mkdir(exist_ok=True)
    CASES.write_text("[\n" + ",\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n]\n",
                     encoding="utf-8")
    print(len(cases), "unique detector cases")
