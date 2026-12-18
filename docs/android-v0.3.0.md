# PrivacyShot v0.3.0 · Android

下载 APK 并核对 SHA-256。支持 Android 10 及以上，测试签名，安装包内置中英文 OCR。
选图或从相册分享进入，打开“规则”添加自己的文本。点框取消、拖动补框或调整，检查后再保存或分享。
自动识别可能漏掉小字、换行和缺少标签的内容，敏感信息建议用纯黑遮挡。

[中文用法](https://github.com/VulnDreamer/PrivacyShot/blob/v0.3.0/README.zh-CN.md) · [Windows v0.2.0](https://github.com/VulnDreamer/PrivacyShot/releases/tag/v0.2.0)

## Android package

- Native Kotlin, bundled ML Kit OCR, private local rules, Android Photo Picker and image sharing.
- Android 10+ (minSdk 29, target 35), arm64-v8a, armeabi-v7a, x86 and x86_64.
- Test-signed universal APK. Verify its SHA-256 before installing. A different signing key
  cannot update this app in place. Uninstalling removes rules.
- No INTERNET or broad storage permissions in the APK. Sharing sends only the rendered
  copy to your selected recipient. Keep private images away from cloud-synced folders.

## Verification

Android 13 x86_64 emulator, airplane mode, 390 dp wide. No physical handset was tested.
The release APK was checked with aapt and apksigner. Python and Kotlin agreed on 97
synthetic block cases. Android instrumentation tested bundled OCR and all three renderers.

| Synthetic fixture | Findings on both engines |
| --- | --- |
| demo.png | name, phone, email, bank card, IPv4, secret and address |
| contact.png | name, phone, email, IPv4 and address |
| uid.png | two custom matches, full black coverage of the fictional UID |

ML Kit inserted a space after the last dot in the demo email. The Android OCR adapter
now repairs that gap within email domains. Other inputs may still differ between engines.
The older tiny-font sample small.png is a stress case outside this acceptance set.
RapidOCR missed the address delimiter in that image.

The Android share-intent test saved a separate redacted copy. The source contact.png
retained SHA-256 `5056c86e9332f3980123456b4e43011d277a07e9a91da51dbcc24fd542b48c5f`.
The system picker returned a local image without granting library-wide access.
