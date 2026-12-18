package io.github.vulndreamer.privacyshot.redact

import android.graphics.*
import kotlin.math.*

enum class Style { BLACK, MOSAIC, BLUR }

object Render {
    fun apply(source: Bitmap, boxes: List<RectF>, style: Style): Bitmap {
        val out = source.copy(Bitmap.Config.ARGB_8888, true)
        val canvas = Canvas(out)
        val paint = Paint().apply { color = Color.BLACK }
        boxes.forEach { box ->
            val rect = Rect()
            box.roundOut(rect)
            rect.inset(-4, -4)
            if (!rect.intersect(0, 0, out.width, out.height)) return@forEach
            if (style == Style.BLACK) {
                canvas.drawRect(rect, paint)
            } else {
                val w = rect.width()
                val h = rect.height()
                val blur = style == Style.BLUR
                val step = if (blur) max(8, min(w,h) / 3) else 12
                val small = Bitmap.createBitmap(max(1,w/step), max(1,h/step), Bitmap.Config.ARGB_8888)
                Canvas(small).drawBitmap(out, rect, Rect(0,0,small.width,small.height), Paint(Paint.FILTER_BITMAP_FLAG))
                // Bilinear reconstruction for soft blur, nearest neighbor for mosaic.
                val p = Paint().apply { isFilterBitmap = blur }
                canvas.drawBitmap(small, null, rect, p)
                small.recycle()
            }
        }
        return out
    }
}
