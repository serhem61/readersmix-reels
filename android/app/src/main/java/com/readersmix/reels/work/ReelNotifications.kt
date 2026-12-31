package com.readersmix.reels.work

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.ForegroundInfo
import com.readersmix.reels.MainActivity
import com.readersmix.reels.R
import com.readersmix.reels.data.MediaExporter
import com.readersmix.reels.model.JobStatus
import com.readersmix.reels.model.ReelJob
import com.readersmix.reels.model.postText

object ReelNotifications {
    const val CHANNEL_PROGRESS = "reel_progress"
    const val CHANNEL_RESULT = "reel_result"
    const val EXTRA_OPEN_JOBS = "open_jobs_tab"
    const val EXTRA_PLAY_JOB = "play_job_id"

    fun ensureChannels(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val nm = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL_PROGRESS, "متابعة تصنيع الريلز", NotificationManager.IMPORTANCE_LOW).apply {
                description = "إشعار مستمر أثناء تصنيع الفيديو وتنزيله"
                setShowBadge(false)
            }
        )
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL_RESULT, "اكتمال الريلز", NotificationManager.IMPORTANCE_HIGH).apply {
                description = "تنبيه عند جاهزية الفيديو في المعرض أو عند فشل التصنيع"
            }
        )
    }

    private fun notifId(jobId: String, offset: Int) = (jobId.hashCode() and 0x0FFFFFFF) * 2 + offset

    fun progressId(jobId: String) = notifId(jobId, 1000)
    private fun resultId(jobId: String) = notifId(jobId, 1001)

    private fun piFlags() = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE

    private fun openAppIntent(context: Context, jobId: String?, play: Boolean): PendingIntent {
        val intent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(EXTRA_OPEN_JOBS, true)
            if (play && jobId != null) putExtra(EXTRA_PLAY_JOB, jobId)
        }
        return PendingIntent.getActivity(context, (jobId ?: "app").hashCode() + if (play) 1 else 0, intent, piFlags())
    }

    fun progressText(status: JobStatus): String = when (status) {
        JobStatus.QUEUED -> "في الطابور"
        JobStatus.IN_PROGRESS -> "جاري الصنع"
        JobStatus.DOWNLOADING -> "جاري التنزيل"
        JobStatus.DONE -> "تم"
        JobStatus.FAILED -> "فشل"
    }

    fun buildProgress(context: Context, job: ReelJob): Notification {
        ensureChannels(context)
        val text = progressText(job.status)
        return NotificationCompat.Builder(context, CHANNEL_PROGRESS)
            .setSmallIcon(R.drawable.ic_stat_reel)
            .setContentTitle("ريلز: " + job.title)
            .setContentText("$text… يمكنك إغلاق التطبيق، سيصلك الفيديو تلقائيًا")
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setProgress(0, 0, true)
            .setCategory(NotificationCompat.CATEGORY_PROGRESS)
            .setContentIntent(openAppIntent(context, job.jobId, play = false))
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .build()
    }

    fun foregroundInfo(context: Context, job: ReelJob): ForegroundInfo {
        val n = buildProgress(context, job)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(progressId(job.jobId), n, android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(progressId(job.jobId), n)
        }
    }

    private fun canPost(context: Context): Boolean =
        NotificationManagerCompat.from(context).areNotificationsEnabled()

    fun updateProgress(context: Context, job: ReelJob) {
        if (!canPost(context)) return
        try {
            NotificationManagerCompat.from(context).notify(progressId(job.jobId), buildProgress(context, job))
        } catch (_: SecurityException) {
        }
    }

    fun cancelProgress(context: Context, jobId: String) {
        NotificationManagerCompat.from(context).cancel(progressId(jobId))
    }

    /** "الفيديو جاهز في المعرض" — tapping plays the saved video. */
    fun notifyDone(context: Context, job: ReelJob, savedToGallery: Boolean) {
        cancelProgress(context, job.jobId)
        if (!canPost(context)) return
        ensureChannels(context)
        val galleryUri = job.galleryUri?.let { Uri.parse(it) }
        val contentIntent: PendingIntent = if (savedToGallery && galleryUri != null && galleryUri.scheme == "content") {
            val view = MediaExporter.viewVideoIntent(galleryUri)
            PendingIntent.getActivity(context, resultId(job.jobId), view, piFlags())
        } else {
            openAppIntent(context, job.jobId, play = true)
        }
        val headline = if (savedToGallery) "الفيديو جاهز في المعرض" else "الفيديو جاهز"
        val postTitle = job.displayTitle
        val tags = job.hashtags.take(4).joinToString(" ")
        val where = if (savedToGallery) "محفوظ في Movies/ReadersMix. اضغط للتشغيل." else "جاهز داخل التطبيق. افتح التطبيق لحفظه في المعرض."
        val voice = com.readersmix.reels.model.VoiceBadge.from(job.voiceEngine)
        val text = "العنوان: " + postTitle + (voice?.let { " • " + it.fullText } ?: "")
        val big = buildString {
            append("العنوان: ").append(postTitle).append("\n")
            if (voice != null) append(voice.fullText).append("\n")
            if (tags.isNotBlank()) append(tags).append("\n")
            append(where)
        }
        val b = NotificationCompat.Builder(context, CHANNEL_RESULT)
            .setSmallIcon(R.drawable.ic_stat_reel)
            .setContentTitle(headline)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().setBigContentTitle(headline).bigText(big))
            .setSubText(if (tags.isNotBlank()) tags else null)
            .setAutoCancel(true)
            .setContentIntent(contentIntent)
            .setCategory(NotificationCompat.CATEGORY_STATUS)
            .addAction(0, "تشغيل", contentIntent)
        val localFile = job.localMp4Path?.let { java.io.File(it) }
        if (localFile != null && localFile.exists()) {
            val shareUri = androidx.core.content.FileProvider.getUriForFile(context, context.packageName + ".fileprovider", localFile)
            val share = Intent(Intent.ACTION_SEND).apply {
                type = "video/mp4"
                putExtra(Intent.EXTRA_STREAM, shareUri)
                job.postText().fullText().takeIf { it.isNotBlank() }?.let { putExtra(Intent.EXTRA_TEXT, it) }
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            val chooser = Intent.createChooser(share, "مشاركة الريلز").apply { addFlags(Intent.FLAG_ACTIVITY_NEW_TASK) }
            b.addAction(0, "مشاركة", PendingIntent.getActivity(context, resultId(job.jobId) + 7, chooser, piFlags()))
        }
        if (!job.captionText.isNullOrBlank() || !job.postTitle.isNullOrBlank()) {
            val copy = Intent(context, CopyCaptionReceiver::class.java).putExtra(CopyCaptionReceiver.EXTRA_JOB_ID, job.jobId)
            b.addAction(0, "نسخ الكابشن", PendingIntent.getBroadcast(context, resultId(job.jobId) + 11, copy, piFlags()))
        }
        try {
            NotificationManagerCompat.from(context).notify(resultId(job.jobId), b.build())
        } catch (_: SecurityException) {
        }
    }

    fun notifyFailed(context: Context, job: ReelJob) {
        cancelProgress(context, job.jobId)
        if (!canPost(context)) return
        ensureChannels(context)
        val runUrl = job.htmlUrl
        val contentIntent = if (!runUrl.isNullOrBlank()) {
            PendingIntent.getActivity(
                context, resultId(job.jobId),
                Intent(Intent.ACTION_VIEW, Uri.parse(runUrl)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                piFlags()
            )
        } else {
            openAppIntent(context, job.jobId, play = false)
        }
        val text = (job.errorSummary ?: "فشل تصنيع الفيديو.") + if (!runUrl.isNullOrBlank()) "\nاضغط لفتح سجل العملية على GitHub." else ""
        val b = NotificationCompat.Builder(context, CHANNEL_RESULT)
            .setSmallIcon(R.drawable.ic_stat_reel)
            .setContentTitle("فشل تصنيع الريلز")
            .setContentText("«" + job.title + "»: " + (job.errorSummary ?: "فشل تصنيع الفيديو."))
            .setStyle(NotificationCompat.BigTextStyle().bigText("«" + job.title + "»\n" + text))
            .setAutoCancel(true)
            .setContentIntent(contentIntent)
        if (!runUrl.isNullOrBlank()) {
            b.addAction(
                0, "فتح السجل على GitHub",
                PendingIntent.getActivity(context, resultId(job.jobId) + 9, Intent(Intent.ACTION_VIEW, Uri.parse(runUrl)), piFlags())
            )
        }
        if (!job.captionText.isNullOrBlank() || !job.postTitle.isNullOrBlank()) {
            val copy = Intent(context, CopyCaptionReceiver::class.java).putExtra(CopyCaptionReceiver.EXTRA_JOB_ID, job.jobId)
            b.addAction(0, "نسخ الكابشن", PendingIntent.getBroadcast(context, resultId(job.jobId) + 11, copy, piFlags()))
        }
        try {
            NotificationManagerCompat.from(context).notify(resultId(job.jobId), b.build())
        } catch (_: SecurityException) {
        }
    }
}
