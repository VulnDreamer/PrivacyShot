"""One valid + one invalid case per phone region."""
import pytest

from privacyshot.detectors import TextBlock, detect


def phones(text, region):
    return [f for f in detect([TextBlock(text, [0, 0, 800, 30])], regions={region})
            if f.kind == "phone"]


@pytest.mark.parametrize("region,text", [
    ("e164", "+44 20 7946 0958"),
    ("e164", "+81 90-1234-5678"),
    ("cn", "13812345678"),
    ("cn", "手机号 19987654321 谢谢"),
    ("us", "(212) 555-0147"),
    ("us", "212-555-0147"),
    ("us", "+1 415 555 0132"),
    ("uk", "07700 900123"),
    ("uk", "020 7946 0958"),
    ("de", "0151 23456789"),
    ("de", "030 901820"),
    ("fr", "06 12 34 56 78"),
    ("fr", "+33 6 12 34 56 78"),
    ("jp", "090-1234-5678"),
    ("jp", "03-1234-5678"),
    ("kr", "010-1234-5678"),
    ("kr", "01012345678"),
    ("in", "98765 43210"),
    ("in", "+91 98765 43210"),
    ("au", "0412 345 678"),
    ("au", "+61 412 345 678"),
])
def test_valid_phones(region, text):
    found = phones(text, region)
    assert found, f"expected a phone finding for {region}: {text}"
    assert found[0].region == region


@pytest.mark.parametrize("region,text", [
    ("e164", "+0123456789"),        # country code may not start with 0
    ("e164", "+123"),               # too short for E.164
    ("cn", "12345678901"),          # second digit 2 is not a CN mobile prefix
    ("cn", "1381234567"),           # 10 digits only
    ("us", "123-456-7890"),         # area code may not start with 1
    ("us", "212-155-0147"),         # exchange may not start with 1
    ("us", "911-555-0147"),         # N11 is not an area code
    ("uk", "08700 900123"),         # 08x is not mobile/geo format here
    ("uk", "07700 90012"),          # one digit short
    ("de", "0151 234"),             # far too short
    ("de", "0130 123456"),          # 013x is not a DE mobile prefix
    ("fr", "06 12 34 56"),          # one group short
    ("fr", "00 12 34 56 78"),       # starts 00
    ("jp", "090-12345-5678"),       # middle group has 5 digits
    ("jp", "090123456"),            # too short
    ("kr", "012-1234-5678"),        # 012 is not a KR mobile prefix
    ("kr", "010-1234-567"),         # last group short
    ("in", "58765 43210"),          # IN mobiles start 6-9
    ("in", "12345 67890"),          # starts with 1
    ("au", "0512 345 678"),         # AU mobiles start 04
    ("au", "0412 345 67"),          # one digit short
])
def test_invalid_phones(region, text):
    assert phones(text, region) == [], f"false positive for {region}: {text}"


def test_regions_filter_excludes_others():
    # a CN number is not reported when only US is enabled
    assert phones("call 13812345678", "us") == []
    assert phones("call 13812345678", "cn")
