package io.github.vulndreamer.privacyshot.ocr

import android.graphics.Bitmap
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.chinese.ChineseTextRecognizerOptions
import io.github.vulndreamer.privacyshot.detectors.Block

object LocalOcr {
    // ML Kit can insert an artificial space after the final dot of an
    // e-mail address. Restrict repair to the domain, never arbitrary words.
    private val domainGap = Regex("""(@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.) (?=[A-Za-z]{2,24}\b)""")

    // Bundled Chinese recognizer also reads Latin text. Call on a worker thread.
    fun read(bitmap: Bitmap): List<Block> {
        val client = TextRecognition.getClient(ChineseTextRecognizerOptions.Builder().build())
        try {
            val result = Tasks.await(client.process(InputImage.fromBitmap(bitmap, 0)))
            return result.textBlocks.flatMap { it.lines }.mapNotNull { line ->
                line.boundingBox?.let {
                    Block(domainGap.replace(line.text) { match -> match.groupValues[1] }, listOf(it.left, it.top, it.right, it.bottom), line.confidence.toDouble())
                }
            }
        } finally {
            client.close()
        }
    }
}
