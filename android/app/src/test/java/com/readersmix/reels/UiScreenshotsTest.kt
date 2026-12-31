package com.readersmix.reels

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import app.cash.paparazzi.DeviceConfig
import app.cash.paparazzi.Paparazzi
import com.readersmix.reels.model.AdvancedReelDraft
import com.readersmix.reels.model.DurationOption
import com.readersmix.reels.model.GitHubSettings
import com.readersmix.reels.model.JobStatus
import com.readersmix.reels.model.MusicOption
import com.readersmix.reels.model.NewReelMode
import com.readersmix.reels.model.QuickReelDraft
import com.readersmix.reels.model.ReelJob
import com.readersmix.reels.model.TopicGoalOption
import com.readersmix.reels.model.TopicReelDraft
import com.readersmix.reels.ui.BgDark
import com.readersmix.reels.ui.BgDeepGreen
import com.readersmix.reels.ui.JobsScreen
import com.readersmix.reels.ui.NewReelScreen
import com.readersmix.reels.ui.ReadersMixTheme
import com.readersmix.reels.ui.SettingsScreen
import org.junit.Rule
import org.junit.Test

class UiScreenshotsTest {

    @get:Rule
    val paparazzi = Paparazzi(
        deviceConfig = DeviceConfig.PIXEL_6
    )

    @Test
    fun screen1_newReelTopic() {
        paparazzi.snapshot("new_reel_topic") {
            ReadersMixTheme {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(Brush.verticalGradient(listOf(BgDeepGreen, BgDark)))
                ) {
                    BrandTopBar()
                    Box(modifier = Modifier.weight(1f)) {
                        NewReelScreen(
                            mode = NewReelMode.TOPIC,
                            onModeChange = {},
                            topicDraft = TopicReelDraft(
                                topic = "لماذا ننسى ما نقرأه وكيف نتذكره؟",
                                goal = TopicGoalOption.AUTO,
                                duration = DurationOption.MEDIUM,
                                voiceId = "clone",
                                music = MusicOption.CINEMATIC
                            ),
                            onTopicChange = {},
                            quickDraft = QuickReelDraft(),
                            onQuickChange = {},
                            advancedDraft = AdvancedReelDraft(),
                            onAdvancedChange = {},
                            onAddScene = {},
                            onUpdateScene = { _, _ -> },
                            onRemoveScene = {},
                            validationErrors = emptyList(),
                            isSubmitting = false,
                            onSubmit = {}
                        )
                    }
                }
            }
        }
    }

    @Test
    fun screen2_jobsList() {
        val sampleJobs = listOf(
            ReelJob(
                jobId = "rm-20261230-001000-a1b2",
                title = "لماذا ننسى ما نقرأه وكيف نتذكره؟",
                createdAtIso = "2026-12-30T00:10:00Z",
                status = JobStatus.DONE,
                mp4AssetId = 1001L,
                captionText = "كيف تتذكر ما تقرأه بفعالية 💚\n🌐 readersmix.com | @readersmix\n#القراءة #ReadersMix",
                scriptText = "العنوان: لماذا ننسى ما نقرأه وكيف نتذكره؟\nالهدف/الأسلوب: شرح وتعليم (كيف)\n── المشهد 1: الافتتاحية (Hook) ──\nعلى الشاشة: لماذا ننسى ما نقرأه؟\nالتعليق الصوتي: هل تنهي كتابًا كاملًا ثم تنسى أفكاره بعد أسبوع؟"
            ),
            ReelJob(
                jobId = "rm-20261230-001500-c3d4",
                title = "خرافة تعدد المهام",
                createdAtIso = "2026-12-30T00:15:00Z",
                status = JobStatus.IN_PROGRESS
            )
        )
        paparazzi.snapshot("jobs_list") {
            ReadersMixTheme {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(Brush.verticalGradient(listOf(BgDeepGreen, BgDark)))
                ) {
                    BrandTopBar()
                    Box(modifier = Modifier.weight(1f)) {
                        JobsScreen(
                            jobs = sampleJobs,
                            isRefreshing = false,
                            activeJobActionId = null,
                            playingVideoPath = null,
                            onRefresh = {},
                            onPlay = {},
                            onDownload = {},
                            onShare = {},
                            onCopyCaption = {},
                            onCopyScript = {},
                            onClosePlayer = {}
                        )
                    }
                }
            }
        }
    }

    @Test
    fun screen3_settings() {
        paparazzi.snapshot("settings_screen") {
            ReadersMixTheme {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(Brush.verticalGradient(listOf(BgDeepGreen, BgDark)))
                ) {
                    BrandTopBar()
                    Box(modifier = Modifier.weight(1f)) {
                        SettingsScreen(
                            settings = GitHubSettings(
                                username = "readersmix",
                                repo = "readersmix-reels",
                                branch = "main",
                                token = "github_pat_example_token_hidden"
                            ),
                            isTesting = false,
                            connectionResult = true to "تم الاتصال بنجاح! المستودع ومحرك GitHub Actions جاهزان.",
                            onSaveAndTest = {}
                        )
                    }
                }
            }
        }
    }
}
