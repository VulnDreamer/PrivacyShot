"""Detector registry for PrivacyShot.

Detectors operate on OCR text blocks (text + bounding box). Each detector
module yields span matches (start, end, kind, matched_text, region); this
package converts spans to image-space boxes by estimating the sub-box of the
matched span inside its block, proportionally to character offset/length.

Extension point: to add a country, add one pattern (+ validation) and one
test in ``detectors/phone.py`` or ``detectors/id_docs.py`` and register the
region code in ``ALL_REGIONS`` below. Nothing else needs to change.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Iterable, Optional, Sequence

from . import phone as phone_mod
from . import id_docs
from . import finance
from . import labels
from ..rules import matches

# All region codes understood by --regions. "e164" and "generic" are
# cross-region detectors that are always part of "all".
PHONE_REGIONS = ("e164", "cn", "us", "uk", "de", "fr", "jp", "kr", "in", "au")
ID_REGIONS = ("cn", "us", "kr", "in", "generic")
ALL_REGIONS = tuple(dict.fromkeys(PHONE_REGIONS + ID_REGIONS))

_ALIASES = {"gb": "uk", "ca": "us", "usa": "us", "china": "cn"}


def normalize_regions(regions: Optional[Iterable[str]] | str) -> set[str]:
    """Normalize a region selection. None / 'all' -> every region."""
    if regions is None:
        return set(ALL_REGIONS)
    if isinstance(regions, str):
        parts = [p for p in regions.replace(";", ",").split(",")]
    else:
        parts = list(regions)
    out: set[str] = set()
    for p in parts:
        p = str(p).strip().lower()
        if not p:
            continue
        if p == "all":
            return set(ALL_REGIONS)
        out.add(_ALIASES.get(p, p))
    return out or set(ALL_REGIONS)


@dataclass
class TextBlock:
    text: str
    bbox: Sequence[float]  # [x0, y0, x1, y1]
    confidence: float = 1.0

    @classmethod
    def from_dict(cls, d: dict) -> "TextBlock":
        return cls(text=str(d.get("text", "")), bbox=list(d.get("bbox", [0, 0, 0, 0])),
                   confidence=float(d.get("confidence", 1.0)))


@dataclass
class Finding:
    kind: str            # phone / email / id_card / bank_card / ipv4 / secret / name / address / id_document
    text: str            # matched text
    bbox: list           # [x0, y0, x1, y1] in image pixels (estimated sub-box)
    region: str = ""     # e.g. "cn", "us", "e164", "generic"
    confidence: float = 1.0
    block_text: str = field(default="", repr=False)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("block_text", None)
        return d


# Priority when spans overlap: more specific / validated kinds win.
_PRIORITY = {
    "id_card": 0, "id_document": 1, "bank_card": 2, "phone": 3,
    "email": 4, "ipv4": 5, "secret": 6, "name": 7, "address": 8,
}


def _sub_box(block_bbox, text_len: int, start: int, end: int) -> list:
    """Estimate the box of text[start:end] inside a block, proportionally.

    Proportional fonts make the raw estimate drift (narrow glyphs such as
    digits sit left of their proportional position), which can leave the
    first/last character of a secret visible. Privacy beats precision here:
    the estimate is expanded by ~1.2 average character widths on each side
    (over-redaction is the safe failure mode for a redaction tool).
    """
    x0, y0, x1, y1 = (float(v) for v in block_bbox)
    if text_len <= 0:
        return [int(x0), int(y0), int(x1), int(y1)]
    w = x1 - x0
    char_w = w / text_len
    sx = x0 + (start / text_len) * w - 1.2 * char_w
    ex = x0 + (end / text_len) * w + 1.2 * char_w
    return [int(round(sx)), int(round(y0)), int(round(ex)), int(round(y1))]


def _spans_for_block(text: str, regions: set[str]):
    spans = []
    spans += phone_mod.find_phones(text, regions)
    spans += id_docs.find_ids(text, regions)
    spans += finance.find_finance(text)
    spans += labels.find_labelled(text, regions)
    return spans


def detect(blocks: Iterable[TextBlock | dict],
           regions: Optional[Iterable[str] | str] = None, *, rules=()) -> list[Finding]:
    """Run all detectors over text blocks. Returns de-overlapped findings."""
    region_set = normalize_regions(regions)
    findings: list[Finding] = []
    for raw in blocks:
        block = raw if isinstance(raw, TextBlock) else TextBlock.from_dict(raw)
        text = block.text or ""
        if not text.strip():
            continue
        spans = _spans_for_block(text, region_set)
        # de-overlap inside the block: sort by priority then length desc
        spans.sort(key=lambda s: (_PRIORITY.get(s[2], 99), -(s[1] - s[0])))
        kept: list[tuple] = []
        for s in spans:
            if any(not (s[1] <= k[0] or s[0] >= k[1]) for k in kept):
                continue
            kept.append(s)
        # Keep overlapping custom matches, including those inside global findings.
        kept.extend((a, b, "custom", "", "") for a, b in matches(text, rules))
        for start, end, kind, matched, region in kept:
            findings.append(Finding(
                kind=kind, text="******" if rules else matched,
                bbox=_sub_box(block.bbox, len(text), start, end),
                region=region, confidence=block.confidence,
                block_text="" if rules else text))
    findings.sort(key=lambda f: (f.bbox[1], f.bbox[0]))
    return findings
