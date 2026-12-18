# PrivacyShot v0.2.0 · Windows x64

Extract the full ZIP and launch PrivacyShot.exe. All three OCR models are included.
Keep the console open. The web server binds to a dynamically assigned loopback port.
The executable is unsigned. Check the SHA-256 before running.

## Verification

- Windows x64 and Python 3.12 build. All 87 tests passed, including the original
  78 cases with the version assertion updated. Tests cover missing OCR, malformed
  rules, overlapping matches, UID masking, file collisions and original integrity.
- The ZIP is 109,301,444 bytes. Comparison builds ran the version command three
  times each. Onedir took 0.158–0.160 s and onefile took 5.14–7.41 s.
  We selected onedir. On the extracted build, the loopback server announced its
  address after 1.11 s, before first OCR initialization.
- On a fresh extraction with a temporary user profile and only Windows system
  directories on PATH, the executable generated a demo and scanned its PNG without
  supplied blocks. [Seven findings](rapidocr-demo.json) were recorded.
- Edge automation blocked external page requests. It tested rule validation, add,
  edit, disable and delete, two fictional UID hits, PNG export and pixel coverage.
  Input SHA-256 before and after export was
  `5eaf91741c3d519e1b6508786c47ee40020311b1abcfb52b5627db1dad567c0f`.
- This development machine has Python installed. A fresh Windows installation
  and a physically disconnected host were not tested. Small fonts and missing
  punctuation can prevent matches. Review the output manually.
