package com.readersmix.reels.model

import org.json.JSONObject

/** Title / caption / hashtags of a finished reel, as shown and copied in the app. */
data class PostText(
    val title: String,
    /** Caption body without the title line and without the hashtags line. */
    val caption: String,
    val hashtags: List<String>,
    /** True when the reel came with the publishing pack format (TITLE:/CAPTION:/HASHTAGS:). */
    val isPack: Boolean = false
) {
    val hashtagsLine: String get() = hashtags.joinToString(" ")

    /** Ready to paste into Instagram / TikTok / Facebook: title, caption, blank line, hashtags. */
    fun fullText(): String = buildString {
        if (title.isNotBlank()) append(title.trim())
        if (caption.isNotBlank()) {
            if (isNotEmpty()) append("\n\n")
            append(caption.trim())
        }
        if (hashtags.isNotEmpty()) {
            if (isNotEmpty()) append("\n\n")
            append(hashtagsLine)
        }
    }

    /** The publishing pack exactly as the engine wrote it (TITLE / CAPTION / HASHTAGS). */
    fun packText(): String = buildString {
        append("TITLE:\n").append(title.trim()).append("\n\n")
        append("CAPTION:\n").append(caption.trim()).append("\n\n")
        append("HASHTAGS:\n").append(hashtagsLine)
    }

    /** What "copy all" puts on the clipboard: the full pack for new reels, the old combined text otherwise. */
    fun copyAllText(): String = if (isPack) packText() else fullText()

    val isEmpty: Boolean get() = title.isBlank() && caption.isBlank() && hashtags.isEmpty()
}

object PostTextParser {
    private val TAG = Regex("#[\\p{L}\\p{N}_]+")

    fun extractHashtags(text: String?): List<String> {
        if (text.isNullOrBlank()) return emptyList()
        return TAG.findAll(text).map { it.value }.distinct().toList()
    }

    private val HEADER = Regex("^(TITLE|CAPTION|HASHTAGS)\\s*[:：]\\s*(.*)$", RegexOption.IGNORE_CASE)

    /**
     * New engine format (caption.txt):
     *   TITLE:\n<title>\n\nCAPTION:\n<caption>\n\nHASHTAGS:\n#a #b #ReadersMix
     * Returns null when the text is not in this format (older reels keep the old parsing).
     */
    fun parsePack(text: String?): PostText? {
        if (text.isNullOrBlank()) return null
        val sections = linkedMapOf<String, MutableList<String>>()
        var current: String? = null
        for (raw in text.replace("\r\n", "\n").replace("\r", "\n").lines()) {
            val m = HEADER.find(raw.trim())
            if (m != null) {
                val name = m.groupValues[1].uppercase()
                if (sections.containsKey(name)) return null
                sections[name] = mutableListOf()
                current = name
                val rest = m.groupValues[2].trim()
                if (rest.isNotEmpty()) sections[name]!!.add(rest)
                continue
            }
            if (current == null) {
                if (raw.isNotBlank()) return null
                continue
            }
            sections[current]!!.add(raw.trim())
        }
        if (sections.keys.toList() != listOf("TITLE", "CAPTION", "HASHTAGS")) return null
        val title = sections["TITLE"]!!.filter { it.isNotEmpty() }.joinToString(" ").trim()
        val caption = sections["CAPTION"]!!.joinToString("\n").replace(Regex("\n{3,}"), "\n\n").trim()
        val tags = extractHashtags(sections["HASHTAGS"]!!.joinToString(" "))
        if (title.isEmpty() && caption.isEmpty() && tags.isEmpty()) return null
        return PostText(title = title, caption = caption, hashtags = tags, isPack = true)
    }

    private fun norm(s: String) = s.replace(Regex("[\\p{So}\\p{Sk}\\uFE0F]"), "").replace(Regex("\\s+"), " ").trim()

    /**
     * Builds the post text from whatever the release contains.
     * caption.txt (engine.py caption()): "<title> <emoji>" / summary / tail / "🌐 readersmix.com | @readersmix" / "" / "#tags..."
     * config.json: title, hashtags[]; meta.json: title, caption, script; script.txt: "العنوان: ..." + hashtags line.
     */
    fun parse(
        captionTxt: String?,
        configJson: String?,
        metaJson: String?,
        scriptTxt: String?,
        fallbackTitle: String
    ): PostText {
        var cfgTitle: String? = null
        var cfgTags: List<String> = emptyList()
        if (!configJson.isNullOrBlank()) {
            runCatching {
                val c = JSONObject(configJson)
                cfgTitle = c.optString("title", "").ifBlank { null }
                val arr = c.optJSONArray("hashtags")
                if (arr != null) cfgTags = (0 until arr.length()).map { arr.optString(it) }.filter { it.isNotBlank() }
                    .map { if (it.startsWith("#")) it else "#$it" }
            }
        }
        var metaTitle: String? = null
        var metaCaption: String? = null
        var metaScript: String? = null
        if (!metaJson.isNullOrBlank()) {
            runCatching {
                val m = JSONObject(metaJson)
                metaTitle = m.optString("title", "").ifBlank { null }
                metaCaption = m.optString("caption", "").ifBlank { null }
                metaScript = m.optString("script", "").ifBlank { null }
            }
        }
        val caption = captionTxt?.takeIf { it.isNotBlank() } ?: metaCaption
        parsePack(caption)?.let { return it }
        if (captionTxt.isNullOrBlank()) parsePack(metaCaption)?.let { return it }
        val script = scriptTxt?.takeIf { it.isNotBlank() } ?: metaScript
        val scriptTitle = script?.lines()?.firstOrNull { it.trim().startsWith("العنوان:") }
            ?.substringAfter("العنوان:")?.trim()?.ifBlank { null }

        val lines = caption?.lines()?.map { it.trim() } ?: emptyList()
        val tagLineIdx = lines.indexOfLast { it.isNotEmpty() && it.split(Regex("\\s+")).all { w -> w.startsWith("#") } }
        val captionTags = if (tagLineIdx >= 0) extractHashtags(lines[tagLineIdx]) else emptyList()
        val scriptTags = extractHashtags(script?.lines()?.lastOrNull { extractHashtags(it).isNotEmpty() && it.trim().startsWith("#") })

        val hashtags = when {
            cfgTags.isNotEmpty() -> cfgTags.distinct()
            captionTags.isNotEmpty() -> captionTags
            else -> scriptTags
        }

        val firstLine = lines.firstOrNull { it.isNotEmpty() }
        val title = listOf(cfgTitle, metaTitle, scriptTitle, firstLine?.let { norm(it) }, fallbackTitle)
            .firstOrNull { !it.isNullOrBlank() }?.trim().orEmpty()

        val body = if (lines.isNotEmpty()) {
            val firstIdx = lines.indexOfFirst { it.isNotEmpty() }
            lines.filterIndexed { i, l -> i != firstIdx && i != tagLineIdx }
                .dropWhile { it.isEmpty() }
                .dropLastWhile { it.isEmpty() }
                .joinToString("\n")
                .replace(Regex("\\n{3,}"), "\n\n")
        } else ""

        return PostText(title = title, caption = body, hashtags = hashtags)
    }
}

/** Post text for a stored job (uses stored title/hashtags when the worker already extracted them). */
fun ReelJob.postText(): PostText {
    val parsed = PostTextParser.parse(captionText, null, null, scriptText, displayTitle)
    // The publishing pack is authoritative: stored postTitle/hashtags may come from config.json (topic title).
    if (parsed.isPack) return parsed
    return parsed.copy(
        title = postTitle?.takeIf { it.isNotBlank() } ?: parsed.title,
        hashtags = hashtags.ifEmpty { parsed.hashtags }
    )
}
