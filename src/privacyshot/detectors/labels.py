"""Label-context detectors: secrets, person names, addresses.

These rely on a label (``Password:``, ``姓名：`` ...) followed by a value.
Only the VALUE span is reported, not the label itself.
"""
from __future__ import annotations

import re

_SECRET_RE = re.compile(
    r"(?i)(?:password|passwd|pwd|passcode|token|api[\s_\-]?key|secret"
    r"|access[\s_\-]?key|auth|密码|口令|密钥|秘钥|驗證碼|验证码)"
    r"\s*[:：=]\s*(\S{4,})"
)
_NAME_LABEL_RE = re.compile(
    r"(?:姓名|收件人|联系人|联络人|名字|Name|Full\s*Name|Recipient)"
    r"\s*[:：]\s*", re.IGNORECASE
)
# Words that start a new labelled field on the same line; a name value must
# stop before them (e.g. "Name: Zhang Wei  Phone: 138...").
_FIELD_WORDS = {
    "phone", "tel", "mobile", "email", "e-mail", "card", "ip", "password",
    "passwd", "pwd", "token", "address", "id", "account", "user", "username",
}


def _name_value(text: str, pos: int):
    """Parse a person-name value starting at pos. Returns (value, end) or None.

    Latin names may be several words ("Zhang Wei", "Mary Jane Watson");
    CJK names are a single unspaced token. Stops at punctuation, digits, or
    the next field label on the same line.
    """
    rest = text[pos:]
    if not rest:
        return None
    # CJK / unspaced token first.
    m = re.match(r"[^A-Za-z\s,，;；:：]{2,30}", rest)
    if m and any("一" <= ch <= "鿿" for ch in m.group(0)):
        return m.group(0), pos + m.end()
    words = []
    end = pos
    for m in re.finditer(r"[A-Za-z][A-Za-z.'\-]*", rest):
        word = m.group(0)
        if rest[m.end():m.end() + 1] in (":", "："):
            # OCR may join the last name to the next field, e.g. WeiPhone:.
            joined = next((field for field in sorted(_FIELD_WORDS, key=len, reverse=True)
                           if len(word) > len(field) and word.endswith(field.title())), None)
            if joined:
                words.append(word[:-len(joined)])
                end = pos + m.end() - len(joined)
                break
            if words:
                break
        if words and word.lower() in _FIELD_WORDS:
            break
        if words and m.start() - (end - pos) > 2:  # gap too wide: new field
            break
        words.append(word)
        end = pos + m.end()
        if len(words) >= 4:
            break
    if not words:
        # Fallback: any single unspaced token (usernames etc.).
        m = re.match(r"[^\s,，;；:：]{2,30}", rest)
        if m:
            return m.group(0), pos + m.end()
        return None
    return " ".join(words), end
_ADDRESS_RE = re.compile(
    r"(?:地址|住址|收货地址|收件地址|Address|Home\s*Address)"
    r"\s*[:：]\s*(.+)$", re.IGNORECASE
)


def find_labelled(text: str, regions: set[str]):
    out = []
    for m in _SECRET_RE.finditer(text):
        out.append((m.start(1), m.end(1), "secret", m.group(1), ""))
    for m in _NAME_LABEL_RE.finditer(text):
        parsed = _name_value(text, m.end())
        if parsed:
            value, end = parsed
            out.append((m.end(), end, "name", value, ""))
    for m in _ADDRESS_RE.finditer(text):
        value = m.group(1).strip()
        if value:
            start = m.start(1) + (len(m.group(1)) - len(m.group(1).lstrip()))
            out.append((start, start + len(value), "address", value, ""))
    return out
