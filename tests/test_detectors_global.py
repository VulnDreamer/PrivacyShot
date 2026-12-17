"""Global detectors: email, IPv4, bank card (Luhn), secrets, names, addresses."""
from privacyshot.detectors import TextBlock, detect


def kinds(text, regions=None):
    return [(f.kind, f.text, f.region) for f in detect([TextBlock(text, [0, 0, 800, 30])], regions=regions)]


def test_email_and_ipv4():
    out = kinds("mail me at zhang.wei+test@example.co.uk or 10.0.0.255")
    assert ("email", "zhang.wei+test@example.co.uk", "") in out
    assert ("ipv4", "10.0.0.255", "") in out


def test_ipv4_invalid_octet():
    assert not [f for f in kinds("server 999.1.1.1 down") if f[0] == "ipv4"]


def test_bank_card_luhn_valid_and_invalid():
    assert ("bank_card", "4111111111111111", "") in kinds("Card: 4111111111111111")
    assert ("bank_card", "4111 1111 1111 1111", "") in kinds("Card: 4111 1111 1111 1111")
    assert not [f for f in kinds("Card: 4111111111111112") if f[0] == "bank_card"]
    assert not [f for f in kinds("Card: 1234567812345678") if f[0] == "bank_card"]


def test_secret_by_label():
    out = kinds("Password: hunter2!  api_key=sk-abcdef123456  密码：mima-7788")
    secrets = [t for k, t, _ in out if k == "secret"]
    assert "hunter2!" in secrets
    assert "sk-abcdef123456" in secrets
    assert "mima-7788" in secrets


def test_name_and_address_by_label():
    out = kinds("姓名：李雷 收件人: Han Meimei")
    names = [t for k, t, _ in out if k == "name"]
    assert "李雷" in names and "Han" in names or "李雷" in names
    out2 = kinds("地址：北京市海淀区中关村大街1号")
    assert any(k == "address" and "北京市海淀区中关村大街1号" in t for k, t, _ in out2)
    out3 = kinds("Address: 123 Example Road, Springfield")
    assert any(k == "address" for k, _, _ in out3)


def test_no_false_positive_on_ordinary_numbers():
    text = "Order 20261217 total 3999 items 42 version 3.14159 year 2026"
    out = kinds(text, regions={"cn", "us", "in"})
    assert out == []


def test_sub_box_estimation():
    # block 0..1000 wide, phone starts at char 7 of 18 chars.
    # Sub-boxes are SAFETY-EXPANDED (~1.2 char widths per side, see
    # detectors._sub_box): a tight proportional box left edge characters
    # peeking out on proportional fonts, which is the unsafe failure mode
    # for a redaction tool. So the box must COVER the proportional span
    # with margin, not match it exactly.
    block = TextBlock("Phone: 13812345678", [0, 0, 1000, 40])
    f = detect([block], regions={"cn"})[0]
    assert f.kind == "phone"
    prop_start = round(7 / 18 * 1000)
    char_w = 1000 / 18
    assert prop_start - 1.6 * char_w <= f.bbox[0] <= prop_start - 0.8 * char_w
    assert 1000 + 0.8 * char_w <= f.bbox[2] <= 1000 + 1.6 * char_w
    assert f.bbox[1] == 0 and f.bbox[3] == 40
