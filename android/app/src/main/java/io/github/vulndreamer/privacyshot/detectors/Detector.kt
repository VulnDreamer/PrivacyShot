package io.github.vulndreamer.privacyshot.detectors

import kotlin.math.round

data class Block(val text: String, val bbox: List<Int>, val confidence: Double = 1.0)
data class Finding(val kind: String, val text: String, val region: String, val bbox: List<Int>, val confidence: Double)

class UserRule(val text: String, val name: String = "", val enabled: Boolean = true,
               val regex: Boolean = false, val sensitive: Boolean = false) {
    fun compile(): Regex {
        require(text.isNotBlank())
        val pattern = if (regex) text else Regex.escape(text.trim())
        return if (sensitive) Regex(pattern) else Regex(pattern, RegexOption.IGNORE_CASE)
    }

    fun toggled() = UserRule(text, name, !enabled, regex, sensitive)
}

private data class Span(val range: IntRange, val kind: String, val value: String, val region: String)

object Detector {
    val regions = Rules.regions
    private val cn = Regex("""(?<!\d)\d{17}[\dXx](?![\dXx])""")
    private val ssn = Regex("""(?<!\d)(\d{3})-(\d{2})-(\d{4})(?!\d)""")
    private val kr = Regex("""(?<!\d)\d{6}-[1-4]\d{6}(?!\d)|(?<!\d)\d{13}(?!\d)""")
    private val grouped = Regex("""(?<!\d)[2-9]\d{3}[\s\-]\d{4}[\s\-]\d{4}(?!\d)""")
    private val plain = Regex("""(?<!\d)[2-9]\d{11}(?!\d)""")
    private val word = Regex("""[A-Za-z][A-Za-z.'\-]*""")
    private val cjk = Regex("""^[^A-Za-z\s,，;；:：]{2,30}""")
    private val fallback = Regex("""^[^\s,，;；:：]{2,30}""")

    private fun digits(s: String) = s.filter(Char::isDigit)
    private fun weighted(d: String, w: IntArray) = w.indices.sumOf { d[it].digitToInt() * w[it] } % 11

    private fun verhoeff(s: String): Boolean {
        var c = 0
        digits(s).reversed().forEachIndexed { i, ch -> c = Rules.d[c][Rules.p[i % 8][ch.digitToInt()]] }
        return c == 0
    }

    private fun luhn(s: String): Boolean {
        var sum = 0
        digits(s).reversed().forEachIndexed { i, ch ->
            val n = ch.digitToInt() * (1 + i % 2)
            sum += if (n > 9) n - 9 else n
        }
        return sum % 10 == 0
    }

    private fun name(s: String, start: Int): Span? {
        val rest = s.substring(start)
        fun result(end: Int, value: String) = Span(start until start + end, "name", value, "")
        cjk.find(rest)?.let { if (it.value.any { ch -> ch in '一'..'鿿' }) return result(it.value.length, it.value) }
        var end = 0
        val words = mutableListOf<String>()
        for (m in word.findAll(rest)) {
            val part = m.value
            if (rest.getOrNull(m.range.last + 1) in listOf(':', '：')) {
                val field = Rules.fields.firstOrNull {
                    part.length > it.length && part.endsWith(it.replaceFirstChar(Char::uppercase))
                }
                if (field != null) {
                    words.add(part.dropLast(field.length))
                    end = m.range.last + 1 - field.length
                    break
                }
                if (words.isNotEmpty()) break
            }
            if (words.isNotEmpty() && (part.lowercase() in Rules.fields || m.range.first - end > 2)) break
            words.add(part)
            end = m.range.last + 1
            if (words.size == 4) break
        }
        if (words.isNotEmpty()) return result(end, words.joinToString(" "))
        return fallback.find(rest)?.let { result(it.value.length, it.value) }
    }

    private fun spans(s: String, selected: Set<String>): MutableList<Span> {
        val candidates = mutableListOf<Span>()
        fun add(rx: Regex, kind: String, region: String = "", group: Int = 0,
                valid: (MatchResult) -> Boolean = { true }) {
            if (region.isNotEmpty() && region !in selected) return
            for (m in rx.findAll(s)) {
                if (!valid(m)) continue
                val g = m.groups[group]!!
                candidates.add(Span(g.range, kind, g.value, region))
            }
        }
        for ((region, pattern) in Rules.phones) add(pattern, "phone", region) {
            when (region) {
                "e164" -> digits(it.value).let { d -> d.length in 8..15 && !d.startsWith("0") }
                "us" -> !it.groupValues[1].endsWith("11") && !it.groupValues[2].endsWith("11")
                else -> true
            }
        }
        add(cn, "id_card", "cn") { Rules.checks[weighted(it.value, Rules.cn)] == it.value.last().uppercaseChar() }
        add(ssn, "id_card", "us") {
            val (a, b, c) = it.destructured
            a.toInt() in 1..899 && a != "666" && b.toInt() != 0 && c.toInt() != 0
        }
        add(kr, "id_card", "kr") {
            val d = digits(it.value)
            d[6] in '1'..'4' && (11 - weighted(d, Rules.kr)) % 10 == d.last().digitToInt()
        }
        add(grouped, "id_card", "in") { verhoeff(it.value) }
        if (Rules.aadhaarLabel.containsMatchIn(s)) add(plain, "id_card", "in") { verhoeff(it.value) }
        add(Rules.generic, "id_document", "generic", 1)
        add(Rules.email, "email")
        add(Rules.ipv4, "ipv4") { it.value.split('.').all { n -> n.toInt() in 0..255 } }
        add(Rules.grouped, "bank_card") { luhn(it.value) }
        add(Rules.card, "bank_card") { luhn(it.value) }
        add(Rules.secret, "secret", group = 1)
        for (m in Rules.name.findAll(s)) name(s, m.range.last + 1)?.let(candidates::add)
        for (m in Rules.address.findAll(s)) {
            val g = m.groups[1]!!
            val t = g.value.trim()
            val start = g.range.first + g.value.indexOf(t)
            if (t.isNotEmpty()) candidates.add(Span(start until start + t.length, "address", t, ""))
        }
        candidates.sortWith(compareBy<Span> { Rules.priority.indexOf(it.kind) }
            .thenByDescending { s.codePointCount(it.range.first, it.range.last + 1) })
        val kept = mutableListOf<Span>()
        for (a in candidates) {
            if (kept.none { b -> a.range.first <= b.range.last && b.range.first <= a.range.last }) kept.add(a)
        }
        return kept
    }

    fun detect(blocks: List<Block>, selected: Set<String> = regions.toSet(),
               rules: List<UserRule> = emptyList()): List<Finding> {
        val patterns = rules.filter { it.enabled }.mapNotNull { runCatching { it.compile() }.getOrNull() }
        val out = mutableListOf<Finding>()
        for (block in blocks) {
            val s = block.text
            if (s.isBlank()) continue
            val hits = spans(s, selected)
            for (rx in patterns) {
                try {
                    for (m in rx.findAll(s)) if (m.value.isNotEmpty()) hits.add(Span(m.range, "custom", "", ""))
                } catch (_: StackOverflowError) {
                    throw IllegalArgumentException("Invalid local pattern")
                }
            }
            val (l, t, r, b) = block.bbox
            val n = s.codePointCount(0, s.length).toDouble()
            val width = (r - l).toDouble()
            fun edge(offset: Int, direction: Int) = round(l + s.codePointCount(0, offset) / n * width +
                direction * 1.2 * (width / n)).toInt()
            for (hit in hits) {
                val box = listOf(edge(hit.range.first, -1), t, edge(hit.range.last + 1, 1), b)
                out.add(Finding(hit.kind, if (rules.isEmpty()) hit.value else "******", hit.region, box, block.confidence))
            }
        }
        return out.sortedWith(compareBy({ it.bbox[1] }, { it.bbox[0] }))
    }
}
