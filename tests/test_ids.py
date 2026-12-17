"""ID detectors: CN checksum, US SSN rules, KR RRN checksum,
IN Aadhaar (Verhoeff), generic label-based fallback."""
from privacyshot.detectors import TextBlock, detect
from privacyshot.detectors.id_docs import verhoeff_check_digit


def ids(text, region):
    return [f for f in detect([TextBlock(text, [0, 0, 900, 30])], regions={region})
            if f.kind in ("id_card", "id_document")]


# ---- CN ----
def test_cn_id_valid():
    # 11010519491231002X is the textbook example with a correct check digit
    found = ids("身份证 11010519491231002X 复印", "cn")
    assert found and found[0].text.upper() == "11010519491231002X"


def test_cn_id_bad_checksum():
    assert ids("身份证 110105194912310021", "cn") == []
    assert ids("编号 123456789012345678", "cn") == []


# ---- US SSN ----
def test_ssn_valid():
    found = ids("SSN 078-05-1120", "us")  # SSA's own published example number
    assert found and found[0].text == "078-05-1120"


def test_ssn_invalid_ranges():
    for bad in ("000-05-1120", "666-05-1120", "900-05-1120",
                "078-00-1120", "078-05-0000"):
        assert ids(f"SSN {bad}", "us") == [], bad


# ---- KR RRN ----
def _kr_valid_rrn():
    first12 = "900101123456"  # 7th digit '1' = male, born 1900s
    weights = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]
    total = sum(int(d) * w for d, w in zip(first12, weights))
    check = (11 - (total % 11)) % 10
    return first12[:6] + "-" + first12[6:] + str(check)


def test_kr_rrn_valid():
    rrn = _kr_valid_rrn()
    found = ids(f"주민등록번호 {rrn}", "kr")
    assert found and found[0].text == rrn


def test_kr_rrn_bad_checksum():
    rrn = _kr_valid_rrn()
    bad = rrn[:-1] + str((int(rrn[-1]) + 1) % 10)
    assert ids(bad, "kr") == []


# ---- IN Aadhaar ----
def _aadhaar():
    base = "23456789012"  # 11 digits, starts with 2
    full = base + verhoeff_check_digit(base)
    return f"{full[0:4]} {full[4:8]} {full[8:12]}", full


def test_aadhaar_valid_grouped():
    grouped, _ = _aadhaar()
    found = ids(f"Aadhaar {grouped}", "in")
    assert found and found[0].region == "in"


def test_aadhaar_bad_checksum():
    grouped, full = _aadhaar()
    bad_digit = str((int(full[-1]) + 1) % 10)
    bad = f"{full[0:4]} {full[4:8]} {full[8:11]}{bad_digit}"
    assert ids(bad, "in") == []


def test_aadhaar_contiguous_needs_label():
    _, full = _aadhaar()
    assert ids(f"number {full} end", "in") == []          # no label -> no match
    assert ids(f"Aadhaar {full}", "in") != []             # label -> match


def test_aadhaar_starts_with_1_rejected():
    assert ids("1234 5678 9012", "in") == []


# ---- Generic label fallback (worldwide) ----
def test_generic_passport_by_label_only():
    found = ids("Passport No: E12345678", "generic")
    assert found and found[0].kind == "id_document" and found[0].text == "E12345678"
    # bare passport-like string without a label must NOT match
    assert ids("code E12345678 ok", "generic") == []


def test_generic_labels_multilingual():
    assert ids("身份证号：11010519491231002X", "generic") != []
    assert ids("パスポート番号: TK1234567", "generic") != []
    assert ids("National ID: AB-123456", "generic") != []
