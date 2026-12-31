package com.readersmix.reels.model

import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import kotlin.random.Random

object ReelConfigBuilder {

    private val AUTO_TRANSITIONS = listOf(
        "whip_left", "zoom_blur", "flash", "light_leak", "whip_right", "glitch"
    )

    private val QUICK_IMAGE_QUERIES = listOf(
        "sunrise mountains",
        "reading book",
        "morning coffee",
        "notebook desk",
        "wooden desk lamp",
        "forest path",
        "library study"
    )

    private val QUICK_ICONS = listOf("💡", "🚀", "✍️", "🎯", "📚", "⚡")

    fun generateJobId(now: Date = Date()): String {
        val fmt = SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).apply {
            timeZone = TimeZone.getTimeZone("UTC")
        }
        val suffix = (1..4).map { "abcdefghijklmnopqrstuvwxyz0123456789"[Random.nextInt(36)] }.joinToString("")
        return "rm-${fmt.format(now)}-$suffix"
    }

    fun nowIso(now: Date = Date()): String {
        val fmt = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US).apply {
            timeZone = TimeZone.getTimeZone("UTC")
        }
        return fmt.format(now)
    }

    
    fun validateTopicDraft(draft: TopicReelDraft): List<String> {
        val errs = mutableListOf<String>()
        val t = draft.topic.trim()
        if (t.isBlank()) {
            errs.add("اكتب عنوان الموضوع أولًا.")
        } else if (t.length < 3) {
            errs.add("عنوان الموضوع قصير جدًا، اكتب عنوانًا واضحًا.")
        }
        return errs
    }

    fun validateQuickDraft(draft: QuickReelDraft): List<String> {
        val errors = mutableListOf<String>()
        if (draft.title.trim().length < 3) {
            errors.add("اكتب عنوانًا أو جملة افتتاحية لا تقل عن 3 أحرف.")
        }
        val nonEmptyPoints = draft.points.map { it.trim() }.filter { it.isNotEmpty() }
        if (nonEmptyPoints.size < 3) {
            errors.add("أدخل 3 نقاط على الأقل في الوضع السريع (الحد الأقصى 6 نقاط).")
        }
        if (nonEmptyPoints.size > 6) {
            errors.add("الحد الأقصى في الوضع السريع هو 6 نقاط.")
        }
        return errors
    }

    fun validateAdvancedDraft(draft: AdvancedReelDraft): List<String> {
        val errors = mutableListOf<String>()
        if (draft.scenes.size < 2) {
            errors.add("قالب الريلز يتطلب مشهدين على الأقل.")
        }
        draft.scenes.forEachIndexed { idx, sc ->
            val n = idx + 1
            when (sc.type) {
                SceneType.COMPARE -> {
                    if (sc.bad.isBlank() || sc.good.isBlank()) {
                        errors.add("المشهد $n (مقارنة): يجب إدخال نص الخطأ الشائع ونص القاعدة الذهبية.")
                    }
                }
                SceneType.CHECKLIST -> {
                    val items = parseChecklistItems(sc.checklistItemsText)
                    if (items.isEmpty()) {
                        errors.add("المشهد $n (قائمة نقاط): أضف عنصرًا واحدًا على الأقل (كل سطر عنصر).")
                    }
                }
                else -> {
                    if (sc.title.isBlank()) {
                        errors.add("المشهد $n (${sc.type.arLabel}): يجب كتابة النص الرئيسي.")
                    }
                }
            }
        }
        return errors
    }

    fun buildQuickConfigJson(jobId: String, draft: QuickReelDraft): JSONObject {
        val title = draft.title.trim()
        val badge = draft.badge.trim().ifEmpty { "Readers Mix" }
        val points = draft.points.map { it.trim() }.filter { it.isNotEmpty() }.take(6)
        val ctaQ = draft.ctaQuestion.trim().ifEmpty { "أي نقطة ستبدأ بتطبيقها اليوم؟" }

        val scenes = JSONArray()

        // 1. Hook scene
        scenes.put(JSONObject().apply {
            put("type", "hook")
            put("badge", badge)
            put("title", title)
            put("highlight", pickHighlight(title))
            put("subtitle", "خطوات عملية مختصرة من Readers Mix")
            put("image_query", QUICK_IMAGE_QUERIES[0])
            put("narr", title)
        })

        // 2. Point scenes alternating image / stat / icon
        points.forEachIndexed { i, point ->
            val num = i + 1
            val trans = AUTO_TRANSITIONS[i % AUTO_TRANSITIONS.size]
            val imgQuery = QUICK_IMAGE_QUERIES[(i + 1) % QUICK_IMAGE_QUERIES.size]
            val sceneObj = when (i % 3) {
                0 -> JSONObject().apply {
                    put("type", "image")
                    put("badge", "النقطة 0$num")
                    put("title", point)
                    put("highlight", pickHighlight(point))
                    put("subtitle", "طبّقها باستمرار لترى الفرق")
                    put("image_query", imgQuery)
                    put("transition", trans)
                    put("narr", "${arabicOrdinal(num)}، $point.")
                }
                1 -> JSONObject().apply {
                    put("type", "stat")
                    put("badge", "النقطة 0$num")
                    put("value", num)
                    put("suffix", "")
                    put("ring_pct", 0.75 + (i % 3) * 0.08)
                    put("title", point)
                    put("highlight", pickHighlight(point))
                    put("subtitle", "خطوة صغيرة تصنع أثرًا كبيرًا")
                    put("image_query", imgQuery)
                    put("transition", trans)
                    put("narr", "${arabicOrdinal(num)}، $point.")
                }
                else -> JSONObject().apply {
                    put("type", "icon")
                    put("badge", "النقطة 0$num")
                    put("icon", QUICK_ICONS[i % QUICK_ICONS.size])
                    put("title", point)
                    put("highlight", pickHighlight(point))
                    put("subtitle", "الاستمرار هو سر النتيجة")
                    put("image_query", imgQuery)
                    put("transition", trans)
                    put("narr", "${arabicOrdinal(num)}، $point.")
                }
            }
            scenes.put(sceneObj)
        }

        // 3. Checklist summary
        scenes.put(JSONObject().apply {
            put("type", "checklist")
            put("badge", "الخلاصة السريعة")
            put("title", "احفظ هذه النقاط وابدأ اليوم")
            put("highlight", "ابدأ اليوم")
            put("items", JSONArray(points.take(4)))
            put("transition", "whip_right")
            put("narr", "احفظ هذه النقاط وابدأ بتطبيق أول خطوة اليوم.")
        })

        // 4. CTA scene
        scenes.put(JSONObject().apply {
            put("type", "cta")
            put("title", ctaQ)
            put("highlight", pickHighlight(ctaQ))
            put("cta_text", "تابعنا للمزيد 💚")
            put("transition", "zoom_blur")
            put("narr", "احفظ الفيديو وتابع ريدرز ميكس لكل جديد.")
        })

        return JSONObject().apply {
            put("name", sanitizeName(jobId))
            put("template", "pro")
            put("pack", "discipline")
            put("music", draft.music.key)
            put("style", draft.visualStyle.key)
            put("sfx", "soft")
            put("fps", 30)
            put("crf", 22)
            if (supportsVoiceStyle(draft.voiceId)) {
                put("voice_tts", draft.voiceId)
                put("voice_style", draft.voiceStyle.key)
            } else {
                put("voice_tts", JSONObject().apply {
                    put("voice", draft.voiceId)
                    put("rate", "+14%")
                })
            }
            put("emoji", "💚")
            put("title", title)
            put("summary", "$title — ${points.size} نقاط عملية مختصرة.")
            put("question", ctaQ)
            put("hashtags", JSONArray(listOf("#ريدرز_ميكس", "#ReadersMix", "#تطوير_الذات", "#محتوى_معرفي")))
            put("scenes", scenes)
        }
    }

    fun buildAdvancedConfigJson(jobId: String, draft: AdvancedReelDraft): JSONObject {
        val mainTitle = draft.title.trim().ifEmpty {
            draft.scenes.firstOrNull()?.title?.trim().orEmpty().ifEmpty { "ريلز Readers Mix" }
        }
        val scenesArr = JSONArray()

        draft.scenes.forEachIndexed { idx, sc ->
            val obj = JSONObject()
            obj.put("type", sc.type.key)
            if (sc.badge.isNotBlank()) obj.put("badge", sc.badge.trim())
            if (sc.title.isNotBlank()) {
                obj.put("title", sc.title.trim())
                obj.put("highlight", sc.highlight.trim().ifEmpty { pickHighlight(sc.title.trim()) })
            }
            if (sc.subtitle.isNotBlank()) obj.put("subtitle", sc.subtitle.trim())
            if (sc.imageQuery.isNotBlank()) obj.put("image_query", sc.imageQuery.trim())
            if (idx > 0) {
                obj.put("transition", AUTO_TRANSITIONS[(idx - 1) % AUTO_TRANSITIONS.size])
            }

            when (sc.type) {
                SceneType.COMPARE -> {
                    obj.put("bad_label", sc.badLabel.trim().ifEmpty { "الخطأ الشائع" })
                    obj.put("bad", sc.bad.trim())
                    obj.put("good_label", sc.goodLabel.trim().ifEmpty { "القاعدة الذهبية" })
                    obj.put("good", sc.good.trim())
                }
                SceneType.CHECKLIST -> {
                    val items = parseChecklistItems(sc.checklistItemsText)
                    obj.put("items", JSONArray(items))
                }
                SceneType.STAT -> {
                    val numVal = sc.statValue.trim().toDoubleOrNull() ?: 1.0
                    obj.put("value", if (numVal % 1.0 == 0.0) numVal.toInt() else numVal)
                    obj.put("suffix", sc.statSuffix.trim())
                    obj.put("ring_pct", 0.82)
                }
                SceneType.ICON -> {
                    obj.put("icon", sc.iconEmoji.trim().ifEmpty { "✨" })
                }
                SceneType.QUOTE -> {
                    obj.put("author", sc.author.trim().ifEmpty { "Readers Mix" })
                }
                SceneType.CTA -> {
                    obj.put("cta_text", sc.ctaText.trim().ifEmpty { "تابعنا للمزيد 💚" })
                }
                else -> Unit
            }

            val autoNarration = buildAutoNarration(sc)
            val finalNarr = if (sc.autoNarr || sc.narr.isBlank()) autoNarration else sc.narr.trim()
            if (finalNarr.isNotBlank()) {
                obj.put("narr", finalNarr)
            }
            scenesArr.put(obj)
        }

        return JSONObject().apply {
            put("name", sanitizeName(jobId))
            put("template", "pro")
            put("pack", "mind")
            put("music", draft.music.key)
            put("style", draft.visualStyle.key)
            put("sfx", "soft")
            put("fps", 30)
            put("crf", 22)
            if (supportsVoiceStyle(draft.voiceId)) {
                put("voice_tts", draft.voiceId)
                put("voice_style", draft.voiceStyle.key)
            } else {
                put("voice_tts", JSONObject().apply {
                    put("voice", draft.voiceId)
                    put("rate", "+14%")
                })
            }
            put("emoji", "💚")
            put("title", mainTitle)
            put("summary", draft.summary.trim().ifEmpty { mainTitle })
            put("question", draft.question.trim().ifEmpty { "ما رأيك؟ شاركنا في التعليقات" })
            put("hashtags", JSONArray(listOf("#ريدرز_ميكس", "#ReadersMix", "#تطوير_الذات")))
            put("scenes", scenesArr)
        }
    }

    private fun buildAutoNarration(sc: SceneDraft): String = when (sc.type) {
        SceneType.COMPARE -> "بدل أن ${sc.bad.trim()}، جرب أن ${sc.good.trim()}."
        SceneType.CHECKLIST -> {
            val items = parseChecklistItems(sc.checklistItemsText)
            val head = sc.title.trim().ifEmpty { "تذكر هذه النقاط" }
            if (items.isEmpty()) head else "$head: ${items.joinToString("، ")}."
        }
        SceneType.CTA -> sc.title.trim().ifEmpty { "احفظ الفيديو وتابع ريدرز ميكس لكل جديد." }
        else -> listOf(sc.title.trim(), sc.subtitle.trim()).filter { it.isNotEmpty() }.joinToString("، ")
    }

    private fun parseChecklistItems(raw: String): List<String> =
        raw.lines().map { it.trim().trimStart('-', '•', '*').trim() }.filter { it.isNotEmpty() }

    private fun pickHighlight(text: String): String {
        val words = text.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }
        return when {
            words.size >= 4 -> words.takeLast(2).joinToString(" ")
            words.size >= 2 -> words.last()
            else -> text.trim()
        }
    }

    private fun arabicOrdinal(n: Int): String = when (n) {
        1 -> "أولًا"
        2 -> "ثانيًا"
        3 -> "ثالثًا"
        4 -> "رابعًا"
        5 -> "خامسًا"
        6 -> "سادسًا"
        else -> "النقطة $n"
    }

    private fun sanitizeName(raw: String): String =
        raw.replace(Regex("[^a-zA-Z0-9_-]"), "-").trim('-').ifEmpty { "reel" }
}

/** Helpers for delivering the cloned-voice tone to the backend without new workflow inputs. */
object VoiceStylePayload {
    /**
     * Topic mode: render.yml ignores config_b64 when mode=topic, so the chosen tone travels
     * inside config_b64 as a tiny JSON object {"voice_style": "calm"}. Needs the backend patch
     * backend-voice-style.patch to be honoured; without it the backend keeps its default (excited).
     */
    fun topicStyleJson(style: VoiceStyleOption): String =
        JSONObject().put("voice_style", style.key).toString()
}
