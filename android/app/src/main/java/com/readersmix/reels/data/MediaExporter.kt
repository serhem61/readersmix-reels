package com.readersmix.reels.data

import android.Manifest
import android.content.ClipData
import android.content.pm.PackageManager
import android.media.MediaScannerConnection
import android.net.Uri
import androidx.core.content.ContextCompat
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.core.content.FileProvider
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream

object MediaExporter {

    fun saveVideoToGallery(context: Context, sourceFile: File, displayName: String): Result<String> =
        saveVideoToGalleryUri(context, sourceFile, displayName).map { it.message + "/" + (if (displayName.endsWith(".mp4")) displayName else "$displayName.mp4") }

    data class GallerySave(val uri: Uri, val message: String)

    fun hasLegacyStoragePermission(context: Context): Boolean =
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q ||
            ContextCompat.checkSelfPermission(context, Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED

    /**
     * Saves [sourceFile] into the phone gallery (Movies/ReadersMix) and returns the MediaStore
     * content URI, so it can be opened/shared later. No permission needed on Android 10+.
     */
    fun saveVideoToGalleryUri(context: Context, sourceFile: File, displayName: String): Result<GallerySave> {
        val safeName = if (displayName.endsWith(".mp4")) displayName else "$displayName.mp4"
        if (!hasLegacyStoragePermission(context)) {
            return Result.failure(SecurityException("يلزم إذن التخزين لحفظ الفيديو في المعرض على هذا الإصدار من أندرويد."))
        }
        val resolver = context.contentResolver
        var inserted: Uri? = null
        return try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val values = ContentValues().apply {
                    put(MediaStore.Video.Media.DISPLAY_NAME, safeName)
                    put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
                    put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/ReadersMix")
                    put(MediaStore.Video.Media.IS_PENDING, 1)
                }
                val uri = resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values)
                    ?: return Result.failure(RuntimeException("تعذر إنشاء ملف الفيديو في المعرض"))
                inserted = uri
                val out = resolver.openOutputStream(uri)
                    ?: throw RuntimeException("تعذر فتح ملف المعرض للكتابة")
                out.use { o -> FileInputStream(sourceFile).use { it.copyTo(o) } }
                values.clear()
                values.put(MediaStore.Video.Media.IS_PENDING, 0)
                resolver.update(uri, values, null, null)
                Result.success(GallerySave(uri, "تم الحفظ في Movies/ReadersMix"))
            } else {
                @Suppress("DEPRECATION")
                val dir = File(
                    Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES),
                    "ReadersMix"
                )
                if (!dir.exists()) dir.mkdirs()
                var dest = File(dir, safeName)
                var n = 1
                val base = safeName.removeSuffix(".mp4")
                while (dest.exists()) {
                    dest = File(dir, "$base-$n.mp4")
                    n++
                }
                FileInputStream(sourceFile).use { inp ->
                    FileOutputStream(dest).use { out -> inp.copyTo(out) }
                }
                @Suppress("DEPRECATION")
                val values = ContentValues().apply {
                    put(MediaStore.Video.Media.DISPLAY_NAME, dest.name)
                    put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
                    put(MediaStore.Video.Media.DATA, dest.absolutePath)
                    put(MediaStore.Video.Media.SIZE, dest.length())
                }
                val uri = runCatching { resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values) }.getOrNull()
                MediaScannerConnection.scanFile(context, arrayOf(dest.absolutePath), arrayOf("video/mp4"), null)
                Result.success(GallerySave(uri ?: Uri.fromFile(dest), "تم الحفظ في Movies/ReadersMix"))
            }
        } catch (e: Exception) {
            inserted?.let { runCatching { resolver.delete(it, null, null) } }
            Result.failure(RuntimeException("فشل حفظ الفيديو في المعرض: ${e.localizedMessage ?: e.javaClass.simpleName}"))
        }
    }

    /** True if the gallery item still exists (user may have deleted it). */
    fun galleryItemExists(context: Context, uriString: String?): Boolean {
        if (uriString.isNullOrBlank()) return false
        val uri = Uri.parse(uriString)
        if (uri.scheme == "file") return uri.path?.let { File(it).exists() } ?: false
        return try {
            context.contentResolver.openAssetFileDescriptor(uri, "r")?.use { true } ?: false
        } catch (_: Exception) {
            false
        }
    }

    fun viewVideoIntent(uri: Uri): Intent = Intent(Intent.ACTION_VIEW).apply {
        setDataAndType(uri, "video/mp4")
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    fun playVideoUri(context: Context, uri: Uri): Boolean = try {
        context.startActivity(viewVideoIntent(uri))
        true
    } catch (_: Exception) {
        false
    }

    fun shareVideoUri(context: Context, uri: Uri, caption: String?) {
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "video/mp4"
            putExtra(Intent.EXTRA_STREAM, uri)
            clipData = ClipData.newRawUri("video", uri)
            if (!caption.isNullOrBlank()) putExtra(Intent.EXTRA_TEXT, caption)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(Intent.createChooser(intent, "مشاركة الريلز").apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        })
    }

    fun shareVideo(context: Context, cachedMp4: File, caption: String?) {
        val uri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            cachedMp4
        )
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "video/mp4"
            putExtra(Intent.EXTRA_STREAM, uri)
            if (!caption.isNullOrBlank()) {
                putExtra(Intent.EXTRA_TEXT, caption)
                putExtra(Intent.EXTRA_TITLE, caption.lines().firstOrNull().orEmpty())
            }
            clipData = ClipData.newUri(context.contentResolver, "video", uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(Intent.createChooser(intent, "مشاركة الريلز").apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        })
    }

    fun copyToClipboard(context: Context, label: String, text: String) {
        val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText(label, text))
    }
}
