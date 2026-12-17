"""Per-region phone number detectors.

Adding a country = add one entry in PATTERNS (+ a validator if the format
needs sanity checks) and one valid/invalid test pair.

Ambiguity rule: where a national format could collide with ordinary digit
strings, the pattern requires a country-code prefix, separators, or
parentheses. E.164 (``+<country code> ...``) is always tried first and wins
over national patterns on overlapping spans.
"""
from __future__ import annotations

import re

# Each entry: (region, compiled regex, validator-or-None)
# Validator receives the regex match and returns True if sane.


def _nanp_ok(m: re.Match) -> bool:
    area, exchange = m.group("area"), m.group("exch")
    if area[1:] == "11":      # N11 codes (211, 911, ...) are not area codes
        return False
    if exchange[1:] == "11":
        return False
    return True


def _e164_ok(m: re.Match) -> bool:
    digits = re.sub(r"\D", "", m.group(0))
    return 8 <= len(digits) <= 15 and not digits.startswith("0")


PATTERNS: list[tuple[str, re.Pattern, object]] = [
    # E.164 international: +<cc> then digits, optional spaces/hyphens
    ("e164", re.compile(r"\+\d[\d\s\-]{6,20}\d"), _e164_ok),
    # CN mobile: 1[3-9] + 9 digits, bare
    ("cn", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), None),
    # US/CA NANP: (212) 555-0147 / 212-555-0147 / +1 212 555 0147
    ("us", re.compile(
        r"(?<!\d)(?:\+?1[\s.\-])?\(?(?P<area>[2-9]\d{2})\)?[\s.\-]"
        r"(?P<exch>[2-9]\d{2})[\s.\-](?P<sub>\d{4})(?!\d)"), _nanp_ok),
    # UK: mobile 07xxx, London 020, other geographic 0xxx(x)
    ("uk", re.compile(
        r"(?<!\d)(?:\+44\s?|0)(?:7\d{3}\s?\d{6}|20\s?\d{4}\s?\d{4}"
        r"|1\d{3}\s?\d{3}\s?\d{3,4}|1\d{2}\s?\d{4}\s?\d{4})(?!\d)"), None),
    # DE: mobile 015x/016x/017x; landline limited to major metro area
    # codes (030 Berlin, 040 Hamburg, 089 Munich, 069 Frankfurt,
    # 0221 Cologne, 0211 Duesseldorf) to keep false positives down
    ("de", re.compile(
        r"(?<!\d)(?:\+49\s?|0)1[5-7]\d\s?\d{3,4}\s?\d{4}(?!\d)"
        r"|(?<!\d)(?:\+49\s?|0)(?:30|40|89|69|221|211)[\s\-]\d{3,8}(?!\d)"), None),
    # FR: 0X or +33 X, then 4 groups of 2 digits
    ("fr", re.compile(
        r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.\-]?\d{2}){4}(?!\d)"), None),
    # JP: mobile 070/080/090-xxxx-xxxx; landline 03/06-xxxx-xxxx or
    # 3-digit area code 0xx-xxx-xxxx, hyphens required
    ("jp", re.compile(
        r"(?<!\d)(?:\+81[\s\-]?|0)(?:70|80|90)[\s\-]?\d{4}[\s\-]?\d{4}(?!\d)"
        r"|(?<!\d)0(?:3|6)[\s\-]\d{4}[\s\-]\d{4}(?!\d)"
        r"|(?<!\d)0\d{2}[\s\-]\d{3}[\s\-]\d{4}(?!\d)"), None),
    # KR: mobile 010-xxxx-xxxx (also 011/016..019 legacy with separators)
    ("kr", re.compile(
        r"(?<!\d)(?:\+82[\s\-]?|0)1[016789][\s\-]\d{3,4}[\s\-]\d{4}(?!\d)"
        r"|(?<!\d)(?:\+82[\s\-]?|0)10\d{8}(?!\d)"), None),
    # IN: mobile starting 6-9, 10 digits, optional +91 / leading 0 / 5-5 split
    ("in", re.compile(
        r"(?<!\d)(?:\+91[\s\-]?|0)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)"), None),
    # AU: mobile 04xx xxx xxx
    ("au", re.compile(
        r"(?<!\d)(?:\+61\s?|0)4\d{2}[\s\-]?\d{3}[\s\-]?\d{3}(?!\d)"), None),
]


def find_phones(text: str, regions: set[str]):
    out = []
    for region, pattern, validator in PATTERNS:
        if region not in regions:
            continue
        for m in pattern.finditer(text):
            if validator is not None and not validator(m):
                continue
            out.append((m.start(), m.end(), "phone", m.group(0), region))
    return out
