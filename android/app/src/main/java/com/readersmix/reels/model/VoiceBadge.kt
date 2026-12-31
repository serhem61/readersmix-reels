package com.readersmix.reels.model

import org.json.JSONObject

data class VoiceBadge(val label: String, val hint: String? = null, val isFallback: Boolean = false) {
    val fullText: String
        get() = if (hint == null) label else "$label — $hint"

    companion object {
        fun from(engine: String?): VoiceBadge? {
            val e = engine?.trim()?.lowercase().orEmpty()
            return when {
                e == "gemini_tts" -> VoiceBadge("✨ صوت احترافي")
                e == "gemini_fallback" -> VoiceBadge("✨ صوت احترافي (احتياطي)", "كان ديمو الاستنساخ مزدحمًا", isFallback = true)
                e in setOf("demo_clone", "local_clone", "voxcpm_demo", "voxcpm_local") -> VoiceBadge("🎙️ صوتي")
                e.endsWith("_clone") && e.length > "_clone".length -> VoiceBadge("🎙️ صوتي")
                e == "edge_fallback" -> VoiceBadge("صوت حامد (احتياطي)", "كان ديمو الاستنساخ مزدحمًا", isFallback = true)
                e == "edge_tts" -> VoiceBadge("صوت حامد")
                else -> null
            }
        }

        /** Recognized voice_engine value from a JSON asset, or null. */
        fun parse(json: String?): String? {
            if (json.isNullOrBlank()) return null
            return try {
                val v = JSONObject(json).opt("voice_engine") as? String
                v?.trim()?.lowercase()?.takeIf { from(it) != null }
            } catch (_: Exception) {
                null
            }
        }

        fun merge(current: ReelJob, incoming: ReelJob): String? =
            current.voiceEngine?.takeIf { from(it) != null }
                ?: incoming.voiceEngine?.takeIf { from(it) != null }
    }
}

/** Builds workflow_dispatch inputs, shared by all creation modes. */
object DispatchInputs {
    fun topic(
        jobId: String,
        topic: String,
        goal: String,
        duration: String,
        voiceId: String,
        music: String,
        voiceStyle: String?,
        encode: (String) -> String,
        visualStyle: VisualStyle = VisualStyle.AUTO
    ): JSONObject = JSONObject().apply {
        put("job_id", jobId)
        put("mode", "topic")
        put("topic", topic.trim())
        put("goal", goal)
        put("duration", duration)
        put("voice", voiceId)
        put("music", music)
        put("style", visualStyle.key)
        val extra = JSONObject().put("music", music).put("style", visualStyle.key)
        // Topic mode carries the narration tone inside config_b64.
        if (supportsVoiceStyle(voiceId) && !voiceStyle.isNullOrBlank()) {
            extra.put("voice_style", voiceStyle)
        }
        put("config_b64", encode(extra.toString()))
    }

    fun config(jobId: String, configJson: JSONObject, encode: (String) -> String): JSONObject =
        JSONObject().apply {
            put("job_id", jobId)
            put("mode", "config")
            put("config_b64", encode(configJson.toString()))
            val music = configJson.opt("music") as? String
            if (!music.isNullOrBlank()) put("music", music)
            val style = configJson.opt("style") as? String
            if (!style.isNullOrBlank()) put("style", style)
        }
}
