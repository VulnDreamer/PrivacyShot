# PrivacyShot

## Review screenshots locally · v0.4.0

[Windows x64 ZIP](https://github.com/VulnDreamer/PrivacyShot/releases/download/v0.4.0/PrivacyShot-v0.4.0-windows-x64.zip) · [Android APK (test key)](https://github.com/VulnDreamer/PrivacyShot/releases/download/v0.4.0/PrivacyShot-v0.4.0-android.apk) · [简体中文](https://github.com/VulnDreamer/PrivacyShot/blob/main/README.zh-CN.md)

Select up to 20 still images. The web UI and Android app locate QR codes and recheck the rendered copy for sensitive text and codes. Review it visually before sharing. Text recognition on tall screenshots uses overlapping tiles with RapidOCR and ML Kit. These checks can miss content.

- **Windows** · Use Win + Shift + S and paste with Ctrl + V, or drop files. Zoom to actual size, adjust masks, check the preview and approve each image. Download approved copies as a numbered ZIP or individual PNGs. Editing cancels approval. Reloading clears the queue. Each input must be at most 32 MiB, 32 MP and 32,767 pixels per side. For more than about 35 MiB of output use individual PNGs.
- **Android** · Select or share multiple images. Review the preview before saving or sharing. Saving advances to the next image. Skipping discards edits. The queue is temporary. Limit 24 MP per image.
- **Python 3.10+** · Install the local UI with the OCR and QR dependencies using the commands below. The CLI scan and redact commands continue to use text detection only.

```bash
python -m pip install "privacyshot[rapid]==0.4.0"
privacyshot serve --open-browser
```

## Windows x64 · v0.4.0

[Download the ZIP and its SHA-256 file](https://github.com/VulnDreamer/PrivacyShot/releases/tag/v0.4.0).
Compare `Get-FileHash .\PrivacyShot-v0.4.0-windows-x64.zip` to the checksum.
Extract the **whole** ZIP and double-click `PrivacyShot.exe`. Keep the console open while
using the local page. Close it to stop the server. No separate Python or OCR installation.
The executable is **unsigned**. If SmartScreen warns, verify the source and hash first.
Only if you trust the build, select **More info → Run anyway** where available.

Build locally on Windows with Python 3.12 x64 using `pip install -e ".[windows]"`
and `python packaging/build_windows.py`. The onedir package avoids extracting the
models at every launch. For source use, `pip install -e ".[rapid]"` on Python 3.10–3.12
adds bundled RapidOCR. Fallback order is pytesseract, Tesseract CLI, unavailable.

## Custom rules

Open **Custom rules** to add, edit, disable or delete text, then run **Auto-detect**.
Exact text trims outer spaces and matches substrings without regard to case by default.
Use the case switch per rule. Advanced regex uses Python syntax. Test with fictional
values first and avoid patterns with excessive backtracking. Empty matches are skipped.
Invalid patterns block saving. A malformed rule file stops the scan with a generic error.
The same style applies to manual, built-in and custom boxes.

`scan` and `redact` read `~/.privacyshot/rules.json` or an explicit `--rules file.json`.
Example local file with fictional values

```json
[{"text":"UID824679","name":"Player","mode":"exact","enabled":true,"case_sensitive":false},
 {"text":"STAFF-[0-9]{5}","mode":"regex","enabled":false}]
```

Rules are local **plaintext**. Keep them outside synced folders. The editor reads them
via loopback. With a nonempty file all finding values and CLI report paths are masked,
including overlaps. Custom hits are marked `custom`. Default image exports use a neutral
name with rules. Never put private text in manually chosen filenames. Review the image
before sharing. OCR can miss text, and blur or mosaic can leave clues.

## Android · v0.4.0

[Download the test-signed APK and SHA-256](https://github.com/VulnDreamer/PrivacyShot/releases/tag/v0.4.0).
Android 10+ (API 29, target 35). Supports arm64-v8a, armeabi-v7a, x86 and x86_64.
The app uses bundled ML Kit Chinese/Latin OCR. The merged manifest has **no INTERNET
permission** and requests no broad storage access. Select a local image in the system
picker or share an image to PrivacyShot. Tap a box to remove it, drag to draw or move,
and drag the bottom-right handle to resize. Save writes a new PNG to
`Pictures/PrivacyShot`. Share hands a redacted copy to the app you choose.

The Android UI is in Chinese. **规则** manages local rules, **地区** selects regions.
Finish with **完成** to apply edits. Rules use private app storage with Android backup
disabled. Use regex syntax common to Python and Android, since engine-specific features
can differ. Android and Windows never sync rules. Avoid sensitive data in labels.
Changing phones or uninstalling can delete rules. This build uses a debug certificate,
so a build signed with another key cannot update it in place.

Build from `android/` with JDK 17, Android SDK 35 and build-tools 35.0.0.
Run `./gradlew testDebugUnitTest assembleDebug` or use `gradlew.bat` on Windows.
See [verification](docs/android-v0.3.0.md) and [contributing](CONTRIBUTING.md).

## Install

```bash
pip install -e .            # core (Pillow only)
pip install -e ".[ocr]"     # + pytesseract (also needs the tesseract binary)
```

OCR is **optional and pluggable**. Without an OCR backend, detection still works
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
privacyshot scan shot.png            # uses an available OCR engine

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

## Coverage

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

- Images stay on this device. The web UI communicates over loopback.
- Originals are never overwritten (the CLI refuses `-o` equal to the input).
- OCR, when installed, also runs locally (RapidOCR or Tesseract).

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
