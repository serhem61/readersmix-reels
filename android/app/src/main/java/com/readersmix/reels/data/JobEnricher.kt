package com.readersmix.reels.data

import com.readersmix.reels.model.GitHubSettings
import com.readersmix.reels.model.PostTextParser
import com.readersmix.reels.model.ReelJob
import com.readersmix.reels.model.VoiceBadge
import java.io.File

/** Downloads cover / caption / script / config / meta for a finished job and fills title + hashtags. */
object JobEnricher {
    suspend fun enrich(
        api: GitHubApiClient,
        settings: GitHubSettings,
        job: ReelJob,
        cacheDir: File,
        knownAssets: ReleaseAssetsInfo? = null
    ): ReelJob {
        var updated = job
        val assets = knownAssets ?: api.getReleaseAssets(settings, job.jobId).getOrNull() ?: return job
        updated = updated.copy(
            mp4AssetId = assets.mp4AssetId ?: updated.mp4AssetId,
            coverAssetId = assets.coverAssetId,
            captionAssetId = assets.captionAssetId,
            scriptAssetId = assets.scriptAssetId,
            configAssetId = assets.configAssetId,
            metaAssetId = assets.metaAssetId
        )
        if (assets.coverAssetId != null && (updated.localCoverPath == null || !File(updated.localCoverPath!!).exists())) {
            val coverFile = File(cacheDir, job.jobId + "_cover.png")
            api.downloadAssetToFile(settings, assets.coverAssetId, coverFile).onSuccess {
                updated = updated.copy(localCoverPath = it.absolutePath)
            }
        }
        if (assets.captionAssetId != null && updated.captionText == null) {
            api.downloadAssetAsText(settings, assets.captionAssetId).onSuccess {
                updated = updated.copy(captionText = it.trim())
            }
        }
        if (assets.scriptAssetId != null && updated.scriptText == null) {
            api.downloadAssetAsText(settings, assets.scriptAssetId).onSuccess {
                updated = updated.copy(scriptText = it.trim())
            }
        }
        var configJson: String? = null
        var metaJson: String? = null
        var metaFetched = false
        var metaFailed = false
        val needVoice = !updated.voiceEngineChecked
        var resultJson: String? = null
        var resultFetched = false
        var resultDownloadFailed = false
        if (updated.postTitle == null || updated.hashtagsText == null) {
            if (assets.configAssetId != null) configJson = api.downloadAssetAsText(settings, assets.configAssetId).getOrNull()
            if (assets.metaAssetId != null && configJson == null) {
                val r = api.downloadAssetAsText(settings, assets.metaAssetId)
                metaFetched = true
                metaFailed = r.isFailure
                metaJson = r.getOrNull()
            }
        }
        val metaJsonForPost = if (configJson == null) metaJson else null
        if (needVoice) {
            if (assets.metaAssetId != null && !metaFetched) {
                val r = api.downloadAssetAsText(settings, assets.metaAssetId)
                metaFailed = r.isFailure
                metaJson = r.getOrNull()
            }
            var voice = VoiceBadge.parse(metaJson)
            var resultFailed = false
            if (voice == null && assets.resultAssetId != null) {
                val r = api.downloadAssetAsText(settings, assets.resultAssetId)
                resultFetched = true
                resultDownloadFailed = r.isFailure
                resultJson = r.getOrNull()
                resultFailed = r.isFailure
                voice = VoiceBadge.parse(r.getOrNull())
            }
            // Retry later on transient download errors; never block the video itself.
            updated = updated.copy(
                voiceEngine = voice ?: updated.voiceEngine,
                voiceEngineChecked = voice != null || (!metaFailed && !resultFailed)
            )
        }
        if (!updated.visualStyleChecked) {
            var styleFailed = false
            if (assets.metaAssetId != null && !metaFetched) {
                val r = api.downloadAssetAsText(settings, assets.metaAssetId)
                metaFailed = r.isFailure
                metaJson = r.getOrNull()
            }
            if (metaFailed) styleFailed = true
            var visualStyle = com.readersmix.reels.model.VisualStyle.parse(metaJson)
            if (visualStyle == null && assets.resultAssetId != null) {
                if (!resultFetched) {
                    val r = api.downloadAssetAsText(settings, assets.resultAssetId)
                    resultDownloadFailed = r.isFailure
                    resultJson = r.getOrNull()
                }
                if (resultDownloadFailed) styleFailed = true
                visualStyle = com.readersmix.reels.model.VisualStyle.parse(resultJson)
            }
            updated = updated.copy(
                visualStyle = visualStyle ?: updated.visualStyle,
                visualStyleChecked = visualStyle != null || updated.visualStyle != null || !styleFailed
            )
        }
        val post = PostTextParser.parse(
            captionTxt = updated.captionText,
            configJson = configJson,
            metaJson = metaJsonForPost,
            scriptTxt = updated.scriptText,
            fallbackTitle = updated.title
        )
        if (post.title.isNotBlank()) updated = updated.copy(postTitle = post.title)
        // "\u200B" marks "checked, none found" so we do not re-download metadata forever.
        updated = updated.copy(hashtagsText = post.hashtagsLine.ifEmpty { "\u200B" })
        if (updated.title == updated.jobId && post.title.isNotBlank()) updated = updated.copy(title = post.title)
        return updated
    }

    fun needsEnrichment(job: ReelJob): Boolean =
        job.mp4AssetId == null || job.localCoverPath == null || job.captionText == null ||
            (job.scriptAssetId != null && job.scriptText == null) ||
            job.postTitle == null || job.hashtagsText == null || !job.voiceEngineChecked || !job.visualStyleChecked
}
