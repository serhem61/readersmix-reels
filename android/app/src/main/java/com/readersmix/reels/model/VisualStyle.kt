package com.readersmix.reels.model

import org.json.JSONObject

enum class VisualStyle(val key: String, val arLabel: String) {
    AUTO("auto", "تلقائي (حسب الموضوع)"),
    CINEMATIC_DARK("cinematic_dark", "سينمائي داكن"),
    BOLD_KINETIC("bold_kinetic", "حركي جريء"),
    MINIMAL_EDITORIAL("minimal_editorial", "تحريري هادئ"),
    SPLIT_STORY("split_story", "قصصي مقسّم"),
    NOTEBOOK_CARD("notebook_card", "بطاقات ودفتر"),
    NEWS_TECH("news_tech", "أخبار وتقنية"),
    ANIMATED_CHARACTERS("animated_characters", "رسوم متحركة");

    companion object {
        fun find(key: String?): VisualStyle? =
            entries.firstOrNull { it.key == key?.trim()?.lowercase() }

        fun fromKey(key: String?): VisualStyle = find(key) ?: AUTO

        /** Actual visual style recorded by the engine in meta.json or result.json. */
        fun parse(json: String?): String? {
            if (json.isNullOrBlank()) return null
            return try {
                find(JSONObject(json).opt("style") as? String)?.key
            } catch (_: Exception) {
                null
            }
        }
    }
}

object DispatchRetry {
    data class Response(val code: Int, val body: String = "") {
        val successful: Boolean get() = code in 200..299
    }

    fun shouldRetryWithoutStyle(response: Response, payload: JSONObject): Boolean {
        if (response.code != 422) return false
        if (payload.optJSONObject("inputs")?.has("style") != true) return false
        val body = response.body.lowercase()
        val unexpected = body.contains("unexpected input") ||
            body.contains("unexpected_input") ||
            body.contains("unexpected parameter")
        return unexpected && body.contains("style")
    }

    /** Retries at most once, only when an older workflow rejects the style input. */
    fun execute(payload: JSONObject, send: (JSONObject) -> Response): Response {
        val first = send(payload)
        if (!shouldRetryWithoutStyle(first, payload)) return first
        val retry = JSONObject(payload.toString())
        // Keep style inside config_b64; only remove the workflow input.
        retry.getJSONObject("inputs").remove("style")
        return send(retry)
    }
}
