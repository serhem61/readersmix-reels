package com.readersmix.reels.data

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.readersmix.reels.model.GitHubSettings
import com.readersmix.reels.model.JobStatus
import com.readersmix.reels.model.ReelJob
import org.json.JSONArray
import org.json.JSONObject

class SecurePrefsStore(context: Context) {

    private val securePrefs: SharedPreferences by lazy {
        try {
            val masterKey = MasterKey.Builder(context)
                .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                .build()
            EncryptedSharedPreferences.create(
                context,
                "readersmix_secure_prefs",
                masterKey,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
            )
        } catch (e: Exception) {
            // Fallback only if KeyStore fails on unusual emulator/device
            context.getSharedPreferences("readersmix_fallback_prefs", Context.MODE_PRIVATE)
        }
    }

    private val jobsPrefs: SharedPreferences =
        context.getSharedPreferences("readersmix_jobs_prefs", Context.MODE_PRIVATE)

    private val uiPrefs: SharedPreferences =
        context.getSharedPreferences("readersmix_ui_prefs", Context.MODE_PRIVATE)

    private fun migrateVoicePreference() {
        if (!uiPrefs.getBoolean(VOICE_MIGRATION_KEY, false)) {
            val saved = uiPrefs.getString("voice", null)
            val migrated = com.readersmix.reels.model.VoicePreferenceMigration.migratedVoice(saved, false)
            val editor = uiPrefs.edit()
            if (migrated != null && migrated != saved) editor.putString("voice", migrated)
            editor.putBoolean(VOICE_MIGRATION_KEY, true).apply()
        }
    }

    /** Last-used choices, restored on the next launch so sending a reel is one tap. */
    fun loadDefaults(): Map<String, String> = synchronized(UI_LOCK) {
        migrateVoicePreference()
        listOf("voice", "style", "music", "duration", "goal", "mode", "visual_style").mapNotNull { k ->
            uiPrefs.getString(k, null)?.let { k to it }
        }.toMap()
    }

    fun saveDefaults(values: Map<String, String>) = synchronized(UI_LOCK) {
        migrateVoicePreference()
        uiPrefs.edit().apply { values.forEach { (k, v) -> putString(k, v) } }.apply()
    }

    fun loadSettings(): GitHubSettings = GitHubSettings(
        username = securePrefs.getString("gh_username", "") ?: "",
        repo = securePrefs.getString("gh_repo", "readersmix-reels") ?: "readersmix-reels",
        branch = securePrefs.getString("gh_branch", "main") ?: "main",
        token = securePrefs.getString("gh_token", "") ?: ""
    )

    fun saveSettings(s: GitHubSettings) {
        securePrefs.edit()
            .putString("gh_username", s.username.trim())
            .putString("gh_repo", s.repo.trim())
            .putString("gh_branch", s.branch.trim().ifEmpty { "main" })
            .putString("gh_token", s.token.trim())
            .apply()
    }

    fun loadJobs(): List<ReelJob> = synchronized(JOBS_LOCK) { loadJobsLocked() }

    private fun loadJobsLocked(): List<ReelJob> {
        val raw = jobsPrefs.getString("jobs_json", null) ?: return emptyList()
        return try {
            val arr = JSONArray(raw)
            (0 until arr.length()).map { i ->
                val o = arr.getJSONObject(i)
                ReelJob(
                    jobId = o.getString("jobId"),
                    title = o.optString("title", o.getString("jobId")),
                    createdAtIso = o.optString("createdAtIso", ""),
                    status = runCatching { JobStatus.valueOf(o.optString("status", "QUEUED")) }
                        .getOrDefault(JobStatus.QUEUED),
                    runId = if (o.has("runId") && !o.isNull("runId")) o.getLong("runId") else null,
                    htmlUrl = o.optString("htmlUrl", "").ifEmpty { null },
                    mp4AssetId = if (o.has("mp4AssetId") && !o.isNull("mp4AssetId")) o.getLong("mp4AssetId") else null,
                    coverAssetId = if (o.has("coverAssetId") && !o.isNull("coverAssetId")) o.getLong("coverAssetId") else null,
                    captionAssetId = if (o.has("captionAssetId") && !o.isNull("captionAssetId")) o.getLong("captionAssetId") else null,
                    captionText = o.optString("captionText", "").ifEmpty { null },
                    scriptAssetId = if (o.has("scriptAssetId") && !o.isNull("scriptAssetId")) o.getLong("scriptAssetId") else null,
                    scriptText = o.optString("scriptText", "").ifEmpty { null },
                    errorSummary = o.optString("errorSummary", "").ifEmpty { null },
                    localCoverPath = o.optString("localCoverPath", "").ifEmpty { null },
                    localMp4Path = o.optString("localMp4Path", "").ifEmpty { null },
                    autoTrack = o.optBoolean("autoTrack", false),
                    galleryUri = o.optString("galleryUri", "").ifEmpty { null },
                    gallerySavedAtIso = o.optString("gallerySavedAtIso", "").ifEmpty { null },
                    submittedAtMs = o.optLong("submittedAtMs", 0L),
                    voiceStyle = o.optString("voiceStyle", "").ifEmpty { null },
                    postTitle = o.optString("postTitle", "").ifEmpty { null },
                    hashtagsText = o.optString("hashtagsText", "").ifEmpty { null },
                    configAssetId = if (o.has("configAssetId") && !o.isNull("configAssetId")) o.getLong("configAssetId") else null,
                    metaAssetId = if (o.has("metaAssetId") && !o.isNull("metaAssetId")) o.getLong("metaAssetId") else null,
                    voiceEngine = (o.opt("voiceEngine") as? String)?.ifEmpty { null },
                    voiceEngineChecked = o.optBoolean("voiceEngineChecked", false),
                    visualStyle = (o.opt("visualStyle") as? String)?.ifEmpty { null },
                    visualStyleChecked = o.optBoolean("visualStyleChecked", false),
                )
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    fun saveJobs(jobs: List<ReelJob>) = synchronized(JOBS_LOCK) { saveJobsLocked(jobs) }

    /**
     * Atomically read-modify-write the jobs list. The background worker and the UI both
     * update jobs, so every partial update must go through here.
     */
    fun updateJobs(transform: (List<ReelJob>) -> List<ReelJob>): List<ReelJob> = synchronized(JOBS_LOCK) {
        val updated = transform(loadJobsLocked())
        saveJobsLocked(updated)
        updated
    }

    fun updateJob(jobId: String, transform: (ReelJob) -> ReelJob): ReelJob? = synchronized(JOBS_LOCK) {
        val jobs = loadJobsLocked()
        val idx = jobs.indexOfFirst { it.jobId == jobId }
        if (idx < 0) return@synchronized null
        val updated = transform(jobs[idx])
        saveJobsLocked(jobs.toMutableList().also { it[idx] = updated })
        updated
    }

    fun findJob(jobId: String): ReelJob? = synchronized(JOBS_LOCK) {
        loadJobsLocked().firstOrNull { it.jobId == jobId }
    }

    private fun saveJobsLocked(jobs: List<ReelJob>) {
        val arr = JSONArray()
        jobs.take(50).forEach { j ->
            arr.put(JSONObject().apply {
                put("jobId", j.jobId)
                put("title", j.title)
                put("createdAtIso", j.createdAtIso)
                put("status", j.status.name)
                j.runId?.let { put("runId", it) }
                j.htmlUrl?.let { put("htmlUrl", it) }
                j.mp4AssetId?.let { put("mp4AssetId", it) }
                j.coverAssetId?.let { put("coverAssetId", it) }
                j.captionAssetId?.let { put("captionAssetId", it) }
                j.captionText?.let { put("captionText", it) }
                j.scriptAssetId?.let { put("scriptAssetId", it) }
                j.scriptText?.let { put("scriptText", it) }
                j.errorSummary?.let { put("errorSummary", it) }
                j.localCoverPath?.let { put("localCoverPath", it) }
                j.localMp4Path?.let { put("localMp4Path", it) }
                if (j.autoTrack) put("autoTrack", true)
                j.galleryUri?.let { put("galleryUri", it) }
                j.gallerySavedAtIso?.let { put("gallerySavedAtIso", it) }
                if (j.submittedAtMs > 0L) put("submittedAtMs", j.submittedAtMs)
                j.voiceStyle?.let { put("voiceStyle", it) }
                j.postTitle?.let { put("postTitle", it) }
                j.hashtagsText?.let { put("hashtagsText", it) }
                j.configAssetId?.let { put("configAssetId", it) }
                j.metaAssetId?.let { put("metaAssetId", it) }
                j.voiceEngine?.let { put("voiceEngine", it) }
                if (j.voiceEngineChecked) put("voiceEngineChecked", true)
                j.visualStyle?.let { put("visualStyle", it) }
                if (j.visualStyleChecked) put("visualStyleChecked", true)
            })
        }
        jobsPrefs.edit().putString("jobs_json", arr.toString()).commit()
    }

    fun jobsPrefsForListener(): SharedPreferences = jobsPrefs

    companion object {
        const val JOBS_KEY = "jobs_json"
        private val JOBS_LOCK = Any()
        private val UI_LOCK = Any()
        private const val VOICE_MIGRATION_KEY = "voice_default_pro_migrated"
    }
}
