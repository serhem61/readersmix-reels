package com.readersmix.reels

import com.readersmix.reels.model.AdvancedReelDraft
import com.readersmix.reels.model.MusicOption
import com.readersmix.reels.model.QuickReelDraft
import com.readersmix.reels.model.TopicReelDraft
import com.readersmix.reels.model.ReelConfigBuilder
import com.readersmix.reels.model.SceneDraft
import com.readersmix.reels.model.SceneType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class ReelConfigBuilderTest {

    @Test
    fun quickMode_validationRejectsMissingFields() {
        val errs = ReelConfigBuilder.validateQuickDraft(
            QuickReelDraft(title = "أ", points = listOf("نقطة واحدة", "", ""))
        )
        assertEquals(2, errs.size)
    }

    @Test
    fun quickMode_generatesValidProConfigAndWritesSample() {
        val draft = QuickReelDraft(
            title = "3 عادات صباحية تصنع فرقًا في يومك",
            badge = "تطوير الذات",
            points = listOf(
                "اشرب كوب ماء فور الاستيقاظ",
                "اقرأ 10 دقائق قبل فتح الهاتف",
                "حدد أهم مهمة واحدة لليوم"
            ),
            ctaQuestion = "أي عادة ستبدأ بها غدًا؟",
            voiceId = "ar-SA-HamedNeural",
            music = MusicOption.CINEMATIC
        )
        assertTrue(ReelConfigBuilder.validateQuickDraft(draft).isEmpty())

        val json = ReelConfigBuilder.buildQuickConfigJson("rm-test-quick", draft)
        assertEquals("rm-test-quick", json.getString("name"))
        assertEquals("pro", json.getString("template"))
        assertEquals("cinematic", json.getString("music"))
        assertEquals(30, json.getInt("fps"))
        assertEquals("ar-SA-HamedNeural", json.getJSONObject("voice_tts").getString("voice"))

        val scenes = json.getJSONArray("scenes")
        // hook + 3 points + checklist + cta = 6 scenes
        assertEquals(6, scenes.length())
        assertEquals("hook", scenes.getJSONObject(0).getString("type"))
        assertEquals("checklist", scenes.getJSONObject(4).getString("type"))
        assertEquals("cta", scenes.getJSONObject(5).getString("type"))

        File("/tmp/rm-test-quick.json").writeText(json.toString(2), Charsets.UTF_8)
    }

    @Test
    fun advancedMode_allEightSceneTypesValidAndWritesSample() {
        val draft = AdvancedReelDraft(
            title = "كيف تتذكر ما تقرأه بسهولة",
            summary = "خطوات عملية لتثبيت المعلومات من الكتب.",
            question = "ما آخر كتاب قرأته؟",
            voiceId = "ar-DZ-IsmaelNeural",
            music = MusicOption.UPBEAT,
            scenes = listOf(
                SceneDraft(type = SceneType.HOOK, badge = "القراءة الذكية", title = "لماذا تنسى ما تقرأه سريعًا؟", subtitle = "والحل في 3 خطوات", imageQuery = "reading book"),
                SceneDraft(type = SceneType.COMPARE, badge = "المقارنة", bad = "القراءة السريعة دون توقف", good = "التلخيص بعد كل فصل", imageQuery = "notebook desk"),
                SceneDraft(type = SceneType.IMAGE, badge = "الخطوة 01", title = "توقّف ولخّص الفكرة الرئيسية", imageQuery = "library study"),
                SceneDraft(type = SceneType.STAT, badge = "الخطوة 02", statValue = "3", statSuffix = "×", title = "دوّن 3 نقاط عملية فقط", imageQuery = "pen paper"),
                SceneDraft(type = SceneType.ICON, badge = "الخطوة 03", iconEmoji = "🗣️", title = "اشرح الفكرة لصديق بكلماتك"),
                SceneDraft(type = SceneType.CHECKLIST, badge = "الخلاصة", title = "ثلاثية التذكّر", checklistItemsText = "لخّص كل فصل\nاشرح الفكرة\nطبّق نقطة واحدة"),
                SceneDraft(type = SceneType.QUOTE, badge = "حكمة", title = "المعرفة التي لا تُطبّق تُنسى سريعًا", author = "Readers Mix"),
                SceneDraft(type = SceneType.CTA, title = "احفظ الريلز للعودة إليه لاحقًا", ctaText = "تابعنا للمزيد 💚")
            )
        )
        assertTrue(ReelConfigBuilder.validateAdvancedDraft(draft).isEmpty())

        val json = ReelConfigBuilder.buildAdvancedConfigJson("rm-test-advanced", draft)
        assertEquals("pro", json.getString("template"))
        assertEquals("upbeat", json.getString("music"))
        assertEquals("ar-DZ-IsmaelNeural", json.getJSONObject("voice_tts").getString("voice"))
        assertEquals(8, json.getJSONArray("scenes").length())

        File("/tmp/rm-test-advanced.json").writeText(json.toString(2), Charsets.UTF_8)
    }

    @Test
    fun advancedMode_validationCatchesInvalidCompareAndChecklist() {
        val draft = AdvancedReelDraft(
            scenes = listOf(
                SceneDraft(type = SceneType.COMPARE, bad = "", good = "جيد"),
                SceneDraft(type = SceneType.CHECKLIST, title = "قائمة", checklistItemsText = "   ")
            )
        )
        val errs = ReelConfigBuilder.validateAdvancedDraft(draft)
        assertEquals(2, errs.size)
    }

    @Test
    fun topicDraftValidationRejectsBlankAndShort() {
        assertTrue(ReelConfigBuilder.validateTopicDraft(TopicReelDraft(topic = "")).isNotEmpty())
        assertTrue(ReelConfigBuilder.validateTopicDraft(TopicReelDraft(topic = "اب")).isNotEmpty())
        assertTrue(ReelConfigBuilder.validateTopicDraft(TopicReelDraft(topic = "لماذا ننسى ما نقرأه؟")).isEmpty())
    }

    @Test
    fun cloneVoice_acceptedByValidationAndEncodedAsString() {
        val topicDraft = TopicReelDraft(topic = "لماذا ننسى ما نقرأه؟", voiceId = "clone")
        assertTrue(ReelConfigBuilder.validateTopicDraft(topicDraft).isEmpty())

        val quickDraft = QuickReelDraft(
            title = "3 عادات للقراءة",
            points = listOf("اقرأ 10 دقائق", "لخّص الفكرة", "طبّق خطوة"),
            voiceId = "clone"
        )
        assertTrue(ReelConfigBuilder.validateQuickDraft(quickDraft).isEmpty())
        val quickJson = ReelConfigBuilder.buildQuickConfigJson("rm-test-clone-q", quickDraft)
        assertEquals("clone", quickJson.getString("voice_tts"))

        val advDraft = AdvancedReelDraft(
            title = "تجربة الصوت المستنسخ",
            voiceId = "clone",
            scenes = listOf(
                SceneDraft(type = SceneType.HOOK, title = "هل تسمع صوتي؟"),
                SceneDraft(type = SceneType.CTA, title = "تابعنا للمزيد")
            )
        )
        assertTrue(ReelConfigBuilder.validateAdvancedDraft(advDraft).isEmpty())
        val advJson = ReelConfigBuilder.buildAdvancedConfigJson("rm-test-clone-a", advDraft)
        assertEquals("clone", advJson.getString("voice_tts"))
    }
}
