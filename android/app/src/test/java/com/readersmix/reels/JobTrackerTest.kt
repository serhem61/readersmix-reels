package com.readersmix.reels

import com.readersmix.reels.model.JobStatus
import com.readersmix.reels.model.JobTracker
import com.readersmix.reels.model.QuickReelDraft
import com.readersmix.reels.model.AdvancedReelDraft
import com.readersmix.reels.model.ReelConfigBuilder
import com.readersmix.reels.model.RunSnapshot
import com.readersmix.reels.model.TrackDecision
import com.readersmix.reels.model.VoiceStyleOption
import com.readersmix.reels.model.VoiceStylePayload
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class JobTrackerTest {
    private val jid = "rm-20261230-120000-ab12"
    private fun run(status: String, conclusion: String? = null) =
        RunSnapshot(42L, "Reel $jid", status, conclusion, "https://github.com/x/y/actions/runs/42")

    @Test fun queuedRun_isQueued() {
        assertEquals(TrackDecision.Wait(JobStatus.QUEUED), JobTracker.decide(run("queued"), false, 1000))
        assertEquals(TrackDecision.Wait(JobStatus.QUEUED), JobTracker.decide(run("waiting"), false, 1000))
    }

    @Test fun inProgress_isRendering() {
        assertEquals(TrackDecision.Wait(JobStatus.IN_PROGRESS), JobTracker.decide(run("in_progress"), false, 60_000))
    }

    @Test fun noRunYet_isQueued_thenFailsAfterGrace() {
        assertEquals(TrackDecision.Wait(JobStatus.QUEUED), JobTracker.decide(null, false, 30_000))
        assertTrue(JobTracker.decide(null, false, JobTracker.RUN_APPEAR_GRACE_MS + 1) is TrackDecision.Fail)
    }

    @Test fun successWithoutRelease_waitsDownloading_thenFailsAfterGrace() {
        assertEquals(TrackDecision.Wait(JobStatus.DOWNLOADING), JobTracker.decide(run("completed", "success"), false, 1000, 1000))
        assertTrue(JobTracker.decide(run("completed", "success"), false, 1000, JobTracker.RELEASE_GRACE_MS + 1) is TrackDecision.Fail)
    }

    @Test fun releaseReady_downloads_evenIfRunUnknown() {
        assertEquals(TrackDecision.Download, JobTracker.decide(null, true, 1000))
        assertEquals(TrackDecision.Download, JobTracker.decide(run("in_progress"), true, 1000))
    }

    @Test fun failedOrCancelled_fails() {
        val f = JobTracker.decide(run("completed", "failure"), false, 1000)
        assertTrue(f is TrackDecision.Fail)
        val c = JobTracker.decide(run("completed", "cancelled"), false, 1000)
        assertTrue(c is TrackDecision.Fail && c.message.contains("إلغاء"))
    }

    @Test fun releaseWinsOverFailedRun() {
        // e.g. a re-run failed but an earlier release exists
        assertEquals(TrackDecision.Download, JobTracker.decide(run("completed", "failure"), true, 1000))
    }

    @Test fun overallTimeout() {
        assertTrue(JobTracker.decide(run("in_progress"), false, JobTracker.MAX_TRACK_MS + 1) is TrackDecision.Fail)
    }

    @Test fun findsRunByTitle() {
        val runs = listOf(
            RunSnapshot(1, "Reel rm-20261230-110000-zzzz", "completed", "success", ""),
            run("queued")
        )
        assertEquals(42L, JobTracker.findRun(runs, jid)?.runId)
        assertEquals(null, JobTracker.findRun(runs, "rm-20261230-000000-none"))
    }

    @Test fun transientClassification() {
        assertTrue(JobTracker.isTransientHttp(503))
        assertTrue(JobTracker.isTransientHttp(429))
        assertTrue(JobTracker.isAuthHttp(401))
    }

    @Test fun statusLabelsArabic() {
        assertEquals("في الطابور", JobStatus.QUEUED.arLabel)
        assertEquals("جاري الصنع", JobStatus.IN_PROGRESS.arLabel)
        assertEquals("جاري التنزيل", JobStatus.DOWNLOADING.arLabel)
        assertEquals("تم", JobStatus.DONE.arLabel)
        assertTrue(JobStatus.DOWNLOADING.isActive)
    }
}

class VoiceStyleTest {
    @Test fun quickConfig_carriesVoiceStyleForClone() {
        val json = ReelConfigBuilder.buildQuickConfigJson(
            "rm-test",
            QuickReelDraft(title = "عنوان تجريبي", points = listOf("أولى", "ثانية", "ثالثة"), voiceId = "clone", voiceStyle = VoiceStyleOption.CALM)
        )
        assertEquals("clone", json.getString("voice_tts"))
        assertEquals("calm", json.getString("voice_style"))
    }

    @Test fun advancedConfig_defaultExcited() {
        val d = AdvancedReelDraft(voiceId = "clone")
        val json = ReelConfigBuilder.buildAdvancedConfigJson("rm-test", d)
        assertEquals("excited", json.getString("voice_style"))
    }

    @Test fun nonClone_hasNoVoiceStyle() {
        val json = ReelConfigBuilder.buildQuickConfigJson(
            "rm-test",
            QuickReelDraft(title = "عنوان تجريبي", points = listOf("أولى", "ثانية", "ثالثة"), voiceId = "ar-SA-HamedNeural")
        )
        assertTrue(!json.has("voice_style"))
    }

    @Test fun topicPayloadJson() {
        assertEquals("neutral", JSONObject(VoiceStylePayload.topicStyleJson(VoiceStyleOption.NEUTRAL)).getString("voice_style"))
        assertEquals(VoiceStyleOption.EXCITED, VoiceStyleOption.fromKey("bogus"))
    }
}
