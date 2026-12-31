package com.readersmix.reels.work

import android.content.BroadcastReceiver
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.widget.Toast
import com.readersmix.reels.data.SecurePrefsStore
import com.readersmix.reels.model.PostTextParser

/** Handles the "نسخ الكابشن" action on the "video ready" notification. */
class CopyCaptionReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val jobId = intent.getStringExtra(EXTRA_JOB_ID) ?: return
        val job = SecurePrefsStore(context.applicationContext).findJob(jobId) ?: return
        val post = PostTextParser.parse(job.captionText, null, null, job.scriptText, job.displayTitle)
        val text = (if (post.isPack) post else post.copy(
            title = job.postTitle ?: post.title,
            hashtags = job.hashtags.ifEmpty { post.hashtags }
        )).copyAllText().ifBlank { job.captionText.orEmpty() }
        if (text.isBlank()) {
            Toast.makeText(context, "لا يوجد كابشن محفوظ لهذا الريلز.", Toast.LENGTH_SHORT).show()
            return
        }
        val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("Readers Mix Caption", text))
        Toast.makeText(context, "تم نسخ العنوان والكابشن والهاشتاغات ✅", Toast.LENGTH_SHORT).show()
    }

    companion object {
        const val EXTRA_JOB_ID = "job_id"
    }
}
