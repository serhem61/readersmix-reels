package com.readersmix.reels.ui

import android.graphics.BitmapFactory
import android.widget.MediaController
import android.widget.VideoView
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Article
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.VideoLibrary
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.foundation.clickable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.produceState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.readersmix.reels.model.JobStatus
import com.readersmix.reels.model.ReelJob
import java.io.File

@Composable
fun JobsScreen(
    jobs: List<ReelJob>,
    isRefreshing: Boolean,
    activeJobActionId: String?,
    playingVideoPath: String?,
    onRefresh: () -> Unit,
    onPlay: (ReelJob) -> Unit,
    onDownload: (ReelJob) -> Unit,
    onShare: (ReelJob) -> Unit,
    onCopyCaption: (ReelJob) -> Unit,
    onCopyScript: (ReelJob) -> Unit,
    onClosePlayer: () -> Unit,
    onCopyText: (label: String, text: String) -> Unit = { _, _ -> },
    onOpenDetails: (ReelJob) -> Unit = {},
    detailsJob: ReelJob? = null,
    onCloseDetails: () -> Unit = {},
    onShareDetails: (ReelJob) -> Unit = {}
) {
    Column(modifier = Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 12.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text("مشاريع الريلز", style = MaterialTheme.typography.titleLarge, color = TextPrimary)
                Text("المتابعة والتنزيل تلقائيان حتى لو أغلقت التطبيق", style = MaterialTheme.typography.bodySmall, color = TextSecondary)
            }
            OutlinedButton(
                onClick = onRefresh,
                enabled = !isRefreshing,
                border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.7f)),
                shape = RoundedCornerShape(10.dp)
            ) {
                if (isRefreshing) {
                    CircularProgressIndicator(modifier = Modifier.size(16.dp), color = BrandGreen, strokeWidth = 2.dp)
                } else {
                    Icon(Icons.Default.Refresh, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(18.dp))
                }
                Spacer(Modifier.width(6.dp))
                Text("تحديث", color = BrandGreen)
            }
        }

        Spacer(Modifier.height(12.dp))

        if (jobs.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Default.VideoLibrary, contentDescription = null, tint = TextSecondary, modifier = Modifier.size(48.dp))
                    Text("لا توجد مشاريع بعد", style = MaterialTheme.typography.titleMedium)
                    Text(
                        "ابدأ بإنشاء أول ريلز من تبويب «ريلز جديد».",
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
            }
        } else {
            LazyColumn(
                verticalArrangement = Arrangement.spacedBy(12.dp),
                modifier = Modifier.fillMaxSize()
            ) {
                items(jobs, key = { it.jobId }) { job ->
                    JobCard(
                        job = job,
                        isBusy = activeJobActionId == job.jobId,
                        onPlay = { onPlay(job) },
                        onDownload = { onDownload(job) },
                        onShare = { onShare(job) },
                        onCopyCaption = { onCopyCaption(job) },
                        onCopyScript = { onCopyScript(job) },
                        onCopyText = onCopyText,
                        onOpenDetails = { onOpenDetails(job) }
                    )
                }
                item { Spacer(Modifier.height(16.dp)) }
            }
        }
    }

    if (playingVideoPath != null) {
        VideoPlayerDialog(videoPath = playingVideoPath, onDismiss = onClosePlayer)
    }

    if (detailsJob != null) {
        JobDetailsDialog(
            job = detailsJob,
            onDismiss = onCloseDetails,
            onCopy = onCopyText,
            onPlay = { onPlay(detailsJob) },
            onShare = { onShareDetails(detailsJob) },
            onCopyScript = { onCopyScript(detailsJob) }
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun JobCard(
    job: ReelJob,
    isBusy: Boolean,
    onPlay: () -> Unit,
    onDownload: () -> Unit,
    onShare: () -> Unit,
    onCopyCaption: () -> Unit,
    onCopyScript: () -> Unit,
    onCopyText: (String, String) -> Unit,
    onOpenDetails: () -> Unit
) {
    val badgeColor = when (job.status) {
        JobStatus.DONE -> BrandGreen
        JobStatus.IN_PROGRESS -> StatusInfo
        JobStatus.QUEUED -> StatusWarn
        JobStatus.DOWNLOADING -> StatusInfo
        JobStatus.FAILED -> StatusError
    }

    BrandCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    job.title,
                    style = MaterialTheme.typography.titleMedium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
                Text(job.jobId, style = MaterialTheme.typography.bodySmall)
            }
            Spacer(Modifier.width(8.dp))
            Box(
                modifier = Modifier
                    .clip(RoundedCornerShape(20.dp))
                    .background(badgeColor.copy(alpha = 0.16f))
                    .padding(horizontal = 10.dp, vertical = 4.dp)
            ) {
                Text(
                    job.status.arLabel,
                    style = MaterialTheme.typography.labelMedium,
                    color = badgeColor,
                    fontWeight = FontWeight.Bold
                )
            }
        }

        if (job.status.isActive) {
            Spacer(Modifier.height(10.dp))
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                CircularProgressIndicator(modifier = Modifier.size(16.dp), color = badgeColor, strokeWidth = 2.dp)
                Text(
                    when (job.status) {
                        JobStatus.QUEUED -> "في الطابور: بانتظار بدء خوادم GitHub..."
                        JobStatus.DOWNLOADING -> "جاري التنزيل: يتم حفظ الفيديو في معرض الهاتف..."
                        else -> "جاري الصنع على خوادم GitHub (عادة 2–4 دقائق، والصوت المستنسخ قد يستغرق أكثر)..."
                    },
                    style = MaterialTheme.typography.bodySmall
                )
            }
            Spacer(Modifier.height(4.dp))
            Text("العنوان: " + job.displayTitle, style = MaterialTheme.typography.bodySmall, color = BrandGreen)
            if (job.autoTrack) {
                Spacer(Modifier.height(4.dp))
                Text(
                    "يمكنك إغلاق التطبيق؛ سيصلك إشعار ويُحفظ الفيديو في Movies/ReadersMix تلقائيًا.",
                    style = MaterialTheme.typography.bodySmall,
                    color = TextSecondary
                )
            }
        }

        if (job.status == JobStatus.DONE) {
            JobBadgesView(job)
            // Decode off the main thread and downsampled, so scrolling the list stays smooth.
            val coverBmp by produceState<androidx.compose.ui.graphics.ImageBitmap?>(null, job.localCoverPath) {
                value = job.localCoverPath?.let { p ->
                    withContext(Dispatchers.IO) { decodeSampled(p, 720) }
                }
            }
            val cover = coverBmp
            if (cover != null) {
                Spacer(Modifier.height(10.dp))
                Image(
                    bitmap = cover,
                    contentDescription = "غلاف الريلز",
                    contentScale = ContentScale.Crop,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(190.dp)
                        .clip(RoundedCornerShape(12.dp))
                )
            }

            if (!job.scriptText.isNullOrBlank()) {
                var scriptExpanded by remember(job.jobId) { mutableStateOf(false) }
                Spacer(Modifier.height(10.dp))
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(SurfaceElevated)
                        .padding(10.dp)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { scriptExpanded = !scriptExpanded },
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            Icon(Icons.Default.Article, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(16.dp))
                            Text(
                                "السيناريو المولّد (النص + التعليق الصوتي)",
                                style = MaterialTheme.typography.labelLarge,
                                color = BrandGreen
                            )
                        }
                        Icon(
                            if (scriptExpanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                            contentDescription = null,
                            tint = BrandGreen,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    Text(
                        job.scriptText,
                        style = MaterialTheme.typography.bodySmall,
                        color = TextPrimary,
                        maxLines = if (scriptExpanded) Int.MAX_VALUE else 4,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }

            Spacer(Modifier.height(10.dp))
            PostTextSection(job = job, compact = true, onCopy = onCopyText)
            Spacer(Modifier.height(6.dp))
            OutlinedButton(
                onClick = onOpenDetails,
                border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.5f)),
                shape = RoundedCornerShape(10.dp)
            ) {
                Text("عرض التفاصيل (العنوان والوصف والهاشتاغات)", color = BrandGreen)
            }

            if (job.galleryUri != null) {
                Spacer(Modifier.height(8.dp))
                Text(
                    "✓ محفوظ في المعرض: Movies/ReadersMix",
                    style = MaterialTheme.typography.bodySmall,
                    color = BrandGreen
                )
            } else if (job.autoTrack && !job.errorSummary.isNullOrBlank()) {
                Spacer(Modifier.height(8.dp))
                Text(job.errorSummary, style = MaterialTheme.typography.bodySmall, color = StatusWarn)
            }

            Spacer(Modifier.height(10.dp))
            if (isBusy) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), color = BrandGreen, strokeWidth = 2.dp)
                    Text("جاري تجهيز ملف الفيديو...", style = MaterialTheme.typography.bodySmall)
                }
            } else {
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        onClick = onPlay,
                        colors = ButtonDefaults.buttonColors(containerColor = BrandGreen, contentColor = BgDark),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Icon(Icons.Default.PlayArrow, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("تشغيل")
                    }
                    OutlinedButton(
                        onClick = onDownload,
                        border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.7f)),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Icon(Icons.Default.Download, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("حفظ MP4", color = BrandGreen)
                    }
                    OutlinedButton(
                        onClick = onShare,
                        border = BorderStroke(1.dp, BorderSubtle),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Icon(Icons.Default.Share, contentDescription = null, tint = TextPrimary, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("مشاركة", color = TextPrimary)
                    }
                    OutlinedButton(
                        onClick = onCopyCaption,
                        border = BorderStroke(1.dp, BorderSubtle),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Icon(Icons.Default.ContentCopy, contentDescription = null, tint = TextPrimary, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("نسخ الوصف", color = TextPrimary)
                    }
                    if (!job.scriptText.isNullOrBlank()) {
                        OutlinedButton(
                            onClick = onCopyScript,
                            border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.5f)),
                            shape = RoundedCornerShape(10.dp)
                        ) {
                            Icon(Icons.Default.Article, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text("نسخ السيناريو", color = BrandGreen)
                        }
                    }
                }
            }
        }

        if (job.status == JobStatus.FAILED) {
            Spacer(Modifier.height(10.dp))
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(Color(0xFF2B1212))
                    .padding(10.dp)
            ) {
                Text(
                    job.errorSummary ?: "فشل تصنيع الفيديو. تحقق من سجل Actions في GitHub.",
                    style = MaterialTheme.typography.bodySmall,
                    color = StatusError
                )
            }
        
            if (!job.htmlUrl.isNullOrBlank()) {
                val ctx = androidx.compose.ui.platform.LocalContext.current
                Spacer(Modifier.height(8.dp))
                OutlinedButton(
                    onClick = {
                        runCatching {
                            ctx.startActivity(
                                android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(job.htmlUrl))
                                    .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK)
                            )
                        }
                    },
                    border = BorderStroke(1.dp, BorderSubtle),
                    shape = RoundedCornerShape(10.dp)
                ) {
                    Text("فتح سجل العملية على GitHub", color = TextPrimary)
                }
            }
        }
    }
}

@Composable
private fun VideoPlayerDialog(videoPath: String, onDismiss: () -> Unit) {
    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth(0.92f)
                .clip(RoundedCornerShape(18.dp)),
            color = BgDark
        ) {
            Column(modifier = Modifier.padding(12.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("معاينة الريلز", style = MaterialTheme.typography.titleMedium, color = BrandGreen)
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "إغلاق", tint = TextPrimary)
                    }
                }
                AndroidView(
                    factory = { ctx ->
                        VideoView(ctx).apply {
                            setVideoPath(videoPath)
                            val mc = MediaController(ctx)
                            mc.setAnchorView(this)
                            setMediaController(mc)
                            setOnPreparedListener { mp ->
                                mp.isLooping = true
                                start()
                            }
                        }
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .aspectRatio(9f / 16f)
                        .clip(RoundedCornerShape(12.dp))
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun JobDetailsDialog(
    job: ReelJob,
    onDismiss: () -> Unit,
    onCopy: (String, String) -> Unit,
    onPlay: () -> Unit,
    onShare: () -> Unit,
    onCopyScript: () -> Unit
) {
    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.94f).clip(RoundedCornerShape(18.dp)),
            color = BgDark
        ) {
            Column(
                modifier = Modifier
                    .padding(14.dp)
                    .verticalScroll(rememberScrollState())
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("تفاصيل الريلز", style = MaterialTheme.typography.titleMedium, color = BrandGreen)
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "إغلاق", tint = TextPrimary)
                    }
                }
                Text(job.jobId, style = MaterialTheme.typography.bodySmall, color = TextSecondary)
                Spacer(Modifier.height(8.dp))
                Text("الحالة: " + job.status.arLabel, style = MaterialTheme.typography.bodyMedium, color = TextPrimary)
                if (job.status == JobStatus.DONE) JobBadgesView(job)
                Spacer(Modifier.height(10.dp))
                if (job.status == JobStatus.DONE) {
                    PostTextSection(job = job, compact = false, onCopy = onCopy)
                } else {
                    Text("العنوان: " + job.displayTitle, style = MaterialTheme.typography.titleMedium, color = BrandGreen)
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "سيظهر الوصف والهاشتاغات هنا تلقائيًا عند اكتمال الصنع.",
                        style = MaterialTheme.typography.bodySmall,
                        color = TextSecondary
                    )
                }
                if (!job.scriptText.isNullOrBlank()) {
                    Spacer(Modifier.height(10.dp))
                    Text("السيناريو", style = MaterialTheme.typography.labelLarge, color = TextSecondary)
                    Text(job.scriptText, style = MaterialTheme.typography.bodySmall, color = TextPrimary)
                }
                Spacer(Modifier.height(12.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (job.status == JobStatus.DONE) {
                        Button(
                            onClick = onPlay,
                            colors = ButtonDefaults.buttonColors(containerColor = BrandGreen, contentColor = BgDark),
                            shape = RoundedCornerShape(10.dp)
                        ) { Text("تشغيل") }
                        OutlinedButton(onClick = onShare, shape = RoundedCornerShape(10.dp)) { Text("مشاركة الفيديو + النص", color = TextPrimary) }
                    }
                    if (!job.scriptText.isNullOrBlank()) {
                        OutlinedButton(onClick = onCopyScript, shape = RoundedCornerShape(10.dp)) { Text("نسخ السيناريو", color = BrandGreen) }
                    }
                }
            }
        }
    }
}

private fun decodeSampled(path: String, reqWidth: Int): androidx.compose.ui.graphics.ImageBitmap? {
    if (!File(path).exists()) return null
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeFile(path, bounds)
    var sample = 1
    while (bounds.outWidth / (sample * 2) >= reqWidth) sample *= 2
    val opts = BitmapFactory.Options().apply { inSampleSize = sample }
    return BitmapFactory.decodeFile(path, opts)?.asImageBitmap()
}

@Composable
private fun VoiceBadgeView(job: ReelJob) {
    val badge = com.readersmix.reels.model.VoiceBadge.from(job.voiceEngine) ?: return
    val color = if (badge.isFallback) StatusWarn else BrandGreen
    Spacer(Modifier.height(10.dp))
    Column {
        Box(
            modifier = Modifier
                .clip(RoundedCornerShape(20.dp))
                .background(color.copy(alpha = 0.16f))
                .padding(horizontal = 10.dp, vertical = 4.dp)
        ) {
            Text(badge.label, style = MaterialTheme.typography.labelMedium, color = color, fontWeight = FontWeight.Bold)
        }
        if (badge.hint != null) {
            Spacer(Modifier.height(3.dp))
            Text(badge.hint, style = MaterialTheme.typography.bodySmall, color = TextSecondary)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun JobBadgesView(job: ReelJob) {
    val style = com.readersmix.reels.model.VisualStyle.find(job.visualStyle)
    if (style == null) {
        VoiceBadgeView(job)
        return
    }
    val voice = com.readersmix.reels.model.VoiceBadge.from(job.voiceEngine)
    val voiceColor = if (voice?.isFallback == true) StatusWarn else BrandGreen
    Spacer(Modifier.height(10.dp))
    Column {
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            if (voice != null) {
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(20.dp))
                        .background(voiceColor.copy(alpha = 0.16f))
                        .padding(horizontal = 10.dp, vertical = 4.dp)
                ) {
                    Text(voice.label, style = MaterialTheme.typography.labelMedium, color = voiceColor, fontWeight = FontWeight.Bold)
                }
            }
            Box(
                modifier = Modifier
                    .clip(RoundedCornerShape(20.dp))
                    .background(SurfaceElevated)
                    .padding(horizontal = 10.dp, vertical = 4.dp)
            ) {
                Text(style.arLabel, style = MaterialTheme.typography.labelMedium, color = TextPrimary)
            }
        }
        if (voice?.hint != null) {
            Spacer(Modifier.height(3.dp))
            Text(voice.hint, style = MaterialTheme.typography.bodySmall, color = TextSecondary)
        }
    }
}
