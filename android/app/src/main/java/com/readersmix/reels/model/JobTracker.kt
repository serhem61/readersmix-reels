package com.readersmix.reels.model

import com.readersmix.reels.data.WorkflowRunInfo

/** A workflow run as seen by the tracker (decoupled from JSON parsing so it is unit-testable). */
data class RunSnapshot(
    val runId: Long,
    val displayTitle: String,
    val status: String,
    val conclusion: String?,
    val htmlUrl: String
) {
    companion object {
        fun from(r: WorkflowRunInfo) = RunSnapshot(r.runId, r.displayTitle, r.status, r.conclusion, r.htmlUrl)
    }
}

sealed class TrackDecision {
    /** Keep polling; [status] is the state to show meanwhile. */
    data class Wait(val status: JobStatus) : TrackDecision()
    /** The release MP4 exists: download it and save it to the gallery. */
    object Download : TrackDecision()
    data class Fail(val message: String, val conclusion: String? = null) : TrackDecision()
}

/**
 * Pure state machine for background job tracking:
 * dispatch -> في الطابور -> جاري الصنع -> جاري التنزيل -> تم   (or فشل)
 */
object JobTracker {

    const val POLL_INTERVAL_MS = 10_000L
    /** Give up if nothing finished after this long (workflow timeout is 25 min, clone voice can queue). */
    const val MAX_TRACK_MS = 90 * 60_000L
    /** Run succeeded but the release never appeared. */
    const val RELEASE_GRACE_MS = 6 * 60_000L
    /** Run not visible in the runs list at all (dispatch lost?). */
    const val RUN_APPEAR_GRACE_MS = 15 * 60_000L

    private val JOB_ID_REGEX = Regex("rm-\\d{8}-\\d{6}-[a-z0-9]{4}")

    fun jobIdFromTitle(title: String): String? = JOB_ID_REGEX.find(title)?.value

    /** Find the run belonging to [jobId]; run-name is "Reel <job_id>". */
    fun findRun(runs: List<RunSnapshot>, jobId: String, knownRunId: Long? = null): RunSnapshot? {
        if (knownRunId != null) runs.firstOrNull { it.runId == knownRunId }?.let { return it }
        return runs.firstOrNull { it.displayTitle.contains(jobId) || jobIdFromTitle(it.displayTitle) == jobId }
    }

    fun decide(
        run: RunSnapshot?,
        releaseHasMp4: Boolean,
        elapsedMs: Long,
        succeededAgoMs: Long? = null
    ): TrackDecision {
        // The release is the source of truth for "video ready", whatever the run list says.
        if (releaseHasMp4) return TrackDecision.Download

        if (run != null && run.status == "completed") {
            val c = run.conclusion ?: "failure"
            if (c != "success") {
                val msg = when (c) {
                    "cancelled" -> "تم إلغاء تصنيع الفيديو على GitHub."
                    "timed_out" -> "انتهت مهلة تصنيع الفيديو على GitHub."
                    "startup_failure" -> "تعذر بدء عملية التصنيع على GitHub."
                    "action_required" -> "عملية التصنيع تحتاج إجراءً يدويًا على GitHub."
                    else -> "فشل تصنيع الفيديو على GitHub."
                }
                return TrackDecision.Fail(msg, c)
            }
            if (succeededAgoMs != null && succeededAgoMs > RELEASE_GRACE_MS) {
                return TrackDecision.Fail("انتهى التصنيع بنجاح لكن ملف الفيديو لم يُنشر في الإصدار job-{job}.", c)
            }
            // Success: release is being published.
            return TrackDecision.Wait(JobStatus.DOWNLOADING)
        }

        if (elapsedMs > MAX_TRACK_MS) {
            return TrackDecision.Fail("انتهت مهلة انتظار الفيديو (أكثر من 90 دقيقة).")
        }
        if (run == null) {
            if (elapsedMs > RUN_APPEAR_GRACE_MS) {
                return TrackDecision.Fail("لم تظهر عملية التصنيع على GitHub. تحقق من سجل Actions.")
            }
            return TrackDecision.Wait(JobStatus.QUEUED)
        }
        return when (run.status) {
            "in_progress" -> TrackDecision.Wait(JobStatus.IN_PROGRESS)
            else -> TrackDecision.Wait(JobStatus.QUEUED) // queued, waiting, pending, requested
        }
    }

    /** Transient errors (network, 5xx, rate limit) must not fail the job. */
    fun isTransientHttp(code: Int): Boolean = code == 403 || code == 429 || code >= 500 || code == 408

    fun isAuthHttp(code: Int): Boolean = code == 401
}
