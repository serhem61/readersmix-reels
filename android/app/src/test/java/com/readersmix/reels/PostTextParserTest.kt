package com.readersmix.reels

import com.readersmix.reels.model.PostTextParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PostTextParserTest {
    private val caption = "3 عادات يومية تصنع فرقًا 💚\n" +
        "ثلاث عادات يومية بسيطة تصنع فرقًا كبيرًا في حياتك مع الاستمرار.\n" +
        "أي عادة ستبدأ بها اليوم؟ 👇\n" +
        "🌐 readersmix.com | @readersmix\n" +
        "\n" +
        "#تطوير_الذات #عادات_يومية #ريدرز_ميكس #ReadersMix\n"

    @Test fun parsesCaptionAndConfig() {
        val cfg = """{"title":"3 عادات يومية تصنع فرقًا","hashtags":["#تطوير_الذات","#عادات_يومية","#ريدرز_ميكس","#ReadersMix"]}"""
        val p = PostTextParser.parse(caption, cfg, null, null, "fallback")
        assertEquals("3 عادات يومية تصنع فرقًا", p.title)
        assertEquals(listOf("#تطوير_الذات", "#عادات_يومية", "#ريدرز_ميكس", "#ReadersMix"), p.hashtags)
        assertTrue(p.caption.startsWith("ثلاث عادات"))
        assertTrue(!p.caption.contains("#تطوير_الذات"))
        val full = p.fullText()
        assertTrue(full.startsWith("3 عادات يومية تصنع فرقًا\n\n"))
        assertTrue(full.endsWith("#ريدرز_ميكس #ReadersMix"))
    }

    @Test fun fallsBackToCaptionAndScript() {
        val script = "العنوان: عنوان من السيناريو\n\n── المشهد 1 ──\n"
        val p = PostTextParser.parse(caption, null, null, script, "fallback")
        assertEquals("عنوان من السيناريو", p.title)
        assertEquals(4, p.hashtags.size)
    }

    @Test fun metaJsonUsedWhenNoCaptionAsset() {
        val meta = """{"title":"عنوان ميتا","caption":"عنوان ميتا 💚\nنص الوصف\n\n#وسم1 #وسم2"}"""
        val p = PostTextParser.parse(null, null, meta, null, "fallback")
        assertEquals("عنوان ميتا", p.title)
        assertEquals(listOf("#وسم1", "#وسم2"), p.hashtags)
        assertEquals("نص الوصف", p.caption)
    }

    @Test fun nothingKnown_usesFallbackTitle() {
        val p = PostTextParser.parse(null, null, null, null, "موضوع المستخدم")
        assertEquals("موضوع المستخدم", p.title)
        assertTrue(p.hashtags.isEmpty())
    }

    private val pack = "TITLE:\nلماذا تنسى ما تقرأه بعد أيام؟\n\nCAPTION:\nهل خرجت من كتاب ولم تتذكر منه إلا القليل؟\n\nالقراءة السلبية تجعل الأفكار تمرّ سريعًا.\n\nما الكتاب الذي تتمنى ألا تنسى أفكاره؟\n\nHASHTAGS:\n#القراءة #الكتب #تلخيص_الكتب #عادات_القراءة #تطوير_الذات #ثقافة #ReadersMix\n"

    @Test fun parsesPublishingPackOverConfigTitle() {
        val cfg = """{"title":"موضوع المستخدم","hashtags":["#قديم"]} """
        val p = PostTextParser.parse(pack, cfg, null, null, "fallback")
        assertTrue(p.isPack)
        assertEquals("لماذا تنسى ما تقرأه بعد أيام؟", p.title)
        assertTrue(p.caption.startsWith("هل خرجت من كتاب"))
        assertTrue(!p.caption.contains("TITLE"))
        assertEquals(7, p.hashtags.size)
        assertEquals("#ReadersMix", p.hashtags.last())
        assertEquals(pack.trim(), p.copyAllText())
    }

    @Test fun oldFormatIsNotTreatedAsPack() {
        val p = PostTextParser.parse(caption, null, null, null, "fallback")
        assertTrue(!p.isPack)
        assertEquals(p.fullText(), p.copyAllText())
    }

    @Test fun packFromMetaCaptionWhenNoCaptionAsset() {
        val meta = org.json.JSONObject().put("title", "موضوع").put("caption", pack).toString()
        val p = PostTextParser.parse(null, null, meta, null, "fallback")
        assertTrue(p.isPack)
        assertEquals("لماذا تنسى ما تقرأه بعد أيام؟", p.title)
    }
}
