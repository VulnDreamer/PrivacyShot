# PrivacyShot

```text
  ██████╗ ██████╗ ██╗██╗   ██╗ █████╗  ██████╗██╗   ██╗
  ██╔══██╗██╔══██╗██║██║   ██║██╔══██╗██╔════╝╚██╗ ██╔╝
  ██████╔╝██████╔╝██║██║   ██║███████║██║      ╚████╔╝
  ██╔═══╝ ██╔══██╗██║╚██╗ ██╔╝██╔══██║██║       ╚██╔╝
  ██║     ██║  ██║██║ ╚████╔╝ ██║  ██║╚██████╗   ██║
  ╚═╝     ╚═╝  ╚═╝╚═╝  ╚═══╝  ╚═╝  ╚═╝ ╚═════╝   ╚═╝
  ███████╗██╗  ██╗ ██████╗ ████████╗
  ██╔════╝██║  ██║██╔═══██╗╚══██╔══╝
  ███████╗███████║██║   ██║   ██║
  ╚════██║██╔══██║██║   ██║   ██║
  ███████║██║  ██║╚██████╔╝   ██║
  ╚══════╝╚═╝  ╚═╝ ╚═════╝    ╚═╝
        mask it before you share it · 100% local
```

Local-only screenshot privacy redaction. Drop in a screenshot, PrivacyShot
finds phone numbers, ID numbers, bank cards, emails and secrets in the text,
and covers them — **on your machine only. No upload, no network, ever.**
The original file is never overwritten.

## Install

```bash
pip install -e .            # core (Pillow only)
pip install -e ".[ocr]"     # + pytesseract (also needs the tesseract binary)
```

OCR is **optional and pluggable**. Without tesseract, detection still works
on supplied text blocks (`--blocks`), and the web UI still supports fully
manual box drawing. PrivacyShot never pretends OCR succeeded when it is
unavailable: `scan` prints a clear warning, returns empty findings and
exits with code **2**.

## Usage

```bash
# 1) Synthetic end-to-end demo (no OCR needed)
privacyshot demo --out demo_output

# 2) Scan: JSON report of findings
privacyshot scan shot.png --blocks blocks.json --regions cn,us,uk
privacyshot scan shot.png            # uses OCR if tesseract is installed

# 3) Redact: writes shot_redacted.png next to the original
privacyshot redact shot.png --blocks blocks.json --style black
privacyshot redact shot.png --style mosaic --regions all

# 4) Local web UI (stdlib only, http://127.0.0.1:8765)
privacyshot serve
```

Blocks JSON format (OCR output or your own):

```json
[{"text": "Call 13812345678", "bbox": [10, 20, 300, 50], "confidence": 0.99}]
```

Redaction styles: `black` (solid, safest), `mosaic` (pixelate), `blur`
(Gaussian). Boxes are padded slightly and clamped to the image.

Web UI: drag & drop an image → Auto-detect → click a box to remove it,
drag on the image to add a manual box → choose a style → Export.

## Coverage (v0.1.0)

Phone and ID formats are handled by a **pluggable per-region registry**
(`src/privacyshot/detectors/phone.py`, `id_docs.py`). Adding a country =
adding one pattern (+ validator) and one test. Coverage is deliberately
**not** worldwide-complete yet; the table below is the honest state.

### Phone numbers

| Region | Format | Validation |
|---|---|---|
| Any | E.164 (`+<cc> …`) | digit count 8–15, cc ≠ 0 |
| CN | mobile `1[3-9]…` (11 digits) | pattern |
| US/CA | NANP `(212) 555-0147`, `+1 …` | area/exchange sanity, N11 rejected |
| UK | mobile `07…`, London `020…`, geographic `01…` | pattern |
| DE | mobile `015x/016x/017x`; major metro landlines (030, 040, 089, 069, 0221, 0211) | pattern |
| FR | `0X` / `+33 X` + 4×2 digits | pattern |
| JP | mobile `070/080/090-…`; landline `03/06-…`, `0xx-xxx-xxxx` | pattern, hyphens for landlines |
| KR | mobile `010/011/016–019` | pattern |
| IN | mobile starting 6–9, optional `+91` | pattern |
| AU | mobile `04xx …` | pattern |

Ambiguous short national formats require a country-code prefix, separators
or parentheses to reduce false positives. Use `--regions cn,us,...`
(default `all`) to limit detection to the regions you expect.

### ID documents

| Region | Document | Validation |
|---|---|---|
| CN | 18-digit resident ID | **checksum (GB 11643)** |
| US | SSN `###-##-####` | **SSA invalid ranges** (area 000/666/900–999, group 00, serial 0000 rejected) |
| KR | Resident registration number | **checksum** |
| IN | Aadhaar (grouped 4-4-4) | **Verhoeff checksum**; contiguous 12 digits only with an Aadhaar/UID label |
| Worldwide | ID / passport / licence numbers | **label-context only** (`ID number:`, `Passport No:`, `身份证号：`, `주민등록번호`, `パスポート番号`, …) — passport numbers are never matched bare |

### Global (not region-specific)

| Kind | Validation |
|---|---|
| Bank card (16–19 digits, plain or grouped) | **Luhn** |
| Email | pattern |
| IPv4 | each octet 0–255 |
| Secret (`Password:` / `token=` / `密码：` / `密钥：` …) | label + value |
| Name (`姓名：` / `Name:` / `收件人:` …) | label + value |
| Address (`地址：` / `Address:` …) | label + rest of line |

## Privacy promise

- 100% local processing; no network calls in code or dependencies (Pillow only).
- Originals are never overwritten (the CLI refuses `-o` equal to the input).
- OCR, when installed, also runs locally (tesseract).

## Limitations (honest list)

- Detection is only as good as the OCR text/boxes feeding it; the box of a
  match inside a text block is *estimated* proportionally by character offset
  and then safety-expanded (~1.2 character widths per side), because a tight
  box can leave edge characters visible on proportional fonts. Expect slight
  over-redaction around matches — that is deliberate.
- Phone/ID coverage is the table above — not worldwide. Label-based ID
  detection is the global fallback, and it needs a label.
- Label-based name/address/secret detection needs the label in the same
  text block/line as the value.
- This is a redaction *aid*: always eyeball the result before sharing.

## Tests

```bash
pip install -e ".[dev]" && python -m pytest -q
```

## License

MIT
