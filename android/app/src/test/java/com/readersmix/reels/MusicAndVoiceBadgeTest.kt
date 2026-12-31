package com.readersmix.reels

import com.readersmix.reels.model.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.util.Base64

class MusicAndVoiceBadgeTest {
    private val enc: (String) -> String = { Base64.getEncoder().encodeToString(it.toByteArray(Charsets.UTF_8)) }
    private fun dec(s: String) = JSONObject(String(Base64.getDecoder().decode(s), Charsets.UTF_8))

    @Test
    fun musicOptionsAndDefaults() {
        assertEquals(
            listOf("lofi", "ambient", "pad", "cinematic", "upbeat", "tension", "off"),
            MusicOption.entries.map { it.key }
        )
        assertEquals(
            listOf("دافئ ناعم (لو-فاي)", "هادئ عميق", "سينمائي خفيف", "سينمائي", "حماسي", "تشويق", "بدون موسيقى"),
            MusicOption.entries.map { it.arLabel }
        )
        assertEquals(MusicOption.LOFI, TopicReelDraft().music)
        assertEquals(MusicOption.LOFI, QuickReelDraft().music)
        assertEquals(MusicOption.LOFI, AdvancedReelDraft().music)
        assertEquals(MusicOption.LOFI, MusicOption.fromKey(null))
        for (old in MusicOption.entries) assertEquals(old, MusicOption.fromKey(old.key))
    }

    @Test
    fun everyMusicChoiceReachesBothDispatchFieldsInAllModes() {
        for (m in MusicOption.entries) {
            for (voice in listOf("clone", "ar-SA-HamedNeural")) {
                val t = DispatchInputs.topic("rm-test", " موضوع تجريبي ", "auto", "medium", voice, m.key, "calm", enc)
                assertEquals("topic", t.getString("mode"))
                assertEquals("موضوع تجريبي", t.getString("topic"))
                assertEquals(m.key, t.getString("music"))
                val extra = dec(t.getString("config_b64"))
                assertEquals(m.key, extra.getString("music"))
                if (voice == "clone") assertEquals("calm", extra.getString("voice_style"))
                else assertFalse(extra.has("voice_style"))
            }
            val quick = ReelConfigBuilder.buildQuickConfigJson(
                "rm-test", QuickReelDraft(title = "عنوان", points = listOf("نقطة أولى"), music = m)
            )
            val advanced = ReelConfigBuilder.buildAdvancedConfigJson("rm-test", AdvancedReelDraft(title = "عنوان", music = m))
            for (cfg in listOf(quick, advanced)) {
                val c = DispatchInputs.config("rm-test", cfg, enc)
                assertEquals("config", c.getString("mode"))
                assertEquals(m.key, c.getString("music"))
                assertEquals(m.key, dec(c.getString("config_b64")).getString("music"))
            }
        }
        assertEquals("off", MusicOption.OFF.key)
    }

    @Test
    fun voiceBadgesMatchEngine() {
        for (e in listOf("demo_clone", "local_clone")) {
            assertEquals(VoiceBadge("🎙️ صوتي"), VoiceBadge.from(VoiceBadge.parse(JSONObject().put("voice_engine", e).toString())))
        }
        val f = VoiceBadge.from(VoiceBadge.parse("""{"voice_engine":"edge_fallback"}"""))!!
        assertEquals("صوت حامد (احتياطي)", f.label)
        assertEquals("كان ديمو الاستنساخ مزدحمًا", f.hint)
        assertTrue(f.isFallback)
        assertEquals(VoiceBadge("صوت حامد"), VoiceBadge.from(VoiceBadge.parse("""{"voice_engine":"edge_tts"}""")))
    }

    @Test
    fun missingOrInvalidVoiceBadgeShowsNothing() {
        for (json in listOf(null, "", "{}", """{"voice_engine":""}""", """{"voice_engine":null}""", "not json", """{"voice_engine":"offline_fallback"}""")) {
            assertNull(VoiceBadge.parse(json))
        }
        assertNull(VoiceBadge.from(null))
    }

    @Test
    fun concurrentUpdatesDoNotEraseKnownVoice() {
        val empty = ReelJob(jobId = "rm-test", title = "t", createdAtIso = "")
        val known = empty.copy(voiceEngine = "demo_clone", voiceEngineChecked = true)
        assertEquals("demo_clone", VoiceBadge.merge(known, empty))
        assertEquals("demo_clone", VoiceBadge.merge(empty, known))
        assertNull(VoiceBadge.merge(empty, empty))
    }
}
