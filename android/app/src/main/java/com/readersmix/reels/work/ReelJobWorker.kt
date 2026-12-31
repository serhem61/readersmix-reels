package com.readersmix.reels.work

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.readersmix.reels.data.GitHubApiClient
import com.readersmix.reels.data.GitHubHttpException
import com.readersmix.reels.data.MediaExporter
import com.readersmix.reels.data.SecurePrefsStore
import com.readersmix.reels.data.JobEnricher
import com.readersmix.reels.model.JobStatus
import com.readersmix.reels.model.JobTracker
import com.readersmix.reels.model.ReelConfigBuilder
import com.readersmix.reels.model.ReelJob
import com.readersmix.reels.model.RunSnapshot
import com.readersmix.reels.model.TrackDecision
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import java.io.File
import java.util.concurrent.TimeUnit

/**
 * Tracks one submitted reel in the background: polls the workflow run / release job-{job_id}
 * every ~18 s, then downloads the MP4 and saves it to the gallery automatically.
 * Runs as a long-running foreground worker so it keeps going when the user leaves the app.
 */
class ReelJobWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {

    private val store = SecurePrefsStore(appContext)
    private val api = GitHubApiClient()
    private val cacheDir = File(appContext.cacheDir, "reels").apply { mkdirs() }

    override suspend fun getForegroundInfo() =
        ReelNotifications.foregroundInfo(applicationContext, currentJob() ?: placeholderJob())

    private fun placeholderJob() = ReelJob(
        jobId = inputData.getString(KEY_JOB_ID) ?: "reel",
        title = "Readers Mix",
        createdAtIso = ""
    )

    private fun currentJob(): ReelJob? = inputData.getString(KEY_JOB_ID)?.let { store.findJob(it) }

    override suspend fun doWork(): Result {
        val jobId = inputData.getString(KEY_JOB_ID) ?: return Result.failure()
        var job = store.findJob(jobId) ?: return Result.success()
        if (!job.status.isActive) return Result.success()

        try {
            setForeground(ReelNotifications.foregroundInfo(applicationContext, job))
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            // Foreground start refused (rare); keep working as a normal background job.
        }

        var succeededSinceMs: Long? = null
        var consecutiveAuthErrors = 0
        var consecutiveNetErrors = 0

        while (true) {
            job = store.findJob(jobId) ?: return Result.success()
            if (!job.status.isActive) {
                ReelNotifications.cancelProgress(applicationContext, jobId)
                return Result.success()
            }
            val settings = store.loadSettings()
            if (!settings.isConfigured) {
                return finish(jobId, TrackDecision.Fail("إعدادات GitHub غير مكتملة."))
            }

            val now = System.currentTimeMillis()
            val startedMs = if (job.submittedAtMs > 0) job.submittedAtMs else now
            val elapsed = now - startedMs

            // 1. Run state
            var run: RunSnapshot? = null
            var netError: Throwable? = null
            if (job.runId != null) {
                api.getRun(settings, job.runId!!).fold(
                    onSuccess = { r -> if (r != null) run = RunSnapshot.from(r) },
                    onFailure = { netError = it }
                )
            }
            if (run == null && netError == null) {
                api.listDispatchRuns(settings).fold(
                    onSuccess = { runs ->
                        run = JobTracker.findRun(runs.map { RunSnapshot.from(it) }, jobId, job.runId)
                    },
                    onFailure = { netError = it }
                )
            }
            run?.let { r ->
                store.updateJob(jobId) { it.copy(runId = r.runId, htmlUrl = r.htmlUrl.ifBlank { it.htmlUrl }) }
            }

            // 2. Release (source of truth for readiness). Check when the run is done, or every poll
            //    once the run is in progress / unknown.
            var releaseHasMp4 = false
            var releaseError: Throwable? = null
            val runCompletedOk = run?.let { it.status == "completed" && it.conclusion == "success" } ?: false
            val runCompletedBad = run?.let { it.status == "completed" && it.conclusion != "success" } ?: false
            // While the run is still queued/running the release cannot exist yet: skip that request.
            val runStillWorking = run?.let { it.status != "completed" } ?: false
            if (!runCompletedBad && !runStillWorking) {
                api.getReleaseAssets(settings, jobId).fold(
                    onSuccess = { releaseHasMp4 = it?.mp4AssetId != null },
                    onFailure = { releaseError = it }
                )
            }

            val err = netError ?: releaseError
            if (err is GitHubHttpException && JobTracker.isAuthHttp(err.code)) {
                consecutiveAuthErrors++
                if (consecutiveAuthErrors >= 3) {
                    return finish(jobId, TrackDecision.Fail("رمز GitHub غير صالح أو منتهي الصلاحية (401). حدّثه من الإعدادات."))
                }
            } else if (err == null) {
                consecutiveAuthErrors = 0
            }
            consecutiveNetErrors = if (err != null) consecutiveNetErrors + 1 else 0

            if (runCompletedOk && succeededSinceMs == null) succeededSinceMs = now
            val succeededAgo = succeededSinceMs?.let { now - it }

            // If the network failed this round, don't let "run not found" heuristics fail the job.
            val decision = if (err != null && run == null && !releaseHasMp4) {
                TrackDecision.Wait(store.findJob(jobId)?.status ?: JobStatus.QUEUED)
            } else {
                JobTracker.decide(run, releaseHasMp4, elapsed, succeededAgo)
            }

            when (decision) {
                is TrackDecision.Wait -> {
                    val updated = store.updateJob(jobId) {
                        if (it.status.isActive && it.status != JobStatus.DOWNLOADING) it.copy(status = decision.status) else it
                    }
                    updated?.let { ReelNotifications.updateProgress(applicationContext, it) }
                }
                is TrackDecision.Fail -> return finish(jobId, decision)
                TrackDecision.Download -> {
                    val dl = downloadAndSave(jobId)
                    if (dl) return Result.success()
                    // download failed transiently: keep trying unless timed out
                    if (elapsed > JobTracker.MAX_TRACK_MS) {
                        return finish(jobId, TrackDecision.Fail("تعذر تنزيل الفيديو إلى الهاتف. جرّب زر «حفظ MP4» من قائمة المشاريع."))
                    }
                    store.updateJob(jobId) { if (it.status.isActive) it.copy(status = JobStatus.DOWNLOADING) else it }
                        ?.let { ReelNotifications.updateProgress(applicationContext, it) }
                }
            }
            // 10 s while things go normally; back off (20, 40, max 60 s) while the network/API errors.
            val wait = if (consecutiveNetErrors == 0) JobTracker.POLL_INTERVAL_MS
                else (JobTracker.POLL_INTERVAL_MS shl minOf(consecutiveNetErrors, 3)).coerceAtMost(60_000L)
            delay(wait)
        }
    }

    /** @return true when finished (saved, or downloaded but gallery save impossible). */
    private suspend fun downloadAndSave(jobId: String): Boolean {
        val settings = store.loadSettings()
        var job = store.updateJob(jobId) { it.copy(status = JobStatus.DOWNLOADING) } ?: return true
        ReelNotifications.updateProgress(applicationContext, job)

        // metadata: cover, caption, script, config/meta (title + hashtags) — best effort
        val assets = api.getReleaseAssets(settings, jobId).getOrNull() ?: return false
        val mp4Id = assets.mp4AssetId ?: return false
        val enriched = JobEnricher.enrich(api, settings, job, cacheDir, assets)
        // Merge metadata into the stored job without touching status.
        store.updateJob(jobId) { cur ->
            cur.copy(
                mp4AssetId = enriched.mp4AssetId ?: cur.mp4AssetId,
                coverAssetId = enriched.coverAssetId ?: cur.coverAssetId,
                captionAssetId = enriched.captionAssetId ?: cur.captionAssetId,
                scriptAssetId = enriched.scriptAssetId ?: cur.scriptAssetId,
                configAssetId = enriched.configAssetId ?: cur.configAssetId,
                metaAssetId = enriched.metaAssetId ?: cur.metaAssetId,
                voiceEngine = com.readersmix.reels.model.VoiceBadge.merge(cur, enriched),
                voiceEngineChecked = cur.voiceEngineChecked || enriched.voiceEngineChecked,
                visualStyle = cur.visualStyle ?: enriched.visualStyle,
                visualStyleChecked = cur.visualStyleChecked || enriched.visualStyleChecked,
                captionText = enriched.captionText ?: cur.captionText,
                scriptText = enriched.scriptText ?: cur.scriptText,
                localCoverPath = enriched.localCoverPath ?: cur.localCoverPath,
                postTitle = enriched.postTitle ?: cur.postTitle,
                hashtagsText = enriched.hashtagsText ?: cur.hashtagsText,
                title = if (cur.title == cur.jobId) enriched.title else cur.title
            )
        }

        val dest = File(cacheDir, "$jobId.mp4")
        val local = job.localMp4Path?.let { File(it) }?.takeIf { it.exists() && it.length() > 10_000 }
            ?: api.downloadAssetToFile(settings, mp4Id, dest).getOrNull()
            ?: return false
        if (local.length() < 10_000) return false
        store.updateJob(jobId) { it.copy(localMp4Path = local.absolutePath) }

        var saved = MediaExporter.saveVideoToGalleryUri(applicationContext, local, "$jobId.mp4")
        if (saved.isFailure && saved.exceptionOrNull() !is SecurityException) {
            delay(3000)
            saved = MediaExporter.saveVideoToGalleryUri(applicationContext, local, "$jobId.mp4")
        }
        job = if (saved.isSuccess) {
            store.updateJob(jobId) {
                it.copy(
                    status = JobStatus.DONE,
                    galleryUri = saved.getOrThrow().uri.toString(),
                    gallerySavedAtIso = ReelConfigBuilder.nowIso()
                )
            } ?: return true
        } else {
            store.updateJob(jobId) {
                it.copy(
                    status = JobStatus.DONE,
                    errorSummary = saved.exceptionOrNull()?.message
                )
            } ?: return true
        }
        ReelNotifications.notifyDone(applicationContext, job, savedToGallery = saved.isSuccess)
        return true
    }

    private suspend fun finish(jobId: String, fail: TrackDecision.Fail): Result {
        val settings = store.loadSettings()
        var job = store.findJob(jobId) ?: return Result.success()
        var summary = fail.message
        if (job.runId != null && fail.conclusion != null && fail.conclusion != "cancelled") {
            val detail = api.fetchFailureSummary(settings, job.runId!!)
            if (detail.isNotBlank()) summary = summary + "\n" + detail
        }
        job = store.updateJob(jobId) {
            if (it.status.isActive) it.copy(status = JobStatus.FAILED, errorSummary = summary) else it
        } ?: job
        if (job.status == JobStatus.FAILED) ReelNotifications.notifyFailed(applicationContext, job)
        return Result.success()
    }

    companion object {
        const val KEY_JOB_ID = "job_id"

        fun workName(jobId: String) = "reel-track-$jobId"

        fun enqueue(context: Context, jobId: String) {
            val req = OneTimeWorkRequestBuilder<ReelJobWorker>()
                .setInputData(workDataOf(KEY_JOB_ID to jobId))
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.LINEAR, 30, TimeUnit.SECONDS)
                .addTag("reel-track")
                .build()
            WorkManager.getInstance(context).enqueueUniqueWork(workName(jobId), ExistingWorkPolicy.KEEP, req)
        }

        /** Re-attach tracking for any unfinished auto-tracked job (e.g. after app restart or reboot). */
        fun resumePending(context: Context, store: SecurePrefsStore) {
            store.loadJobs().filter { it.autoTrack && it.status.isActive }.forEach { enqueue(context, it.jobId) }
        }
    }
}
