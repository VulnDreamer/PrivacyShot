package io.github.vulndreamer.privacyshot

import android.graphics.*
import androidx.test.platform.app.InstrumentationRegistry
import io.github.vulndreamer.privacyshot.detectors.*
import io.github.vulndreamer.privacyshot.ocr.LocalOcr
import io.github.vulndreamer.privacyshot.redact.*
import org.json.JSONArray
import org.junit.Assert.*
import org.junit.Test

class OfflineTest {
    @Test fun imageParity() {
        val assets = InstrumentationRegistry.getInstrumentation().context.assets
        val cases = JSONArray(assets.open("images.json").bufferedReader().use { it.readText() })
        val failures = mutableListOf<String>()
        repeat(cases.length()) { i ->
            val row = cases.getJSONObject(i)
            val name = row.getString("file")
            val image = assets.open(name).use { BitmapFactory.decodeStream(it)!! }
            val ref = row.getJSONArray("expected")
            val rules = row.optJSONArray("rules") ?: JSONArray()
            val inputs = List(rules.length()) { UserRule(rules.getJSONObject(it).getString("text")) }
            val blocks = LocalOcr.read(image)
            val found = Detector.detect(blocks, rules=inputs)
            val kinds = found.map { it.kind }.sorted()
            if (kinds != List(ref.length()) { ref.getString(it) }) failures.add("$name $kinds")
            val rects = found.map {
                val (x,y,r,b) = it.bbox
                RectF(x.toFloat(),y.toFloat(),r.toFloat(),b.toFloat())
            }
            val result = Render.apply(image,rects,Style.BLACK)
            if (name == "uid.png") {
                assertTrue(found.all { it.text == "******" })
                for (y in 0 until image.height) for (x in 0 until image.width) {
                    val inside = y < 108 || x in 215..410
                    if (inside && Color.red(image.getPixel(x,y)) < 100) assertEquals(Color.BLACK,result.getPixel(x,y))
                }
            }
            for (style in Style.entries) assertFalse(image.sameAs(Render.apply(image,rects,style)))
        }
        assertTrue(failures.joinToString(), failures.isEmpty())
    }
}
