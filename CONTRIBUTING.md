# Changing a detector

Use synthetic fixtures only. Never include screenshots of real users or their local rules.

1. Add a failing test and update the Python implementation in `src/privacyshot/detectors`
   or `src/privacyshot/rules.py` first. The Python behavior is the reference.
2. Run `python tools/sync_rules.py` to regenerate Kotlin patterns and checksum tables.
   Update the Kotlin validators and span handling to match.
3. Run `python tools/export_cases.py` on the reference Windows environment. Inspect changes to
   `testdata/cases.json` before committing. Font metrics in the synthetic demo can vary.
   Test cases capture actual detector calls, so counts differ from pytest test counts.
4. Run `python -m pytest -q`, then `./gradlew testDebugUnitTest assembleDebug` in
   `android/`. Compare all fields of every reference finding, including box position.
5. Run `./gradlew connectedDebugAndroidTest` on an isolated offline device.
   `testdata/images.json` contains expected detections for both OCR engines.
   Record misses separately from text-level parity. Verify the exported pixels,
   original file hash and the final APK permissions before shipping.

## 规则维护

先写 Python 回归测试并修正 Python 规则，再生成 Kotlin 常量、同步 Kotlin 逻辑。
只使用合成语料，人工核对期望结果。文字块一致性与真实图片识别分开验收。
禁止提交个人规则、真实截图、签名密钥和本机配置。
