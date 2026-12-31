package com.readersmix.reels

import com.readersmix.reels.model.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.util.Base64

class ProVoiceTest {
    private val enc: (String) -> String = { Base64.getEncoder().encodeToString(it.toByteArray(Charsets.UTF_8)) }
    private fun dec(s: String) = JSONObject(String(Base64.getDecoder().decode(s), Charsets.UTF_8))

    @Test fun pickerOrderAndFreshDefaults() {
        assertEquals(
            listOf(
                "pro", "clone", "ar-SA-HamedNeural", "ar-AE-HamdanNeural",
                "ar-SA-ZariyahNeural", "ar-EG-ShakirNeural", "ar-EG-SalmaNeural",
                "ar-DZ-IsmaelNeural", "ar-DZ-AminaNeural", "ar-JO-TaimNeural"
            ),
            ARABIC_VOICES.map { it.id }
        )
        assertEquals(
            listOf("صوت احترافي طبيعي (Gemini)", "صوتي (مستنسخ)", "حامد — سعودي", "حمدان — إماراتي"),
            ARABIC_VOICES.take(4).map { it.arName }
        )
        assertEquals("pro", TopicReelDraft().voiceId)
        assertEquals("pro", QuickReelDraft().voiceId)
        assertEquals("pro", AdvancedReelDraft().voiceId)
    }

    @Test fun oldDefaultMigratesOnlyOnce() {
        assertEquals("pro", VoicePreferenceMigration.migratedVoice("ar-SA-HamedNeural", false))
        assertEquals("ar-SA-HamedNeural", VoicePreferenceMigration.migratedVoice("ar-SA-HamedNeural", true))
        assertNull(VoicePreferenceMigration.migratedVoice(null, false))
        for (v in ARABIC_VOICES.map { it.id }.filter { it != "ar-SA-HamedNeural" }) {
            assertEquals(v, VoicePreferenceMigration.migratedVoice(v, false))
            assertEquals(v, VoicePreferenceMigration.migratedVoice(v, true))
        }
    }

    @Test fun tonesReachEveryModeForProAndCloneOnly() {
        for (voice in ARABIC_VOICES.map { it.id }) {
            val styled = voice == "pro" || voice == "clone"
            assertEquals(styled, supportsVoiceStyle(voice))
            for (style in VoiceStyleOption.entries) {
                val topic = DispatchInputs.topic("rm-test", "موضوع", "auto", "medium", voice, "lofi", style.key, enc)
                assertEquals(voice, topic.getString("voice"))
                val quick = ReelConfigBuilder.buildQuickConfigJson(
                    "rm-test",
                    QuickReelDraft(title = "عنوان", points = listOf("نقطة أولى"), voiceId = voice, voiceStyle = style)
                )
                val advanced = ReelConfigBuilder.buildAdvancedConfigJson(
                    "rm-test", AdvancedReelDraft(title = "عنوان", voiceId = voice, voiceStyle = style)
                )
                val configs = listOf(quick, advanced).map { dec(DispatchInputs.config("rm-test", it, enc).getString("config_b64")) }
                for (cfg in configs) {
                    if (styled) assertEquals(voice, cfg.getString("voice_tts"))
                    else assertEquals(voice, cfg.getJSONObject("voice_tts").getString("voice"))
                }
                for (payload in configs + dec(topic.getString("config_b64"))) {
                    if (styled) assertEquals(style.key, payload.getString("voice_style"))
                    else assertFalse(payload.has("voice_style"))
                }
            }
        }
    }

    @Test fun allVoiceEngineBadges() {
        val expected = mapOf(
            "gemini_tts" to VoiceBadge("✨ صوت احترافي"),
            "gemini_fallback" to VoiceBadge("✨ صوت احترافي (احتياطي)", "كان ديمو الاستنساخ مزدحمًا", isFallback = true),
            "demo_clone" to VoiceBadge("🎙️ صوتي"),
            "local_clone" to VoiceBadge("🎙️ صوتي"),
            "voxcpm_demo" to VoiceBadge("🎙️ صوتي"),
            "voxcpm_local" to VoiceBadge("🎙️ صوتي"),
            "edge_fallback" to VoiceBadge("صوت حامد (احتياطي)", "كان ديمو الاستنساخ مزدحمًا", isFallback = true),
            "edge_tts" to VoiceBadge("صوت حامد")
        )
        for ((engine, badge) in expected) {
            val parsed = VoiceBadge.parse(JSONObject().put("voice_engine", engine).toString())
            assertEquals(engine, parsed)
            assertEquals(badge, VoiceBadge.from(parsed))
        }
        assertEquals(
            "✨ صوت احترافي (احتياطي) — كان ديمو الاستنساخ مزدحمًا",
            VoiceBadge.from("gemini_fallback")!!.fullText
        )
    }
}
