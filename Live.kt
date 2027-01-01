package com.readersmix.reels

import android.media.MediaMetadataRetriever
import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry
import com.readersmix.reels.data.GitHubApiClient
import com.readersmix.reels.data.MediaExporter
import com.readersmix.reels.model.GitHubSettings
import java.io.File
import kotlinx.coroutines.*
import org.junit.Test

class Live {
    @Test fun deliver() = runBlocking {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        val args = InstrumentationRegistry.getArguments()
        val id = args.getString("job")!!
        val auth = File(ctx.applicationInfo.dataDir, "liveauth")
        val settings = GitHubSettings("serhem61","readersmix-reels","main",auth.readText().trim())
        auth.delete()
        check(settings.isConfigured)
        val api = GitHubApiClient()
        if (args.getString("existing") == "no") {
            api.dispatchTopicRender(settings,id,"كيف يكتشف الباحث عالم الخلايا تحت المجهر؟","educational","short","pro","off").getOrThrow()
            Log.i("RMDelivery","Dispatched $id")
        }
        var asset: Long? = null
        for (i in 1..72) {
            asset = api.getReleaseAssets(settings,id).getOrThrow()?.mp4AssetId
            if (asset != null) break
            delay(10000)
        }
        val dest = File(ctx.cacheDir,"$id.mp4")
        api.downloadAssetToFile(settings,checkNotNull(asset),dest).getOrThrow()
        val saved = MediaExporter.saveVideoToGalleryUri(ctx,dest,dest.name).getOrThrow()
        check(MediaExporter.galleryItemExists(ctx,saved.uri.toString()))
        val probe = MediaMetadataRetriever()
        probe.setDataSource(ctx,saved.uri)
        check(probe.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH)=="1080")
        check(probe.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT)=="1920")
        check(probe.extractMetadata(MediaMetadataRetriever.METADATA_KEY_HAS_AUDIO)=="yes")
        check(probe.getFrameAtTime(1000000, MediaMetadataRetriever.OPTION_CLOSEST)!=null)
        Log.i("RMDelivery","Gallery MP4 ${dest.length()} bytes, duration ms "+probe.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION))
        probe.release()
        Unit
    }
}
