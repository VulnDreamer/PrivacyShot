package io.github.vulndreamer.privacyshot.ocr

import android.graphics.Bitmap
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.barcode.BarcodeScannerOptions
import com.google.mlkit.vision.barcode.common.Barcode
import io.github.vulndreamer.privacyshot.detectors.Finding
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.chinese.ChineseTextRecognizerOptions
import io.github.vulndreamer.privacyshot.detectors.Block

object LocalOcr {
    // ML Kit can insert an artificial space after the final dot of an
    // e-mail address. Restrict repair to the domain, never arbitrary words.
    private val domainGap = Regex("""(@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.) (?=[A-Za-z]{2,24}\b)""")

    fun codes(bitmap: Bitmap): List<Finding> {
        val options = BarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
        val scanner = BarcodeScanning.getClient(options)
        try {
            return Tasks.await(scanner.process(InputImage.fromBitmap(bitmap, 0))).mapNotNull { code ->
                code.boundingBox?.let {
                    Finding("qr", "", "", listOf(it.left, it.top, it.right, it.bottom), 1.0)
                }
            }
        } finally {
            scanner.close()
        }
    }

    // Bundled Chinese recognizer also reads Latin text. Call on a worker thread.
    fun read(bitmap: Bitmap): List<Block> {
        val client = TextRecognition.getClient(ChineseTextRecognizerOptions.Builder().build())
        try {
            fun recognize(part: Bitmap, y: Int): List<Block> {
                val result = Tasks.await(client.process(InputImage.fromBitmap(part, 0)))
                return result.textBlocks.flatMap { it.lines }.mapNotNull { line ->
                    line.boundingBox?.let {
                        Block(domainGap.replace(line.text) { match -> match.groupValues[1] }, listOf(it.left, it.top + y, it.right, it.bottom + y), line.confidence.toDouble())
                    }
                }
            }
            if (bitmap.height <= 2400) return recognize(bitmap, 0)
            val lines = mutableListOf<Block>()
            var y = 0
            while (y < bitmap.height) {
                val h = minOf(2048, bitmap.height - y)
                val tile = Bitmap.createBitmap(bitmap, 0, y, bitmap.width, h)
                try { lines.addAll(recognize(tile, y)) } finally { tile.recycle() }
                if (y + h == bitmap.height) break
                y += 1856
            }
            return lines.distinctBy { it.text to it.bbox }
        } finally {
            client.close()
        }
    }
}
