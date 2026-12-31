# PrivacyShot 截图隐私打码

## 本机复核截图 · v0.4.0

[Windows x64 免安装包](https://github.com/VulnDreamer/PrivacyShot/releases/download/v0.4.0/PrivacyShot-v0.4.0-windows-x64.zip) · [Android 测试签名 APK](https://github.com/VulnDreamer/PrivacyShot/releases/download/v0.4.0/PrivacyShot-v0.4.0-android.apk)

网页和安卓端一次可选 20 张静态图片，支持二维码定位、长截图分段文字识别和脱敏副本复查。复查仍可能漏检，请目视检查后分享。

- **Windows** · 按 Win + Shift + S 截图，再回到页面按 Ctrl + V。也可拖入多张图片。按原图大小查看、补框、预览并确认后，可单独下载 PNG 或导出已确认的 ZIP。修改遮挡后须重新确认。刷新页面会清空队列。每张最多 32 MiB、3200 万像素，单边不超过 32767 像素。输出总量超过约 35 MiB 时请逐张导出。
- **Android** · 可从相册多选或分享多张图片，保存和分享前均需核对预览。保存后自动前进，跳过会丢弃本张编辑。队列临时保留，每张最多 2400 万像素。
- **Python 3.10+** · 以下命令安装带 OCR 和二维码依赖的本地网页工具。命令行 scan 和 redact 仍仅检测文字。

```bash
python -m pip install "privacyshot[rapid]==0.4.0"
privacyshot serve --open-browser
```

## Windows x64 · v0.4.0

[下载 ZIP 和 SHA-256 校验文件](https://github.com/VulnDreamer/PrivacyShot/releases/tag/v0.4.0)。
用 PowerShell 执行 `Get-FileHash .\PrivacyShot-v0.4.0-windows-x64.zip` 并核对校验值。
**完整解压**后双击 `PrivacyShot.exe`，保留同目录的 `_internal`。浏览器会打开本地页面，
关闭控制台即可停止。无需另装 Python 或 OCR。程序**未签名**，SmartScreen 可能警告。
核对来源和校验值，确认信任后可在系统允许时选择“更多信息 → 仍要运行”。

自行构建使用 Windows x64 和 Python 3.12，执行 `pip install -e ".[windows]"`，
再执行 `python packaging/build_windows.py`。单目录版启动时无需解压模型。
源码在 Python 3.10–3.12 下可选装 `pip install -e ".[rapid]"`。依次尝试 RapidOCR、
pytesseract、Tesseract 命令行，均不可用时明确提示。

## 自定义规则

打开“自定义规则”添加、编辑、停用或删除规则，完成后重新识别。精确文本去掉首尾空白，
整块或子串均可命中，默认忽略大小写，可逐条切换。高级正则使用 Python 语法，先用虚构值
测试，避免可能长时间回溯的表达式。零长度命中跳过。非法正则无法保存，规则文件损坏时
停止扫描并提示。所有框跟随全局打码样式。

`scan` 和 `redact` 默认读 `~/.privacyshot/rules.json`，也能指定 `--rules file.json`。
以下均为虚构示例。

```json
[{"text":"UID824679","name":"游戏编号","mode":"exact","enabled":true,"case_sensitive":false},
 {"text":"STAFF-[0-9]{5}","mode":"regex","enabled":false}]
```

规则只以**明文**保存在本机，请勿放入同步目录。网页管理器通过回环地址读取。
规则列表非空时，扫描与打码报告隐藏全部命中原文和输入输出路径，防止交叉泄露。
自定义项标记为 `custom`。默认导出名不带原始文件名，自选文件名也请避开隐私文本。
OCR 可能漏识别，马赛克与模糊也可能保留线索，分享前请复核遮挡效果。

## Android · v0.4.0

[下载测试签名 APK 和 SHA-256](https://github.com/VulnDreamer/PrivacyShot/releases/tag/v0.4.0)。
支持 Android 10 及以上（最低 API 29，目标 API 35），包含 arm64-v8a、armeabi-v7a、
x86、x86_64。内置 ML Kit 中文和拉丁文字识别模型。合并后的清单**没有 INTERNET
权限**，不申请全盘存储权限。用系统选图器选本地图片，或从相册分享到 PrivacyShot。
点击框取消，拖动空白处补框，拖动框移动，拖右下角调整范围。保存会在
`Pictures/PrivacyShot` 新建 PNG。选择分享时，接收应用会获得打码副本。

在“规则”里管理自定义规则，点击“完成”后重新匹配。“地区”可筛选电话和证件规则。
规则保存在应用私有目录，关闭系统备份，两端不做同步。正则请使用 Python 和 Android
通用语法，特殊语法可能有差异。备注请勿包含隐私文本。测试签名不等于生产签名，
换签的版本无法直接覆盖安装，卸载或换机可能丢失本地规则。

源码构建使用 JDK 17、Android SDK 35 与 build-tools 35.0.0，进入 `android/`
运行 `gradlew.bat testDebugUnitTest assembleDebug`。详见[验收记录](docs/android-v0.3.0.md)
和[协作说明](CONTRIBUTING.md)。

## 安装

```bash
pip install -e .            # 核心（只需 Pillow）
pip install -e ".[ocr]"     # + pytesseract（还需系统装 tesseract 本体）
```

OCR 是**可选、可插拔**的。没有可用的 OCR 时，可以用 `--blocks` 传入
文字块 JSON 继续检测，网页界面也可以纯手动框选打码。OCR 不可用时
PrivacyShot 绝不假装成功：`scan` 会明确警告、返回空结果并以退出码
**2** 结束。

## 用法

```bash
privacyshot demo --out demo_output                       # 合成样例端到端演示（不需要 OCR）
privacyshot scan shot.png --blocks blocks.json --regions cn,us,uk   # 只出 JSON 报告
privacyshot scan shot.png                                # 自动选择本地 OCR
privacyshot redact shot.png --blocks blocks.json --style black     # 出 shot_redacted.png
privacyshot serve                                        # 本地网页界面 127.0.0.1:8765
```

文字块 JSON 格式：

```json
[{"text": "电话 13812345678", "bbox": [10, 20, 300, 50], "confidence": 0.99}]
```

打码样式：`black` 纯黑（最安全）、`mosaic` 马赛克、`blur` 高斯模糊。
框会自动加一点边距并裁到图片范围内。

网页界面：拖入图片 → 自动检测 → 点框可取消、拖动可手动补框 →
选样式 → 导出。

## 覆盖范围

电话和证件号采用**按地区可插拔的注册表**（`detectors/phone.py`、
`detectors/id_docs.py`）：加一个国家 = 加一条规则（+校验）+ 一个
测试。目前**不是**全球全覆盖，下表就是实话实说。

### 电话

| 地区 | 格式 | 校验 |
|---|---|---|
| 通用 | E.164（`+国家码 …`） | 位数 8–15、国家码不以 0 开头 |
| 中国 | 手机号 `1[3-9]…`（11 位） | 规则 |
| 美国/加拿大 | NANP `(212) 555-0147`、`+1 …` | 区号/局号合理性、拒绝 N11 |
| 英国 | 手机 `07…`、伦敦 `020…`、固话 `01…` | 规则 |
| 德国 | 手机 `015x/016x/017x`；主要城市固话（030、040、089、069、0221、0211） | 规则 |
| 法国 | `0X` / `+33 X` + 4 组 2 位 | 规则 |
| 日本 | 手机 `070/080/090-…`；固话 `03/06-…`、`0xx-xxx-xxxx` | 规则（固话需连字符） |
| 韩国 | 手机 `010/011/016–019` | 规则 |
| 印度 | 6–9 开头的手机号，可带 `+91` | 规则 |
| 澳大利亚 | 手机 `04xx …` | 规则 |

容易和普通数字串撞车的短格式，要求带国家码前缀、分隔符或括号，
减少误报。可用 `--regions cn,us,...`（默认 `all`）限定地区。

### 证件

| 地区 | 证件 | 校验 |
|---|---|---|
| 中国 | 18 位身份证 | **校验位（GB 11643）** |
| 美国 | SSN `###-##-####` | **SSA 无效区间**（区号 000/666/900–999、组号 00、序号 0000 拒绝） |
| 韩国 | 주민등록번호 | **校验位** |
| 印度 | Aadhaar（4-4-4 分组） | **Verhoeff 校验**；连续 12 位仅在有 Aadhaar/UID 标签时 |
| 全球 | 身份证/护照/驾照号码 | **仅标签上下文**（`ID number:`、`Passport No:`、`身份证号：`、`주민등록번호`、`パスポート番号` 等）——护照号绝不裸匹配 |

### 全球通用（不分地区）

| 类型 | 校验 |
|---|---|
| 银行卡（16–19 位，连续或分组） | **Luhn** |
| 邮箱 | 规则 |
| IPv4 | 每段 0–255 |
| 密钥类（`Password:` / `token=` / `密码：` / `密钥：`…） | 标签 + 值 |
| 姓名（`姓名：` / `Name:` / `收件人:`…） | 标签 + 值 |
| 地址（`地址：` / `Address:`…） | 标签 + 行内剩余内容 |

## 隐私承诺

- 图片在本机处理，网页界面只通过回环地址与本地服务通信。
- 原图永不覆盖（`-o` 与原图相同会被 CLI 拒绝）。
- OCR（如安装）同样在本地运行（RapidOCR 或 Tesseract）。

## 已知局限（实话）

- 检测质量取决于喂进来的 OCR 文字和框；文字块内某个匹配的框是按
  字符位置比例*估算*后，再向两侧安全扩张约 1.2 个字符宽——因为紧贴的
  框在比例字体下会露边。匹配周围轻微多打一点是有意为之。
- 电话/证件覆盖就是上表，不是全球全量；标签式证件检测是全球兜底，
  但需要有标签。
- 姓名/地址/密钥的标签检测要求标签和值在同一文字块/同一行。
- 这是打码*辅助*工具：发图前请自己再看一眼结果。

## 测试

```bash
pip install -e ".[dev]" && python -m pytest -q
```

## 许可证

MIT
