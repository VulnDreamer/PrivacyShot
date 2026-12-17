"""Per-region identity document detectors + a global label-based fallback.

Validated formats (checksum / official invalid-range rules):
  - CN 18-digit resident ID (GB 11643 checksum)
  - US SSN (SSA invalid ranges)
  - KR resident registration number (checksum)
  - IN Aadhaar (Verhoeff checksum; grouped 4-4-4 bare, contiguous only
    with an Aadhaar/UID label context — label-context preferred)

Label-context only (worldwide fallback, never bare-pattern):
  - generic ID / passport / licence numbers following a label.
Passport numbers are NEVER matched bare — formats are too ambiguous.
"""
from __future__ import annotations

import re

# ---------- CN 18-digit ID ----------
_CN_WEIGHTS = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
_CN_CHECKS = "10X98765432"


def cn_id_check_digit(first17: str) -> str:
    total = sum(int(d) * w for d, w in zip(first17, _CN_WEIGHTS))
    return _CN_CHECKS[total % 11]


def _cn_id(m: re.Match) -> bool:
    s = m.group(0).upper()
    return len(s) == 18 and cn_id_check_digit(s[:17]) == s[17]


# ---------- US SSN ----------
def _ssn_ok(m: re.Match) -> bool:
    area, group, serial = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if area == 0 or area == 666 or area >= 900:
        return False
    if group == 0 or serial == 0:
        return False
    return True


# ---------- KR resident registration number ----------
_KR_WEIGHTS = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]


def kr_rrn_check_digit(first12: str) -> int:
    total = sum(int(d) * w for d, w in zip(first12, _KR_WEIGHTS))
    return (11 - (total % 11)) % 10


def _kr_rrn_ok(m: re.Match) -> bool:
    digits = re.sub(r"\D", "", m.group(0))
    if len(digits) != 13 or digits[6] not in "1234":
        return False
    return kr_rrn_check_digit(digits[:12]) == int(digits[12])


# ---------- IN Aadhaar (Verhoeff) ----------
_VERHOEFF_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_VERHOEFF_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]
_VERHOEFF_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_valid(number: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_check_digit(number_without_check: str) -> str:
    c = 0
    for i, ch in enumerate(reversed(number_without_check)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[(i + 1) % 8][int(ch)]]
    return str(_VERHOEFF_INV[c])


_AADHAAR_LABEL = re.compile(r"(?i)aadhaar|aadhar|आधार|\buid\b")


def _aadhaar_grouped(m: re.Match) -> bool:
    digits = re.sub(r"\D", "", m.group(0))
    return len(digits) == 12 and digits[0] in "23456789" and verhoeff_valid(digits)


# ---------- generic label-based ID (global fallback) ----------
_GENERIC_LABELS = (
    r"id\s*(?:number|no\.?|#)|national\s*id|passport\s*(?:number|no\.?)?"
    r"|driver'?s?\s*licen[cs]e\s*(?:number|no\.?)?|licen[cs]e\s*no\.?"
    r"|身份证号?|居民身份证|주민등록번호|여권\s*번호|パスポート(?:番号)?"
    r"|旅券番号|マイナンバー|personnummer|dni|nie"
)
_GENERIC_RE = re.compile(
    r"(?i)(?:" + _GENERIC_LABELS + r")\s*[:：=]?\s*([A-Za-z0-9][A-Za-z0-9\-]{4,19})"
)


def find_ids(text: str, regions: set[str]):
    out = []
    if "cn" in regions:
        for m in re.finditer(r"(?<!\d)\d{17}[\dXx](?![\dXx])", text):
            if _cn_id(m):
                out.append((m.start(), m.end(), "id_card", m.group(0), "cn"))
    if "us" in regions:
        for m in re.finditer(r"(?<!\d)(\d{3})-(\d{2})-(\d{4})(?!\d)", text):
            if _ssn_ok(m):
                out.append((m.start(), m.end(), "id_card", m.group(0), "us"))
    if "kr" in regions:
        for m in re.finditer(r"(?<!\d)\d{6}-[1-4]\d{6}(?!\d)|(?<!\d)\d{13}(?!\d)", text):
            if _kr_rrn_ok(m):
                out.append((m.start(), m.end(), "id_card", m.group(0), "kr"))
    if "in" in regions:
        for m in re.finditer(r"(?<!\d)[2-9]\d{3}[\s\-]\d{4}[\s\-]\d{4}(?!\d)", text):
            if _aadhaar_grouped(m):
                out.append((m.start(), m.end(), "id_card", m.group(0), "in"))
        # contiguous 12 digits only with label context in the same block
        if _AADHAAR_LABEL.search(text):
            for m in re.finditer(r"(?<!\d)[2-9]\d{11}(?!\d)", text):
                if verhoeff_valid(m.group(0)):
                    out.append((m.start(), m.end(), "id_card", m.group(0), "in"))
    if "generic" in regions:
        for m in _GENERIC_RE.finditer(text):
            out.append((m.start(1), m.end(1), "id_document", m.group(1), "generic"))
    return out
