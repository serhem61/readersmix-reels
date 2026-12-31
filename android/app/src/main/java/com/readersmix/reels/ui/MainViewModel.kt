package com.readersmix.reels.ui

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.readersmix.reels.data.GitHubApiClient
import com.readersmix.reels.data.MediaExporter
import com.readersmix.reels.data.SecurePrefsStore
import com.readersmix.reels.model.AdvancedReelDraft
import com.readersmix.reels.model.DurationOption
import com.readersmix.reels.model.TopicGoalOption
import com.readersmix.reels.model.GitHubSettings
import com.readersmix.reels.model.JobStatus
import com.readersmix.reels.model.NewReelMode
import com.readersmix.reels.model.QuickReelDraft
import com.readersmix.reels.model.ReelConfigBuilder
import com.readersmix.reels.model.ReelJob
import com.readersmix.reels.model.SceneDraft
import com.readersmix.reels.model.TopicReelDraft
import com.readersmix.reels.model.postText
import com.readersmix.reels.work.ReelJobWorker
import android.net.Uri
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.File

class MainViewModel(app: Application) : AndroidViewModel(app) {

    private val store = SecurePrefsStore(app)
    private val api = GitHubApiClient()
    private val cacheDir = File(app.cacheDir, "reels").apply { mkdirs() }

    var selectedTab by mutableIntStateOf(0)
    var settings by mutableStateOf(store.loadSettings())
    var secureStorageError by mutableStateOf(store.secureStorageError)
        private set
    var jobs by mutableStateOf(store.loadJobs())

    var newReelMode by mutableStateOf(NewReelMode.TOPIC)
    var topicDraft by mutableStateOf(TopicReelDraft())
    var quickDraft by mutableStateOf(QuickReelDraft())
    var advancedDraft by mutableStateOf(AdvancedReelDraft())

    var validationErrors by mutableStateOf<List<String>>(emptyList())
    var isSubmitting by mutableStateOf(false)
    var isRefreshing by mutableStateOf(false)
    var isTestingConnection by mutableStateOf(false)
    var connectionResult by mutableStateOf<Pair<Boolean, String>?>(null)
    var snackbarMessage by mutableStateOf<String?>(null)
    var activeJobActionId by mutableStateOf<String?>(null)
    var playingVideoPath by mutableStateOf<String?>(null)
    var detailsJobId by mutableStateOf<String?>(null)
    /** Incremented when a reel is submitted so the UI can ask for notification permission. */
    var permissionPromptTick by mutableIntStateOf(0)

    private val jobsListener = android.content.SharedPreferences.OnSharedPreferenceChangeListener { _, key ->
        if (key == SecurePrefsStore.JOBS_KEY) {
            jobs = store.loadJobs().sortedByDescending { it.createdAtIso }
        }
    }

    init {
        restoreDefaults()
        if (!settings.isConfigured) {
            selectedTab = 2
        }
        store.jobsPrefsForListener().registerOnSharedPreferenceChangeListener(jobsListener)
        ReelJobWorker.resumePending(app, store)
        startPollingLoop()
    }

    override fun onCleared() {
        store.jobsPrefsForListener().unregisterOnSharedPreferenceChangeListener(jobsListener)
        super.onCleared()
    }

    /** Called from the notification tap: open the finished reel in the in-app player. */
    fun playJobById(jobId: String) {
        selectedTab = 1
        val job = store.findJob(jobId) ?: return
        playJobVideo(job)
    }

    private fun startPollingLoop() {
        viewModelScope.launch {
            while (true) {
                delay(10_000)
                val hasActive = jobs.any { it.status.isActive }
                if (settings.isConfigured && (hasActive || selectedTab == 1)) {
                    refreshJobs(silent = true)
                }
            }
        }
    }

    private fun ReelNotifications_ensure() {
        com.readersmix.reels.work.ReelNotifications.ensureChannels(getApplication())
    }

    private fun restoreDefaults() {
        val d = store.loadDefaults()
        val voice = d["voice"]?.takeIf { v -> com.readersmix.reels.model.ARABIC_VOICES.any { it.id == v } }
        val style = com.readersmix.reels.model.VoiceStyleOption.fromKey(d["style"])
        val music = com.readersmix.reels.model.MusicOption.fromKey(d["music"])
        val visualStyle = com.readersmix.reels.model.VisualStyle.fromKey(d["visual_style"])
        val duration = DurationOption.entries.firstOrNull { it.key == d["duration"] }
        val goal = TopicGoalOption.entries.firstOrNull { it.key == d["goal"] }
        topicDraft = topicDraft.copy(
            voiceId = voice ?: topicDraft.voiceId,
            voiceStyle = style,
            music = music,
            duration = duration ?: topicDraft.duration,
            goal = goal ?: topicDraft.goal,
            visualStyle = visualStyle
        )
        quickDraft = quickDraft.copy(voiceId = voice ?: quickDraft.voiceId, voiceStyle = style, music = music, visualStyle = visualStyle)
        advancedDraft = advancedDraft.copy(voiceId = voice ?: advancedDraft.voiceId, voiceStyle = style, music = music, visualStyle = visualStyle)
        newReelMode = NewReelMode.entries.firstOrNull { it.name == d["mode"] } ?: NewReelMode.TOPIC
    }

    private fun rememberDefaults() {
        val voice: String
        val style: String
        val music: String
        when (newReelMode) {
            NewReelMode.TOPIC -> { voice = topicDraft.voiceId; style = topicDraft.voiceStyle.key; music = topicDraft.music.key }
            NewReelMode.QUICK -> { voice = quickDraft.voiceId; style = quickDraft.voiceStyle.key; music = quickDraft.music.key }
            NewReelMode.ADVANCED -> { voice = advancedDraft.voiceId; style = advancedDraft.voiceStyle.key; music = advancedDraft.music.key }
        }
        val visualStyle = when (newReelMode) {
            NewReelMode.TOPIC -> topicDraft.visualStyle
            NewReelMode.QUICK -> quickDraft.visualStyle
            NewReelMode.ADVANCED -> advancedDraft.visualStyle
        }
        store.saveDefaults(
            mapOf(
                "visual_style" to visualStyle.key,
                "voice" to voice,
                "style" to style,
                "music" to music,
                "duration" to topicDraft.duration.key,
                "goal" to topicDraft.goal.key,
                "mode" to newReelMode.name
            )
        )
    }

    fun consumeSnackbar() {
        snackbarMessage = null
    }

    fun saveAndTestSettings(updated: GitHubSettings) {
        try {
            store.saveSettings(updated)
        } catch (_: Exception) {
            // Nothing was saved unencrypted. Keep the previously stored settings.
            settings = store.loadSettings()
            secureStorageError = com.readersmix.reels.data.SecureStorageException.MESSAGE
            isTestingConnection = false
            connectionResult = null
            return
        }
        secureStorageError = null
        settings = updated
        isTestingConnection = true
        connectionResult = null
        viewModelScope.launch {
            val res = api.testConnection(updated)
            isTestingConnection = false
            connectionResult = res.fold(
                onSuccess = { true to it },
                onFailure = { false to (it.message ?: "فشل الاتصال") }
            )
            if (res.isSuccess) {
                refreshJobs(silent = true)
            }
        }
    }

    fun submitReel() {
        if (!settings.isConfigured) {
            snackbarMessage = "أكمل إعدادات GitHub أولًا من تبويب الإعدادات."
            selectedTab = 2
            return
        }
        val errors = when (newReelMode) {
            NewReelMode.TOPIC -> ReelConfigBuilder.validateTopicDraft(topicDraft)
            NewReelMode.QUICK -> ReelConfigBuilder.validateQuickDraft(quickDraft)
            NewReelMode.ADVANCED -> ReelConfigBuilder.validateAdvancedDraft(advancedDraft)
        }
        validationErrors = errors
        if (errors.isNotEmpty()) return

        val jobId = ReelConfigBuilder.generateJobId()
        val usedVoiceStyle = when (newReelMode) {
            NewReelMode.TOPIC -> com.readersmix.reels.model.supportsVoiceStyle(topicDraft.voiceId)
            NewReelMode.QUICK -> com.readersmix.reels.model.supportsVoiceStyle(quickDraft.voiceId)
            NewReelMode.ADVANCED -> com.readersmix.reels.model.supportsVoiceStyle(advancedDraft.voiceId)
        }
        val usedStyle = when (newReelMode) {
            NewReelMode.TOPIC -> topicDraft.voiceStyle
            NewReelMode.QUICK -> quickDraft.voiceStyle
            NewReelMode.ADVANCED -> advancedDraft.voiceStyle
        }
        val title = when (newReelMode) {
            NewReelMode.TOPIC -> topicDraft.topic.trim()
            NewReelMode.QUICK -> quickDraft.title.trim()
            NewReelMode.ADVANCED -> advancedDraft.title.trim().ifEmpty { jobId }
        }

        isSubmitting = true
        viewModelScope.launch {
            val res = when (newReelMode) {
                NewReelMode.TOPIC -> api.dispatchTopicRender(
                    settings = settings,
                    jobId = jobId,
                    topic = topicDraft.topic.trim(),
                    goal = topicDraft.goal.key,
                    duration = topicDraft.duration.key,
                    voiceId = topicDraft.voiceId,
                    music = topicDraft.music.key,
                    voiceStyle = if (com.readersmix.reels.model.supportsVoiceStyle(topicDraft.voiceId)) topicDraft.voiceStyle.key else null,
                    visualStyle = topicDraft.visualStyle
                )
                NewReelMode.QUICK -> api.dispatchRender(
                    settings,
                    jobId,
                    ReelConfigBuilder.buildQuickConfigJson(jobId, quickDraft)
                )
                NewReelMode.ADVANCED -> api.dispatchRender(
                    settings,
                    jobId,
                    ReelConfigBuilder.buildAdvancedConfigJson(jobId, advancedDraft)
                )
            }
            isSubmitting = false
            res.fold(
                onSuccess = {
                    val newJob = ReelJob(
                        jobId = jobId,
                        title = title,
                        createdAtIso = ReelConfigBuilder.nowIso(),
                        status = JobStatus.QUEUED,
                        autoTrack = true,
                        submittedAtMs = System.currentTimeMillis(),
                        voiceStyle = if (usedVoiceStyle) usedStyle.key else null
                    )
                    jobs = store.updateJobs { list -> listOf(newJob) + list.filter { it.jobId != jobId } }
                    ReelNotifications_ensure()
                    ReelJobWorker.enqueue(getApplication(), jobId)
                    permissionPromptTick++
                    snackbarMessage = "تم الإرسال (في الطابور). سيُتابع التطبيق الصنع حتى لو خرجت منه، ويحفظ الفيديو في المعرض تلقائيًا عند جاهزيته."
                    selectedTab = 1
                    rememberDefaults()
                    // Clear the topic so the next reel starts fresh; choices stay remembered.
                    topicDraft = topicDraft.copy(topic = "")
                },
                onFailure = { err ->
                    snackbarMessage = err.message ?: "تعذر إرسال الطلب إلى GitHub."
                }
            )
        }
    }

    fun refreshJobs(silent: Boolean = false) {
        if (!settings.isConfigured) return
        if (!silent) isRefreshing = true
        viewModelScope.launch {
            val runsRes = api.listRenderRuns(settings)
            runsRes.onSuccess { runs ->
                val runByJob = mutableMapOf<String, com.readersmix.reels.data.WorkflowRunInfo>()
                for (run in runs) {
                    val match = Regex("rm-\\d{8}-\\d{6}-[a-z0-9]{4}").find(run.displayTitle)
                    val jid = match?.value ?: continue
                    if (jid !in runByJob) runByJob[jid] = run
                }
                val merged = store.updateJobs { current ->
                    val currentById = current.associateBy { it.jobId }.toMutableMap()
                    for ((jid, run) in runByJob) {
                        val existing = currentById[jid]
                        val runStatus = run.toJobStatus()
                        if (existing == null) {
                            currentById[jid] = ReelJob(
                                jobId = jid,
                                title = jid,
                                createdAtIso = run.createdAt,
                                status = runStatus,
                                runId = run.runId,
                                htmlUrl = run.htmlUrl
                            )
                        } else if (existing.autoTrack && existing.status.isActive) {
                            // The background worker owns the state of active auto-tracked jobs.
                            currentById[jid] = existing.copy(runId = run.runId, htmlUrl = run.htmlUrl)
                        } else if (existing.autoTrack && existing.status == JobStatus.DONE) {
                            currentById[jid] = existing.copy(runId = run.runId, htmlUrl = run.htmlUrl)
                        } else if (existing.autoTrack && existing.status == JobStatus.FAILED) {
                            currentById[jid] = existing.copy(runId = existing.runId ?: run.runId, htmlUrl = existing.htmlUrl ?: run.htmlUrl)
                        } else {
                            currentById[jid] = existing.copy(
                                status = runStatus,
                                runId = run.runId,
                                htmlUrl = run.htmlUrl
                            )
                        }
                    }
                    currentById.values.sortedByDescending { it.createdAtIso }
                }

                val enriched = merged.map { job ->
                    when {
                        job.autoTrack && job.status.isActive -> job
                        job.status == JobStatus.DONE && com.readersmix.reels.data.JobEnricher.needsEnrichment(job) -> enrichDoneJob(job)
                        job.status == JobStatus.FAILED && job.errorSummary == null && job.runId != null -> {
                            val errSummary = api.fetchFailureSummary(settings, job.runId)
                            job.copy(errorSummary = errSummary)
                        }
                        else -> job
                    }
                }
                // Write back enrichment without clobbering worker updates made meanwhile.
                val enrichedById = enriched.associateBy { it.jobId }
                jobs = store.updateJobs { latest ->
                    latest.map { cur ->
                        val e = enrichedById[cur.jobId]
                        if (e != null && e !== cur && !(cur.autoTrack && cur.status.isActive)) {
                            cur.copy(
                                mp4AssetId = cur.mp4AssetId ?: e.mp4AssetId,
                                coverAssetId = cur.coverAssetId ?: e.coverAssetId,
                                captionAssetId = cur.captionAssetId ?: e.captionAssetId,
                                captionText = cur.captionText ?: e.captionText,
                                scriptAssetId = cur.scriptAssetId ?: e.scriptAssetId,
                                scriptText = cur.scriptText ?: e.scriptText,
                                localCoverPath = cur.localCoverPath ?: e.localCoverPath,
                                errorSummary = cur.errorSummary ?: e.errorSummary,
                                title = if (cur.title == cur.jobId) e.title else cur.title,
                                postTitle = cur.postTitle ?: e.postTitle,
                                hashtagsText = cur.hashtagsText ?: e.hashtagsText,
                                configAssetId = cur.configAssetId ?: e.configAssetId,
                                metaAssetId = cur.metaAssetId ?: e.metaAssetId,
                                voiceEngine = com.readersmix.reels.model.VoiceBadge.merge(cur, e),
                                voiceEngineChecked = cur.voiceEngineChecked || e.voiceEngineChecked,
                                visualStyle = cur.visualStyle ?: e.visualStyle,
                                visualStyleChecked = cur.visualStyleChecked || e.visualStyleChecked
                            )
                        } else cur
                    }.sortedByDescending { it.createdAtIso }
                }
            }.onFailure { err ->
                if (!silent) snackbarMessage = err.message ?: "تعذر تحديث قائمة المشاريع."
            }
            isRefreshing = false
        }
    }

    private suspend fun enrichDoneJob(job: ReelJob): ReelJob =
        com.readersmix.reels.data.JobEnricher.enrich(api, settings, job, cacheDir)

    private suspend fun ensureLocalMp4(job: ReelJob): Result<File> {
        if (MediaExporter.galleryItemExists(getApplication(), job.galleryUri) && job.galleryUri!!.startsWith("content:")) {
            // Copy from the gallery into cache so the in-app player (file path) can play it.
            val dest = File(cacheDir, job.jobId + ".mp4")
            val ok = runCatching {
                getApplication<Application>().contentResolver.openInputStream(Uri.parse(job.galleryUri))!!.use { inp ->
                    dest.outputStream().use { inp.copyTo(it) }
                }
                dest.length() > 10_000
            }.getOrDefault(false)
            if (ok) {
                jobs = store.updateJobs { list -> list.map { if (it.jobId == job.jobId) it.copy(localMp4Path = dest.absolutePath) else it } }
                return Result.success(dest)
            }
        }
        val existing = job.localMp4Path?.let { File(it) }
        if (existing != null && existing.exists() && existing.length() > 10_000) {
            return Result.success(existing)
        }
        val assetId = job.mp4AssetId ?: api.getReleaseAssets(settings, job.jobId).getOrNull()?.mp4AssetId
            ?: return Result.failure(RuntimeException("لم يُعثر على ملف الفيديو في الإصدار بعد."))
        val dest = File(cacheDir, "${job.jobId}.mp4")
        return api.downloadAssetToFile(settings, assetId, dest).onSuccess { f ->
            jobs = store.updateJobs { list -> list.map { if (it.jobId == job.jobId) it.copy(mp4AssetId = assetId, localMp4Path = f.absolutePath) else it } }
        }
    }

    fun playJobVideo(job: ReelJob) {
        activeJobActionId = job.jobId
        viewModelScope.launch {
            ensureLocalMp4(job).fold(
                onSuccess = { playingVideoPath = it.absolutePath },
                onFailure = { snackbarMessage = it.message ?: "تعذر تحميل الفيديو للتشغيل." }
            )
            activeJobActionId = null
        }
    }

    fun downloadJobToGallery(job: ReelJob) {
        activeJobActionId = job.jobId
        viewModelScope.launch {
            ensureLocalMp4(job).fold(
                onSuccess = { mp4 ->
                    val savedUri = MediaExporter.saveVideoToGalleryUri(getApplication(), mp4, job.jobId + ".mp4")
                    if (savedUri.isSuccess) {
                        jobs = store.updateJobs { list -> list.map { if (it.jobId == job.jobId) it.copy(galleryUri = savedUri.getOrThrow().uri.toString(), gallerySavedAtIso = ReelConfigBuilder.nowIso()) else it } }
                    }
                    val saved = savedUri.map { it.message }
                    snackbarMessage = saved.fold(
                        onSuccess = { it },
                        onFailure = { it.message ?: "فشل حفظ الفيديو." }
                    )
                },
                onFailure = { snackbarMessage = it.message ?: "تعذر تنزيل الفيديو." }
            )
            activeJobActionId = null
        }
    }

    fun shareJobVideo(job: ReelJob) {
        activeJobActionId = job.jobId
        viewModelScope.launch {
            ensureLocalMp4(job).fold(
                onSuccess = { mp4 ->
                    MediaExporter.shareVideo(getApplication(), mp4, job.postText().fullText().ifBlank { job.captionText })
                },
                onFailure = { snackbarMessage = it.message ?: "تعذر تجهيز الفيديو للمشاركة." }
            )
            activeJobActionId = null
        }
    }

    fun copyCaption(job: ReelJob) {
        val text = job.captionText
        if (text.isNullOrBlank()) {
            snackbarMessage = "لا يوجد وصف متاح لهذا الريلز."
            return
        }
        MediaExporter.copyToClipboard(getApplication(), "Readers Mix Caption", text)
        snackbarMessage = "تم نسخ الوصف إلى الحافظة!"
    }

    fun copyText(label: String, text: String) {
        if (text.isBlank()) {
            snackbarMessage = "لا يوجد نص للنسخ."
            return
        }
        MediaExporter.copyToClipboard(getApplication(), label, text)
        snackbarMessage = "تم نسخ " + label + " ✅"
    }

    fun copyScript(job: ReelJob) {
        val text = job.scriptText
        if (text.isNullOrBlank()) {
            snackbarMessage = "لا يوجد سيناريو محفوظ لهذا الريلز."
            return
        }
        MediaExporter.copyToClipboard(getApplication(), "Readers Mix Script", text)
        snackbarMessage = "تم نسخ السيناريو إلى الحافظة!"
    }

    fun addScene() {
        val cur = advancedDraft.scenes
        advancedDraft = advancedDraft.copy(
            scenes = cur + SceneDraft(badge = "المشهد 0${cur.size + 1}")
        )
    }

    fun updateScene(index: Int, updated: SceneDraft) {
        val list = advancedDraft.scenes.toMutableList()
        if (index in list.indices) {
            list[index] = updated
            advancedDraft = advancedDraft.copy(scenes = list)
        }
    }

    fun removeScene(index: Int) {
        val list = advancedDraft.scenes.toMutableList()
        if (list.size > 2 && index in list.indices) {
            list.removeAt(index)
            advancedDraft = advancedDraft.copy(scenes = list)
        }
    }
}
