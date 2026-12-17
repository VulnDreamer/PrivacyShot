"""Global detectors: email, IPv4, bank cards (Luhn). These formats are
not region-specific."""
from __future__ import annotations

import re

_EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w-])")
_IPV4_RE = re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")
_CARD_GROUPED_RE = re.compile(r"(?<!\d)\d{4}[\s\-]\d{4}[\s\-]\d{4}[\s\-]\d{4}(?:[\s\-]\d{3})?(?!\d)")
_CARD_PLAIN_RE = re.compile(r"(?<!\d)\d{16,19}(?!\d)")


def luhn_valid(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def _ipv4_ok(m: re.Match) -> bool:
    return all(0 <= int(p) <= 255 for p in m.group(0).split("."))


def find_finance(text: str):
    out = []
    for m in _EMAIL_RE.finditer(text):
        out.append((m.start(), m.end(), "email", m.group(0), ""))
    for m in _IPV4_RE.finditer(text):
        if _ipv4_ok(m):
            out.append((m.start(), m.end(), "ipv4", m.group(0), ""))
    seen = []
    for rx in (_CARD_GROUPED_RE, _CARD_PLAIN_RE):
        for m in rx.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))
            if 16 <= len(digits) <= 19 and luhn_valid(digits):
                if any(not (m.end() <= s or m.start() >= e) for s, e in seen):
                    continue
                seen.append((m.start(), m.end()))
                out.append((m.start(), m.end(), "bank_card", m.group(0), ""))
    return out
