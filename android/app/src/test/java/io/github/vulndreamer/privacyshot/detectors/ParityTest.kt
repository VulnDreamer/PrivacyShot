package io.github.vulndreamer.privacyshot.detectors

import org.json.JSONArray
import org.junit.Assert.*
import org.junit.Test

class ParityTest {
    private fun box(a: JSONArray) = List(4) { a.getInt(it) }

    @Test fun reference() {
        val all = JSONArray(javaClass.getResourceAsStream("/cases.json")!!.bufferedReader().use { it.readText() })
        assertTrue(all.length() >= 78)
        repeat(all.length()) { n ->
            val row = all.getJSONObject(n)
            val inputs = row.getJSONArray("blocks")
            val blocks = List(inputs.length()) {
                val b = inputs.getJSONObject(it)
                Block(b.getString("text"), box(b.getJSONArray("bbox")), b.getDouble("confidence"))
            }
            val regions = row.getJSONArray("regions")
            val expected = row.getJSONArray("expected")
            val findings = List(expected.length()) {
                val f = expected.getJSONObject(it)
                Finding(f.getString("kind"), f.getString("text"), f.getString("region"),
                    box(f.getJSONArray("bbox")), f.getDouble("confidence"))
            }
            assertEquals("case $n", findings, Detector.detect(blocks, List(regions.length()) { regions.getString(it) }.toSet()))
        }
    }

    @Test fun localRules() {
        val b = listOf(Block("ABcd42 13812345678", listOf(0,0,180,20)))
        val r = UserRule(" abCD42 ")
        val hits = Detector.detect(b, rules = listOf(r, UserRule("3456"), UserRule("cd[0-9]+", regex=true)))
        assertEquals(3, hits.count { it.kind == "custom" })
        assertTrue(hits.all { it.text == "******" })
        assertEquals(listOf(8,0,72,20), hits[1].bbox)
        for (rule in listOf(r.toggled(), UserRule("abcd42", sensitive=true), UserRule("[", regex=true))) {
            assertTrue(Detector.detect(b, rules=listOf(rule)).none { it.kind == "custom" })
        }
    }
}
