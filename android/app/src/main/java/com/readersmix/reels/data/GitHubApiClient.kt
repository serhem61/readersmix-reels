package com.readersmix.reels.data

import android.util.Base64
import com.readersmix.reels.model.GitHubSettings
import com.readersmix.reels.model.JobStatus
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.util.concurrent.TimeUnit

data class WorkflowRunInfo(
    val runId: Long,
    val displayTitle: String,
    val status: String,
    val conclusion: String?,
    val createdAt: String,
    val htmlUrl: String
) {
    fun toJobStatus(): JobStatus = when {
        status == "completed" && conclusion == "success" -> JobStatus.DONE
        status == "completed" -> JobStatus.FAILED
        status == "in_progress" -> JobStatus.IN_PROGRESS
        else -> JobStatus.QUEUED
    }
}

data class ReleaseAssetsInfo(
    val mp4AssetId: Long?,
    val coverAssetId: Long?,
    val captionAssetId: Long?,
    val scriptAssetId: Long?,
    val configAssetId: Long? = null,
    val metaAssetId: Long? = null,
    val resultAssetId: Long? = null
)

class GitHubHttpException(val code: Int, message: String) : RuntimeException(message)

class GitHubApiClient(
    private val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(25, TimeUnit.SECONDS)
        .readTimeout(90, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .followRedirects(true)
        .build(),
    private val encodeBase64: (String) -> String = {
        Base64.encodeToString(it.toByteArray(Charsets.UTF_8), Base64.NO_WRAP)
    }
) {

    private val jsonMediaType = "application/json; charset=utf-8".toMediaType()

    private fun baseRequest(url: String, token: String, accept: String = "application/vnd.github+json"): Request.Builder =
        Request.Builder()
            .url(url)
            .header("Accept", accept)
            .header("Authorization", "Bearer ${token.trim()}")
            .header("X-GitHub-Api-Version", "2022-11-28")
            .header("User-Agent", "ReadersMix-Reels-Android/1.0")

    suspend fun testConnection(settings: GitHubSettings): Result<String> = withContext(Dispatchers.IO) {
        if (!settings.isConfigured) {
            return@withContext Result.failure(IllegalArgumentException("أدخل اسم المستخدم واسم المستودع والرمز أولًا."))
        }
        val repoUrl = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}"
        try {
            client.newCall(baseRequest(repoUrl, settings.token).get().build()).execute().use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(RuntimeException(friendlyHttpError(resp.code, "المستودع")))
                }
            }
            val wfUrl = "$repoUrl/actions/workflows/render.yml"
            client.newCall(baseRequest(wfUrl, settings.token).get().build()).execute().use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(
                        RuntimeException("المستودع موجود، لكن ملف .github/workflows/render.yml غير موجود أو غير مفعّل (HTTP ${resp.code}).")
                    )
                }
            }
            Result.success("تم الاتصال بنجاح! المستودع ومحرك GitHub Actions جاهزان.")
        } catch (e: Exception) {
            Result.failure(RuntimeException("تعذر الاتصال بـ GitHub: ${e.localizedMessage ?: e.javaClass.simpleName}"))
        }
    }

    
    suspend fun dispatchTopicRender(
        settings: GitHubSettings,
        jobId: String,
        topic: String,
        goal: String,
        duration: String,
        voiceId: String,
        music: String,
        voiceStyle: String? = null,
        visualStyle: com.readersmix.reels.model.VisualStyle = com.readersmix.reels.model.VisualStyle.AUTO
    ): Result<Unit> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/actions/workflows/render.yml/dispatches"
        val payload = JSONObject().apply {
            put("ref", settings.branch.trim().ifEmpty { "main" })
            put("inputs", com.readersmix.reels.model.DispatchInputs.topic(
                jobId, topic, goal, duration, voiceId, music, voiceStyle,
                encode = encodeBase64,
                visualStyle = visualStyle
            ))
        }
        return@withContext sendDispatch(url, settings, payload)
    }

    suspend fun dispatchRender(
        settings: GitHubSettings,
        jobId: String,
        configJson: JSONObject
    ): Result<Unit> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/actions/workflows/render.yml/dispatches"
        val payload = JSONObject().apply {
            put("ref", settings.branch.trim().ifEmpty { "main" })
            put("inputs", com.readersmix.reels.model.DispatchInputs.config(jobId, configJson, encodeBase64))
        }
        return@withContext sendDispatch(url, settings, payload)
    }

    private fun sendDispatch(url: String, settings: GitHubSettings, payload: JSONObject): Result<Unit> {
        try {
            val resp = com.readersmix.reels.model.DispatchRetry.execute(payload) { current ->
                val req = baseRequest(url, settings.token)
                    .post(current.toString().toRequestBody(jsonMediaType))
                    .build()
                client.newCall(req).execute().use { response ->
                    com.readersmix.reels.model.DispatchRetry.Response(
                        response.code,
                        if (response.isSuccessful) "" else response.body?.string().orEmpty()
                    )
                }
            }
            return if (resp.successful) {
                Result.success(Unit)
            } else {
                Result.failure(RuntimeException("${friendlyHttpError(resp.code, "تشغيل المحرك")} ${resp.body.take(200)}"))
            }
        } catch (e: Exception) {
            return Result.failure(RuntimeException("فشل الإرسال إلى GitHub: ${e.localizedMessage ?: e.javaClass.simpleName}"))
        }
    }

    suspend fun listRenderRuns(settings: GitHubSettings): Result<List<WorkflowRunInfo>> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/actions/workflows/render.yml/runs?per_page=25"
        try {
            client.newCall(baseRequest(url, settings.token).get().build()).execute().use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(RuntimeException(friendlyHttpError(resp.code, "قائمة المشاريع")))
                }
                val root = JSONObject(resp.body?.string() ?: "{}")
                val runs = root.optJSONArray("workflow_runs") ?: return@withContext Result.success(emptyList())
                val list = (0 until runs.length()).map { i ->
                    val r = runs.getJSONObject(i)
                    WorkflowRunInfo(
                        runId = r.getLong("id"),
                        displayTitle = r.optString("display_title", r.optString("name", "")),
                        status = r.optString("status", "queued"),
                        conclusion = if (r.isNull("conclusion")) null else r.optString("conclusion"),
                        createdAt = r.optString("created_at", ""),
                        htmlUrl = r.optString("html_url", "")
                    )
                }
                Result.success(list)
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    private fun parseRun(r: JSONObject) = WorkflowRunInfo(
        runId = r.getLong("id"),
        displayTitle = r.optString("display_title", r.optString("name", "")),
        status = r.optString("status", "queued"),
        conclusion = if (r.isNull("conclusion")) null else r.optString("conclusion"),
        createdAt = r.optString("created_at", ""),
        htmlUrl = r.optString("html_url", "")
    )

    /** Recent workflow_dispatch runs of render.yml (newest first). */
    suspend fun listDispatchRuns(settings: GitHubSettings, perPage: Int = 30): Result<List<WorkflowRunInfo>> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/actions/workflows/render.yml/runs?event=workflow_dispatch&per_page=$perPage"
        try {
            client.newCall(baseRequest(url, settings.token).get().build()).execute().use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(GitHubHttpException(resp.code, friendlyHttpError(resp.code, "حالة المشروع")))
                }
                val root = JSONObject(resp.body?.string() ?: "{}")
                val runs = root.optJSONArray("workflow_runs") ?: return@withContext Result.success(emptyList())
                Result.success((0 until runs.length()).map { i -> parseRun(runs.getJSONObject(i)) })
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getRun(settings: GitHubSettings, runId: Long): Result<WorkflowRunInfo?> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/actions/runs/$runId"
        try {
            client.newCall(baseRequest(url, settings.token).get().build()).execute().use { resp ->
                if (resp.code == 404) return@withContext Result.success(null)
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(GitHubHttpException(resp.code, friendlyHttpError(resp.code, "حالة المشروع")))
                }
                Result.success(parseRun(JSONObject(resp.body?.string() ?: "{}")))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getReleaseAssets(settings: GitHubSettings, jobId: String): Result<ReleaseAssetsInfo?> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/releases/tags/job-$jobId"
        try {
            client.newCall(baseRequest(url, settings.token).get().build()).execute().use { resp ->
                if (resp.code == 404) return@withContext Result.success(null)
                if (!resp.isSuccessful) return@withContext Result.failure(GitHubHttpException(resp.code, "HTTP ${resp.code}"))
                val root = JSONObject(resp.body?.string() ?: "{}")
                val assets = root.optJSONArray("assets") ?: return@withContext Result.success(null)
                var mp4Id: Long? = null
                var coverId: Long? = null
                var captionId: Long? = null
                var scriptId: Long? = null
                var configId: Long? = null
                var metaId: Long? = null
                var resultId: Long? = null
                for (i in 0 until assets.length()) {
                    val a = assets.getJSONObject(i)
                    val name = a.optString("name", "")
                    val id = a.getLong("id")
                    when {
                        name.endsWith(".mp4") -> mp4Id = id
                        name == "cover.png" -> coverId = id
                        name == "caption.txt" -> captionId = id
                        name == "script.txt" -> scriptId = id
                        name == "config.json" -> configId = id
                        name == "meta.json" -> metaId = id
                        name == "result.json" -> resultId = id
                    }
                }
                Result.success(ReleaseAssetsInfo(mp4Id, coverId, captionId, scriptId, configId, metaId, resultId))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun downloadAssetToFile(
        settings: GitHubSettings,
        assetId: Long,
        destFile: File
    ): Result<File> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/releases/assets/$assetId"
        try {
            destFile.parentFile?.mkdirs()
            val req = baseRequest(url, settings.token, accept = "application/octet-stream").get().build()
            client.newCall(req).execute().use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(GitHubHttpException(resp.code, "فشل تحميل الملف (HTTP ${resp.code})"))
                }
                val body = resp.body ?: return@withContext Result.failure(RuntimeException("ملف فارغ"))
                // Download beside the destination so a successful rename is atomic
                // on Android's local filesystem. Never delete an earlier valid file first.
                val parent = destFile.absoluteFile.parentFile
                    ?: throw java.io.IOException("Missing destination directory")
                val tmp = File.createTempFile("reel-", ".part", parent)
                try {
                    val received = FileOutputStream(tmp).use { fos ->
                        body.byteStream().copyTo(fos).also { fos.fd.sync() }
                    }
                    val expected = body.contentLength()
                    if (received <= 0 || (expected >= 0 && received != expected)) {
                        throw java.io.IOException("Incomplete download")
                    }
                    if (!tmp.renameTo(destFile)) {
                        throw java.io.IOException("Could not finalize download")
                    }
                    Result.success(destFile)
                } finally {
                    tmp.delete()
                }
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun downloadAssetAsText(settings: GitHubSettings, assetId: Long): Result<String> = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/releases/assets/$assetId"
        try {
            val req = baseRequest(url, settings.token, accept = "application/octet-stream").get().build()
            client.newCall(req).execute().use { resp ->
                if (!resp.isSuccessful) return@withContext Result.failure(RuntimeException("HTTP ${resp.code}"))
                Result.success(resp.body?.string().orEmpty())
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun fetchFailureSummary(settings: GitHubSettings, runId: Long): String = withContext(Dispatchers.IO) {
        val jobsUrl = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/actions/runs/$runId/jobs"
        try {
            client.newCall(baseRequest(jobsUrl, settings.token).get().build()).execute().use { resp ->
                if (!resp.isSuccessful) return@withContext "فشلت العملية (HTTP ${resp.code}). راجع تبويب Actions في GitHub."
                val root = JSONObject(resp.body?.string() ?: "{}")
                val jobs = root.optJSONArray("jobs") ?: return@withContext "فشلت العملية. راجع السجل على GitHub."
                for (i in 0 until jobs.length()) {
                    val job = jobs.getJSONObject(i)
                    val jobId = job.getLong("id")
                    val steps = job.optJSONArray("steps")
                    var failedStep = ""
                    if (steps != null) {
                        for (s in 0 until steps.length()) {
                            val st = steps.getJSONObject(s)
                            if (st.optString("conclusion") == "failure") {
                                failedStep = st.optString("name", "")
                                break
                            }
                        }
                    }
                    // Try fetching tail of job log for error line
                    val logTail = fetchJobLogTail(settings, jobId)
                    return@withContext buildString {
                        if (failedStep.isNotBlank()) append("الخطوة الفاشلة: $failedStep")
                        if (logTail.isNotBlank()) {
                            if (isNotEmpty()) append("\n")
                            append(logTail)
                        }
                        if (isEmpty()) append("فشلت عملية التصنيع. افتح السجل في GitHub للمزيد.")
                    }
                }
            }
        } catch (_: Exception) {
        }
        "فشلت عملية التصنيع. افتح تبويب Actions على GitHub لمراجعة التفاصيل."
    }

    private fun fetchJobLogTail(settings: GitHubSettings, jobId: Long): String {
        val url = "https://api.github.com/repos/${settings.username.trim()}/${settings.repo.trim()}/actions/jobs/$jobId/logs"
        return try {
            client.newCall(baseRequest(url, settings.token).get().build()).execute().use { resp ->
                if (!resp.isSuccessful) return ""
                val text = resp.body?.string().orEmpty()
                val errLines = text.lines()
                    .filter { it.contains("ERROR", ignoreCase = true) || it.contains("Exception") || it.contains("FAILED") }
                    .takeLast(6)
                    .map { it.replace(Regex("^\\d{4}-\\d{2}-\\d{2}T[\\d:.]+Z\\s*"), "").take(220) }
                errLines.joinToString("\n")
            }
        } catch (_: Exception) {
            ""
        }
    }

    private fun friendlyHttpError(code: Int, context: String): String = when (code) {
        401 -> "الرمز غير صالح أو منتهي الصلاحية (401). تأكد من الرمز في الإعدادات."
        403 -> "صلاحيات الرمز غير كافية لـ $context (403). فعّل Actions (Read and write) وContents وMetadata (Read-only)."
        404 -> "لم يتم العثور على $context (404). تحقق من اسم المستخدم واسم المستودع."
        422 -> "بيانات غير مقبولة من GitHub (422). تحقق من اسم الفرع (main) وملف render.yml."
        else -> "خطأ من GitHub أثناء $context (HTTP $code)."
    }
}
