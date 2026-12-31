package com.readersmix.reels.model

import java.util.UUID

enum class NewReelMode {
    TOPIC,
    QUICK,
    ADVANCED
}

enum class TopicGoalOption(val key: String, val arLabel: String) {
    AUTO("auto", "تلقائي"),
    TIPS("tips", "نصائح"),
    EDUCATIONAL("educational", "تعليمي"),
    MOTIVATIONAL("motivational", "تحفيزي"),
    STORY("story", "قصة وعبرة"),
    MYTH("myth", "خرافة وحقيقة"),
    COMPARISON("comparison", "مقارنة"),
    BOOK("book", "ملخص كتاب")
}

enum class DurationOption(val key: String, val arLabel: String) {
    SHORT("short", "قصير (~25 ث)"),
    MEDIUM("medium", "متوسط (~40 ث)")
}

enum class SceneType(val key: String, val arLabel: String, val hint: String) {
    HOOK("hook", "افتتاحية (Hook)", "جملة قوية تجذب المشاهد في أول ثانية"),
    IMAGE("image", "صورة ونص (Image)", "نقطة رئيسية مع صورة خلفية متحركة"),
    STAT("stat", "رقم وإحصائية (Stat)", "رقم بارز مع حلقة تقدم وعنوان"),
    COMPARE("compare", "مقارنة (Compare)", "الخطأ الشائع مقابل القاعدة الصحيحة"),
    CHECKLIST("checklist", "قائمة نقاط (Checklist)", "ملخص نقاط متتابعة مع علامات صح"),
    QUOTE("quote", "اقتباس (Quote)", "حكمة أو اقتباس مؤثر مع اسم القائل"),
    ICON("icon", "أيقونة ونص (Icon)", "فكرة سريعة مع رمز تعبيري بارز"),
    CTA("cta", "خاتمة ودعوة (CTA)", "دعوة للمتابعة والحفظ مع شعار Readers Mix")
}

data class VoiceOption(
    val id: String,
    val arName: String,
    val dialect: String,
    val desc: String
)

enum class VoiceStyleOption(val key: String, val arLabel: String) {
    EXCITED("excited", "متحمس"),
    CALM("calm", "هادئ"),
    NEUTRAL("neutral", "عادي");

    companion object {
        fun fromKey(key: String?): VoiceStyleOption =
            entries.firstOrNull { it.key == key?.trim()?.lowercase() } ?: EXCITED
    }
}

const val CLONE_VOICE_ID = "clone"
const val PRO_VOICE_ID = "pro"

/** Voices whose narration tone can be selected by the user. */
fun supportsVoiceStyle(voiceId: String): Boolean =
    voiceId == PRO_VOICE_ID || voiceId == CLONE_VOICE_ID

object VoicePreferenceMigration {
    /** One-time migration from the former default to the natural Gemini voice. */
    fun migratedVoice(saved: String?, alreadyMigrated: Boolean): String? =
        if (!alreadyMigrated && saved == "ar-SA-HamedNeural") PRO_VOICE_ID else saved
}

val ARABIC_VOICES = listOf(
    VoiceOption("pro", "صوت احترافي طبيعي (Gemini)", "طبيعي", "نبرة بشرية طبيعية"),
    VoiceOption("clone", "صوتي (مستنسخ)", "مستنسخ", "صوتك الشخصي عبر VoxCPM2"),
    VoiceOption("ar-SA-HamedNeural", "حامد — سعودي", "سعودي", "رجالي عميق وواثق"),
    VoiceOption("ar-AE-HamdanNeural", "حمدان — إماراتي", "إماراتي", "رجالي فصيح"),
    VoiceOption("ar-SA-ZariyahNeural", "زارية – سعودية", "سعودي", "نسائي واضح وهادئ"),
    VoiceOption("ar-EG-ShakirNeural", "شاكر – مصري", "مصري", "رجالي حيوي وواضح"),
    VoiceOption("ar-EG-SalmaNeural", "سلمى – مصرية", "مصري", "نسائي دافئ وسلس"),
    VoiceOption("ar-DZ-IsmaelNeural", "إسماعيل – جزائري", "جزائري", "رجالي"),
    VoiceOption("ar-DZ-AminaNeural", "أمينة – جزائرية", "جزائري", "نسائي"),
    VoiceOption("ar-JO-TaimNeural", "تيم – أردني", "أردني", "رجالي متزن")
)

enum class MusicOption(val key: String, val arLabel: String) {
    LOFI("lofi", "دافئ ناعم (لو-فاي)"),
    AMBIENT("ambient", "هادئ عميق"),
    PAD("pad", "سينمائي خفيف"),
    CINEMATIC("cinematic", "سينمائي"),
    UPBEAT("upbeat", "حماسي"),
    TENSION("tension", "تشويق"),
    OFF("off", "بدون موسيقى");

    companion object {
        val DEFAULT = LOFI

        /** Restores the remembered choice; fresh installs (or unknown values) get the default. */
        fun fromKey(key: String?): MusicOption = entries.firstOrNull { it.key == key } ?: DEFAULT
    }
}

data class TopicReelDraft(
    val topic: String = "",
    val goal: TopicGoalOption = TopicGoalOption.AUTO,
    val duration: DurationOption = DurationOption.MEDIUM,
    val voiceId: String = PRO_VOICE_ID,
    val voiceStyle: VoiceStyleOption = VoiceStyleOption.EXCITED,
    val music: MusicOption = MusicOption.DEFAULT,
    val visualStyle: VisualStyle = VisualStyle.AUTO
)

data class SceneDraft(
    val id: String = UUID.randomUUID().toString(),
    val type: SceneType = SceneType.IMAGE,
    val badge: String = "",
    val title: String = "",
    val highlight: String = "",
    val subtitle: String = "",
    val badLabel: String = "الخطأ الشائع",
    val bad: String = "",
    val goodLabel: String = "القاعدة الذهبية",
    val good: String = "",
    val statValue: String = "1",
    val statSuffix: String = "×",
    val iconEmoji: String = "✨",
    val author: String = "Readers Mix",
    val ctaText: String = "تابعنا للمزيد 💚",
    val checklistItemsText: String = "",
    val imageQuery: String = "",
    val autoNarr: Boolean = true,
    val narr: String = ""
)

data class QuickReelDraft(
    val title: String = "",
    val badge: String = "تطوير الذات",
    val points: List<String> = listOf("", "", ""),
    val ctaQuestion: String = "أي نقطة ستبدأ بتطبيقها اليوم؟",
    val voiceId: String = PRO_VOICE_ID,
    val voiceStyle: VoiceStyleOption = VoiceStyleOption.EXCITED,
    val music: MusicOption = MusicOption.DEFAULT,
    val visualStyle: VisualStyle = VisualStyle.AUTO
)

data class AdvancedReelDraft(
    val title: String = "",
    val summary: String = "",
    val question: String = "ما رأيك في هذا الموضوع؟",
    val voiceId: String = PRO_VOICE_ID,
    val voiceStyle: VoiceStyleOption = VoiceStyleOption.EXCITED,
    val music: MusicOption = MusicOption.DEFAULT,
    val scenes: List<SceneDraft> = listOf(
        SceneDraft(type = SceneType.HOOK, badge = "Readers Mix", title = "", subtitle = ""),
        SceneDraft(type = SceneType.IMAGE, badge = "النقطة 01", title = "", subtitle = ""),
        SceneDraft(type = SceneType.CTA, title = "احفظ الريلز وشاركه مع صديق", ctaText = "تابعنا للمزيد 💚")
    ),
    val visualStyle: VisualStyle = VisualStyle.AUTO
)

data class GitHubSettings(
    val username: String = "",
    val repo: String = "readersmix-reels",
    val branch: String = "main",
    val token: String = ""
) {
    val isConfigured: Boolean
        get() = username.isNotBlank() && repo.isNotBlank() && token.isNotBlank()
}

enum class JobStatus(val arLabel: String) {
    QUEUED("في الطابور"),
    IN_PROGRESS("جاري الصنع"),
    DOWNLOADING("جاري التنزيل"),
    DONE("تم"),
    FAILED("فشل");

    val isActive: Boolean
        get() = this == QUEUED || this == IN_PROGRESS || this == DOWNLOADING
}

data class ReelJob(
    val jobId: String,
    val title: String,
    val createdAtIso: String,
    val status: JobStatus = JobStatus.QUEUED,
    val runId: Long? = null,
    val htmlUrl: String? = null,
    val mp4AssetId: Long? = null,
    val coverAssetId: Long? = null,
    val captionAssetId: Long? = null,
    val captionText: String? = null,
    val scriptAssetId: Long? = null,
    val scriptText: String? = null,
    val errorSummary: String? = null,
    val localCoverPath: String? = null,
    val localMp4Path: String? = null,
    /** True for jobs submitted by app v1.3.0+: tracked in background and auto-saved to the gallery. */
    val autoTrack: Boolean = false,
    /** content:// URI of the MP4 saved in the phone gallery (MediaStore). */
    val galleryUri: String? = null,
    val gallerySavedAtIso: String? = null,
    /** Epoch millis when the job was submitted (for timeouts). */
    val submittedAtMs: Long = 0L,
    val voiceStyle: String? = null,
    /** Post title written by the engine (config/meta/script). */
    val postTitle: String? = null,
    /** Hashtags separated by spaces. */
    val hashtagsText: String? = null,
    val configAssetId: Long? = null,
    val metaAssetId: Long? = null,
    /** Actual voice engine used, read from release meta.json or result.json. */
    val voiceEngine: String? = null,
    /** True once the release metadata was checked for voice_engine. */
    val voiceEngineChecked: Boolean = false,
    /** Actual visual style, read from release meta.json or result.json. */
    val visualStyle: String? = null,
    val visualStyleChecked: Boolean = false
) {
    val hashtags: List<String>
        get() = hashtagsText?.split(" ")?.filter { it.isNotBlank() && it != "\u200B" } ?: emptyList()

    /** Best title to show: engine title if known, otherwise the topic the user typed. */
    val displayTitle: String
        get() = postTitle?.takeIf { it.isNotBlank() } ?: title
}
