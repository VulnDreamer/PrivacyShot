package io.github.vulndreamer.privacyshot.ui

import android.content.Context
import android.graphics.*
import android.view.MotionEvent
import android.view.View
import io.github.vulndreamer.privacyshot.detectors.Finding
import kotlin.math.*

class BoxView(ctx: Context, private val changed: () -> Unit) : View(ctx) {
    data class Box(val rect: RectF, val custom: Boolean = false, val manual: Boolean = false)
    var source: Bitmap? = null
    val boxes = mutableListOf<Box>()
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
    private val density = resources.displayMetrics.density
    private val frame = RectF()
    private var scale = 1f
    private var index = -1
    private var resize = false
    private var original = RectF()
    private var draft: RectF? = null
    private var x0 = 0f
    private var y0 = 0f

    fun reset(image: Bitmap?) {
        source = image
        boxes.clear()
        draft = null
        invalidate()
    }

    fun auto(hits: List<Finding>) {
        val img = source ?: return
        boxes.removeAll { !it.manual }
        hits.forEach {
            val (x,y,r,b) = it.bbox
            val rect = RectF(x.toFloat(), y.toFloat(), r.toFloat(), b.toFloat())
            if (rect.intersect(0f,0f,img.width.toFloat(),img.height.toFloat()))
                boxes.add(Box(rect, it.kind == "custom"))
        }
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val img = source ?: return
        scale = min(width.toFloat()/img.width, height.toFloat()/img.height)
        val x = (width-img.width*scale)/2
        val y = (height-img.height*scale)/2
        frame.set(x,y,width-x,height-y)
        canvas.drawBitmap(img,null,frame,paint)
        canvas.save()
        canvas.translate(x,y)
        canvas.scale(scale,scale)
        val brush = Paint(Paint.ANTI_ALIAS_FLAG)
        brush.strokeWidth = 2*density/scale
        fun draw(rect: RectF, custom: Boolean, manual: Boolean) {
            brush.style = Paint.Style.FILL
            brush.color = if (custom) Color.BLACK else if (manual) 0x44002fa7 else 0x35ed4024
            canvas.drawRect(RectF(rect).apply { if (custom) inset(-4f,-4f) },brush)
            brush.style = Paint.Style.STROKE
            brush.color = if (manual) 0xff002fa7.toInt() else 0xffd63321.toInt()
            canvas.drawRect(rect,brush)
            brush.style = Paint.Style.FILL
            canvas.drawCircle(rect.right,rect.bottom,3*density/scale,brush)
        }
        boxes.forEachIndexed { i, box ->
            if (draft == null || i != index) draw(box.rect,box.custom,box.manual)
        }
        draft?.let { draw(it,boxes.getOrNull(index)?.custom == true,true) }
        canvas.restore()
    }

    override fun performClick(): Boolean { super.performClick(); return true }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        val img = source ?: return false
        if (!isEnabled || scale <= 0) return false
        val w = img.width.toFloat()
        val h = img.height.toFloat()
        val x = ((e.x-frame.left)/scale).coerceIn(0f,w)
        val y = ((e.y-frame.top)/scale).coerceIn(0f,h)
        val tol = 6*density/scale
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                if (!frame.contains(e.x,e.y)) return false
                x0=x; y0=y
                index = boxes.indexOfLast { it.rect.contains(x,y) }
                if (index < 0) index = boxes.indexOfLast { hypot(x-it.rect.right,y-it.rect.bottom)<tol }
                original = boxes.getOrNull(index)?.let { RectF(it.rect) } ?: RectF(x,y,x,y)
                resize = hypot(x-original.right,y-original.bottom) < tol*1.6f
                draft = RectF(original)
            }
            MotionEvent.ACTION_MOVE, MotionEvent.ACTION_UP -> {
                if (draft == null) return false
                val rect = when {
                    index < 0 -> RectF(min(x0,x),min(y0,y),max(x0,x),max(y0,y))
                    resize -> RectF(original.left,original.top,max(original.left+1,x),max(original.top+1,y))
                    else -> RectF(original).apply {
                        offset((x-x0).coerceIn(-left,max(0f,w-right)),(y-y0).coerceIn(-top,max(0f,h-bottom)))
                    }
                }
                draft = rect
                if (e.actionMasked == MotionEvent.ACTION_UP) {
                    if (hypot(x-x0,y-y0)<tol) {
                        if (index>=0) boxes.removeAt(index)
                        performClick()
                    } else if (index>=0) boxes[index]=boxes[index].copy(rect=rect,manual=true)
                    else if (rect.width()>1 && rect.height()>1) boxes.add(Box(rect,manual=true))
                    draft=null
                    changed()
                }
            }
            MotionEvent.ACTION_CANCEL -> draft=null
        }
        invalidate()
        return true
    }
}
