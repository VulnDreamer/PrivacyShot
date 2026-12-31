package io.github.vulndreamer.privacyshot.ui

import android.app.AlertDialog
import android.content.*
import android.graphics.*
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.provider.MediaStore
import android.text.InputType
import android.view.*
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.PickMultipleVisualMedia
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import io.github.vulndreamer.privacyshot.R
import io.github.vulndreamer.privacyshot.detectors.*
import io.github.vulndreamer.privacyshot.ocr.LocalOcr
import io.github.vulndreamer.privacyshot.redact.*
import org.json.*
import java.io.File
import java.util.concurrent.Executors
import kotlin.math.*

class MainActivity : ComponentActivity() {
    private val pool = Executors.newSingleThreadExecutor()
    private val prefs by lazy { getSharedPreferences("local", MODE_PRIVATE) }
    private val pick = registerForActivityResult(PickMultipleVisualMedia(20)) { startQueue(it) }
    private var queue = emptyList<Uri>()
    private var position = 0
    private var codes: List<Finding>? = null
    private lateinit var next: Button

    private fun startQueue(items: List<Uri>) {
        if (items.isEmpty() || busy) return
        if (items.size > 20 || items.any { it.scheme != "content" }) {
            update("请选择 1–20 张本地图片")
            return
        }
        queue = items.toList()
        position = 0
        load(queue.first())
    }

    private fun advance() {
        if (position < queue.lastIndex) load(queue[++position])
    }
    private val blue = 0xff002fa7.toInt()
    private val ink = 0xff172134.toInt()
    private val controls = mutableListOf<Button>()
    private lateinit var board: BoxView
    private lateinit var status: TextView
    private lateinit var empty: LinearLayout
    private lateinit var save: Button
    private lateinit var share: Button
    private lateinit var choose: Button
    private lateinit var styles: Spinner
    private var blocks = emptyList<Block>()
    private var generation = 0
    private var busy = false

    private fun dp(v: Int) = (v * resources.displayMetrics.density).roundToInt()
    private fun panel(vertical: Boolean = true) = LinearLayout(this).apply {
        orientation = if (vertical) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
    }
    private fun label(value: String, size: Int = 14, bold: Boolean = false) = TextView(this).apply {
        text = value
        textSize = size.toFloat()
        setTextColor(if (bold) ink else 0xff53647d.toInt())
        if (bold) setTypeface(null, Typeface.BOLD)
        setPadding(0, dp(5), 0, dp(5))
    }
    private fun button(title: String, primary: Boolean = false, action: () -> Unit) = Button(this).apply {
        text = title
        textSize = 15f
        isAllCaps = false
        minWidth = 0
        minimumWidth = 0
        setPadding(dp(10),0,dp(10),0)
        background = GradientDrawable().apply {
            cornerRadius = dp(11).toFloat()
            setColor(if (primary) blue else Color.WHITE)
            if (!primary) setStroke(dp(1),0xffdce2ef.toInt())
        }
        setTextColor(if (primary) Color.WHITE else blue)
        setOnClickListener { action() }
    }
    private fun LinearLayout.cell(v: View, weight: Float = 1f) {
        addView(v, LinearLayout.LayoutParams(0,dp(48),weight).apply { setMargins(dp(3),dp(5),dp(3),dp(5)) })
        if (v is Button) controls.add(v)
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val root = panel().apply { setPadding(dp(14),dp(8),dp(14),dp(8)) }
        ViewCompat.setOnApplyWindowInsetsListener(root) { v, wi ->
            val bars = wi.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            v.setPadding(bars.left+dp(13),bars.top+dp(8),bars.right+dp(13),bars.bottom+dp(8))
            wi
        }
        root.addView(panel(false).apply {
            addView(ImageView(this@MainActivity).apply { setImageResource(R.drawable.ic_mark) },dp(35),dp(35))
            cell(label(" PrivacyShot",19,true),2.1f)
            cell(button("地区") { regions() })
            cell(button("规则") { manage() })
        })
        status = label("仅在本机处理  ·  无联网权限")
        root.addView(status)
        val stage = FrameLayout(this).apply {
            background = GradientDrawable().apply {
                cornerRadius = dp(16).toFloat()
                setColor(Color.WHITE)
                setStroke(dp(1),0xffdce2ef.toInt())
            }
        }
        board = BoxView(this) { update() }
        stage.addView(board)
        empty = panel().apply {
            gravity = Gravity.CENTER
            addView(ImageView(context).apply { setImageResource(R.drawable.ic_mark) },dp(60),dp(60))
            addView(label("分享前，先遮住隐私",21,true).apply { gravity = Gravity.CENTER; setPadding(0,dp(20),0,dp(6)) })
            addView(label("可多选 20 张，逐张复查后保存").apply { gravity = Gravity.CENTER })
        }
        stage.addView(empty)
        root.addView(stage, LinearLayout.LayoutParams(-1,0,1f))
        root.addView(label("拖动补框，点框取消。拖动框移动，拖右下角调整。",13))
        choose = button("选择图片",true) { pick.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly)) }
        styles = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,
                listOf("纯黑遮挡","马赛克","模糊"))
        }
        next = button("下一张") {
            AlertDialog.Builder(this).setMessage("跳过当前图片？未保存的编辑将丢失。")
                .setNegativeButton("取消", null).setPositiveButton("跳过") { _, _ -> advance() }.show()
        }
        root.addView(panel(false).apply { cell(choose); cell(styles); cell(next) })
        save = button("保存副本",true) { export(false) }
        share = button("分享副本") { export(true) }
        root.addView(panel(false).apply { cell(save); cell(share) })
        setContentView(root)
        update()
        receive(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        receive(intent)
    }

    @Suppress("DEPRECATION")
    private fun receive(intent: Intent) {
        if (intent.type?.startsWith("image/") != true) return
        if (intent.action == Intent.ACTION_SEND_MULTIPLE) {
            val items = runCatching { intent.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM)
                ?.filterIsInstance<Uri>().orEmpty() }.getOrDefault(emptyList())
            startQueue(items)
            return
        }
        if (intent.action != Intent.ACTION_SEND) return
        val uri = runCatching { intent.getParcelableExtra<Uri>(Intent.EXTRA_STREAM) }.getOrNull()
            ?: intent.clipData?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.uri
        if (uri != null) startQueue(listOf(uri))
    }

    private fun update(message: String? = null) {
        val loaded = board.source != null
        empty.visibility = if (loaded || busy) View.GONE else View.VISIBLE
        board.isEnabled = !busy
        styles.isEnabled = !busy
        next.visibility = if (position < queue.lastIndex) View.VISIBLE else View.GONE
        choose.text = if (loaded) "更换图片" else "选择图片"
        for (b in controls) {
            b.isEnabled = !busy && ((b != save && b != share) || board.boxes.isNotEmpty())
            b.alpha = if (b.isEnabled) 1f else 0.42f
        }
        val prefix = if (queue.size > 1) "${position+1}/${queue.size}  ·  " else ""
        status.text = prefix + (message ?: if (loaded)
            "${board.boxes.size} 处遮挡  ·  二维码 ${codes?.size ?: "未检测"}" else "仅在本机处理  ·  无联网权限")
    }

    private fun load(uri: Uri) {
        val id = ++generation
        busy = true
        blocks = emptyList()
        board.reset(null)
        update("正在本机识别…")
        pool.execute {
            val image = runCatching {
                require(uri.scheme == "content")
                ImageDecoder.decodeBitmap(ImageDecoder.createSource(contentResolver,uri)) { decoder, info, _ ->
                    val area = info.size.width.toLong()*info.size.height
                    require(area in 1..24_000_000L)
                    decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                }
            }.getOrNull()
            val qr = image?.let { runCatching { LocalOcr.codes(it) }.getOrNull() }
            val text = image?.let { runCatching { LocalOcr.read(it) }.getOrNull() }
            runOnUiThread {
                if (id != generation || isDestroyed) return@runOnUiThread
                board.reset(image)
                codes = qr
                board.auto(qr.orEmpty())
                blocks = text.orEmpty()
                busy = false
                when {
                    image == null -> update("无法读取图片，请选择 2400 万像素以内的图片")
                    text == null -> update("识别失败，请手动框选")
                    else -> scan()
                }
            }
        }
    }

    private fun scan() {
        if (board.source == null) return
        val id = ++generation
        busy = true
        update("正在匹配本地规则…")
        val input = blocks
        pool.execute {
            val result = runCatching {
                Detector.detect(input,prefs.getStringSet("regions",null) ?: Detector.regions.toSet(),rules())
            }
            runOnUiThread {
                if (id != generation || isDestroyed) return@runOnUiThread
                busy = false
                board.auto(result.getOrDefault(emptyList()) + codes.orEmpty())
                update(if (result.isFailure) "匹配失败，请检查本地规则" else null)
            }
        }
    }

    private fun regions() {
        val codes = Detector.regions
        val selected = prefs.getStringSet("regions",null)?.toMutableSet() ?: codes.toMutableSet()
        val names = arrayOf("国际 E.164","中国","美国 / 加拿大","英国","德国","法国","日本","韩国","印度","澳大利亚","通用证件标签")
        AlertDialog.Builder(this).setTitle("电话与证件地区")
            .setMultiChoiceItems(names,BooleanArray(codes.size) { codes[it] in selected }) { _,i,on ->
                if (on) selected.add(codes[i]) else selected.remove(codes[i])
            }.setPositiveButton("应用") { _,_ ->
                prefs.edit().putStringSet("regions",selected).apply()
                scan()
            }.setNegativeButton("取消",null).show()
    }

    private fun rules(): List<UserRule> {
        val data = JSONArray(prefs.getString("rules","[]")!!)
        return List(data.length()) {
            val r = data.getJSONObject(it)
            UserRule(r.getString("text"),r.optString("name"),r.optBoolean("enabled",true),
                r.optString("mode")=="regex",r.optBoolean("case_sensitive"))
        }
    }

    private fun manage() {
        val list = runCatching { rules().toMutableList() }.getOrElse { update("无法读取本地规则"); return }
        val rows = panel().apply { setPadding(dp(14),0,dp(14),0) }
        val dialog = AlertDialog.Builder(this).setTitle("自定义规则")
            .setView(ScrollView(this).apply { addView(rows) })
            .setPositiveButton("完成",null).setNeutralButton("添加规则",null).create()
        var dirty = false
        fun refresh() {
            rows.removeAllViews()
            rows.addView(label("仅保存在本机，完成后重新识别。"))
            list.forEachIndexed { i,r ->
                rows.addView(panel(false).apply {
                    addView(label(r.name.ifBlank { "#${i+1}" }+"  ******"),LinearLayout.LayoutParams(0,-2,1f))
                    addView(button(if (r.enabled) "停用" else "启用") { list[i]=r.toggled(); dirty=true; refresh() })
                    addView(button("编辑") { edit(r) { list[i]=it; dirty=true; refresh() } })
                    addView(button("删除") { list.removeAt(i); dirty=true; refresh() })
                })
            }
        }
        refresh()
        dialog.setOnDismissListener {
            if (dirty) {
                val data = JSONArray()
                list.forEach { r ->
                    data.put(JSONObject().put("text",r.text).put("name",r.name).put("enabled",r.enabled)
                        .put("mode",if(r.regex) "regex" else "exact").put("case_sensitive",r.sensitive))
                }
                prefs.edit().putString("rules",data.toString()).apply()
                if (!isDestroyed) scan()
            }
        }
        dialog.show()
        dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
            edit(UserRule("")) { list.add(it); dirty=true; refresh() }
        }
    }

    private fun edit(old: UserRule, onSave: (UserRule) -> Unit) {
        val form = panel().apply { setPadding(dp(20),0,dp(20),0) }
        fun field(title: String, value: String) = EditText(this).apply {
            hint=title
            isSingleLine=true
            importantForAutofill=View.IMPORTANT_FOR_AUTOFILL_NO
            imeOptions=android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
            setText(value)
            form.addView(this)
        }
        fun flag(title: String, checked: Boolean) = CheckBox(this).apply {
            text=title; isChecked=checked; form.addView(this)
        }
        val note=field("备注名（可选）",old.name)
        val text=field("规则文本",old.text)
        text.inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        val enabled=flag("启用",old.enabled)
        val regex=flag("正则表达式（高级）",old.regex)
        val sensitive=flag("区分大小写",old.sensitive)
        val dlg=AlertDialog.Builder(this).setTitle("本地规则").setView(ScrollView(this).apply { addView(form) })
            .setPositiveButton("保存",null).setNegativeButton("取消",null).show()
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val r=UserRule(text.text.toString(),note.text.toString(),enabled.isChecked,regex.isChecked,sensitive.isChecked)
            if (runCatching { r.compile() }.isFailure) text.error="文本为空或正则表达式无效"
            else { onSave(r); dlg.dismiss() }
        }
    }

    private fun export(send: Boolean) {
        val input = board.source ?: return
        val boxes = board.boxes.map { RectF(it.rect) }
        if (boxes.isEmpty()) return
        val style = Style.entries[styles.selectedItemPosition]
        val id = ++generation
        busy = true
        update("正在复查脱敏副本…")
        pool.execute {
            val output = runCatching { Render.apply(input, boxes, style) }.getOrNull()
            val remaining = output?.let {
                runCatching {
                    Detector.detect(LocalOcr.read(it), prefs.getStringSet("regions",null)
                        ?: Detector.regions.toSet(), rules()).size + LocalOcr.codes(it).size
                }.getOrNull()
            }
            runOnUiThread {
                if (id != generation || isDestroyed || isFinishing) return@runOnUiThread
                if (output == null) {
                    busy = false
                    update("生成失败，请尝试较小图片")
                    return@runOnUiThread
                }
                val summary = when (remaining) {
                    null -> "复查未完成，请仔细核对"
                    0 -> "未检出残留，请目视核对"
                    else -> "仍发现 $remaining 处疑似敏感信息"
                }
                val preview = ImageView(this).apply {
                    setImageBitmap(output)
                    adjustViewBounds = true
                    maxHeight = (resources.displayMetrics.heightPixels * 0.5).toInt()
                }
                val dialog = AlertDialog.Builder(this).setTitle(summary)
                    .setMessage(if (style == Style.BLACK) "确认没有遗漏后再继续。" else "模糊和马赛克可能保留信息，建议使用纯黑。")
                    .setView(preview).setNegativeButton("返回编辑", null)
                    .setPositiveButton(if (send) "确认分享" else "确认保存") { _, _ ->
                        if (id == generation) writeCopy(output, send, id)
                    }.create()
                dialog.setOnDismissListener {
                    if (id == generation && !writing) { busy = false; update() }
                }
                dialog.show()
            }
        }
    }

    private var writing = false
    private fun writeCopy(output: Bitmap, send: Boolean, id: Int) {
        writing = true
        update("正在生成副本…")
        pool.execute {
            val result = runCatching {
                val name = "PrivacyShot_${System.currentTimeMillis()}_redacted.png"
                if (send) {
                    val dir = File(cacheDir,"redacted").apply { mkdirs() }
                    dir.listFiles()?.filter { it.lastModified() < System.currentTimeMillis()-86400000 }?.forEach { it.delete() }
                    val file = File(dir,name)
                    check(file.createNewFile())
                    file.outputStream().use { check(output.compress(Bitmap.CompressFormat.PNG,100,it)) }
                    FileProvider.getUriForFile(this,"$packageName.files",file)
                } else saveCopy(output,name)
            }
            runOnUiThread {
                if (id != generation || isDestroyed) return@runOnUiThread
                writing=false
                busy=false
                if (!send && result.isSuccess && position < queue.lastIndex) { advance(); return@runOnUiThread }
                update(if (result.isFailure) "导出失败，请检查可用空间" else if (!send) "已保存至 Pictures/PrivacyShot" else null)
                if (send && result.isSuccess) {
                    val intent = Intent(Intent.ACTION_SEND).apply {
                        type="image/png"
                        putExtra(Intent.EXTRA_STREAM,result.getOrThrow())
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    startActivity(Intent.createChooser(intent,"分享打码副本"))
                }
            }
        }
    }

    private fun saveCopy(bitmap: Bitmap, name: String): Uri {
        val values = ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME,name)
            put(MediaStore.Images.Media.MIME_TYPE,"image/png")
            put(MediaStore.Images.Media.RELATIVE_PATH,"Pictures/PrivacyShot")
            put(MediaStore.Images.Media.IS_PENDING,1)
        }
        val uri = checkNotNull(contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI,values))
        try {
            checkNotNull(contentResolver.openOutputStream(uri)).use {
                check(bitmap.compress(Bitmap.CompressFormat.PNG,100,it))
            }
            values.clear()
            values.put(MediaStore.Images.Media.IS_PENDING,0)
            check(contentResolver.update(uri,values,null,null)==1)
            return uri
        } catch (e: Throwable) {
            contentResolver.delete(uri,null,null)
            throw e
        }
    }

    override fun onDestroy() {
        generation++
        pool.shutdownNow()
        super.onDestroy()
    }
}
