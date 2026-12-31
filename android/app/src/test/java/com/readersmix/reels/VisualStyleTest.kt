package com.readersmix.reels

import com.readersmix.reels.model.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.util.Base64

class VisualStyleTest {
    private val enc: (String) -> String = { Base64.getEncoder().encodeToString(it.toByteArray(Charsets.UTF_8)) }
    private fun dec(s: String) = JSONObject(String(Base64.getDecoder().decode(s), Charsets.UTF_8))

    @Test fun optionsAndDefaults() {
        assertEquals(
            listOf(
                "auto" to "إخراج ذكي تلقائي",
                "cinematic_dark" to "سينمائي داكن",
                "bold_kinetic" to "نصوص حركية",
                "minimal_editorial" to "تحريري هادئ",
                "split_story" to "قصصي ومقارنات",
                "notebook_card" to "شرح تعليمي",
                "news_tech" to "أخبار وتقنية",
                "animated_characters" to "شخصيات متحركة"
            ),
            VisualStyle.entries.map { it.key to it.arLabel }
        )
        assertEquals(VisualStyle.AUTO, TopicReelDraft().visualStyle)
        assertEquals(VisualStyle.AUTO, QuickReelDraft().visualStyle)
        assertEquals(VisualStyle.AUTO, AdvancedReelDraft().visualStyle)
        assertEquals(VisualStyle.AUTO, VisualStyle.fromKey(null))
        assertEquals(VisualStyle.AUTO, VisualStyle.fromKey("unknown"))
        for (s in VisualStyle.entries) {
            assertEquals(s, VisualStyle.fromKey(s.key))
            assertTrue(s.description.isNotBlank())
        }
    }

    private fun allDispatches(s: VisualStyle): List<JSONObject> {
        val topic = DispatchInputs.topic("rm-test", "موضوع تجريبي", "auto", "medium", "pro", "lofi", "calm", enc, s)
        val quick = ReelConfigBuilder.buildQuickConfigJson(
            "rm-test", QuickReelDraft(title = "عنوان", points = listOf("أولى", "ثانية", "ثالثة"), visualStyle = s)
        )
        val advanced = ReelConfigBuilder.buildAdvancedConfigJson(
            "rm-test", AdvancedReelDraft(title = "عنوان", visualStyle = s)
        )
        return listOf(topic, DispatchInputs.config("rm-test", quick, enc), DispatchInputs.config("rm-test", advanced, enc))
    }

    @Test fun everyStyleReachesBothFieldsInAllModes() {
        for (s in VisualStyle.entries) {
            val inputs = allDispatches(s)
            assertEquals(listOf("topic", "config", "config"), inputs.map { it.getString("mode") })
            for (i in inputs) {
                assertEquals(s.key, i.getString("style"))
                val cfg = dec(i.getString("config_b64"))
                assertEquals(s.key, cfg.getString("style"))
                assertEquals(if (i.getString("mode") == "topic") "calm" else "excited", cfg.getString("voice_style"))
            }
        }
    }

    private fun payload(i: JSONObject) = JSONObject().put("ref", "main").put("inputs", i)
    private val unexpected = JSONObject().put("message", "Unexpected inputs provided: [\"style\"]").toString()

    @Test fun unexpectedStyleRetriesOnceAndKeepsEncodedConfig() {
        for (i in allDispatches(VisualStyle.BOLD_KINETIC)) {
            val original = payload(i)
            val sent = mutableListOf<JSONObject>()
            val result = DispatchRetry.execute(original) { p ->
                sent.add(JSONObject(p.toString()))
                if (sent.size == 1) DispatchRetry.Response(422, unexpected) else DispatchRetry.Response(204)
            }
            assertEquals(204, result.code)
            assertEquals(2, sent.size)
            assertEquals("bold_kinetic", sent[0].getJSONObject("inputs").getString("style"))
            val retry = sent[1].getJSONObject("inputs")
            assertFalse(retry.has("style"))
            assertEquals(i.getString("config_b64"), retry.getString("config_b64"))
            assertEquals("main", sent[1].getString("ref"))
            assertTrue(original.getJSONObject("inputs").has("style"))
        }

        var calls = 0
        val failed = DispatchRetry.execute(payload(allDispatches(VisualStyle.AUTO).first())) {
            calls++
            DispatchRetry.Response(422, unexpected)
        }
        assertEquals(2, calls)
        assertEquals(422, failed.code)
    }

    @Test fun otherResponsesAreNotRetried() {
        val responses = listOf(
            DispatchRetry.Response(204),
            DispatchRetry.Response(422, "No ref found for: main"),
            DispatchRetry.Response(422, "Unexpected inputs provided: [\"music\"]"),
            DispatchRetry.Response(401, unexpected),
            DispatchRetry.Response(500, unexpected)
        )
        for (r in responses) {
            var calls = 0
            val result = DispatchRetry.execute(payload(allDispatches(VisualStyle.AUTO).first())) {
                calls++
                r
            }
            assertEquals(1, calls)
            assertEquals(r, result)
        }
    }

    @Test fun metadataStylesProduceArabicLabels() {
        for (s in VisualStyle.entries) {
            val parsed = VisualStyle.parse(JSONObject().put("style", s.key).put("voice_style", "calm").toString())
            assertEquals(s.arLabel, VisualStyle.find(parsed)?.arLabel)
        }
        for (json in listOf(null, "", "{}", "not json", "{\"style\":null}", "{\"style\":\"unknown\"}", "{\"voice_style\":\"calm\"}")) {
            assertNull(VisualStyle.parse(json))
        }
    }
}
