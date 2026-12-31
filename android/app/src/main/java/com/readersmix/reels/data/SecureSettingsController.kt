package com.readersmix.reels.data

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.readersmix.reels.model.GitHubSettings
import java.io.File
import java.io.IOException
import java.security.KeyStore

/** Raised when GitHub settings cannot be saved in encrypted storage. The token is never saved elsewhere. */
class SecureStorageException : Exception(MESSAGE) {
    companion object {
        const val MESSAGE =
            "تعذّر استخدام التخزين المشفّر، ولن يحفظ التطبيق رمز GitHub بدون تشفير. " +
            "أعد تشغيل التطبيق، وإذا استمرت المشكلة فامسح بيانات التطبيق من إعدادات الهاتف " +
            "← التطبيقات ← Readers Mix Reels ← التخزين ← مسح البيانات، ثم أدخل الرمز من جديد."
    }
}

internal interface EncryptedSettings {
    fun get(key: String): String?
    fun putAll(values: Map<String, String>)
}

internal interface SecureSettingsBackend {
    fun openEncrypted(): EncryptedSettings
    /** Deletes the encrypted preferences file and its master key. */
    fun resetEncrypted()
    fun legacyExists(): Boolean
    fun readLegacy(): Map<String, String>
    fun deleteLegacy()
}

/** Stores GitHub credentials only in encrypted storage. There is no unencrypted fallback. */
internal class SecureSettingsController(private val backend: SecureSettingsBackend) {

    private var storage: EncryptedSettings? = null
    private var recoveryUsed = false
    private var legacyCleanupPending = false
    private var legacyMigrationFailed = false

    @Volatile
    var lastError: String? = null
        private set

    init {
        synchronized(this) { migrateLegacy() }
    }

    private fun open(): EncryptedSettings {
        val opened = backend.openEncrypted()
        // Corrupted values may only surface when they are decrypted.
        KEYS.forEach { opened.get(it) }
        storage = opened
        return opened
    }

    private fun <T> execute(operation: (EncryptedSettings) -> T): T {
        try {
            return operation(storage ?: open())
        } catch (_: Exception) {
            storage = null
        }
        if (!recoveryUsed) {
            recoveryUsed = true
            try {
                backend.resetEncrypted()
                return operation(open())
            } catch (_: Exception) {
                storage = null
            }
        }
        throw SecureStorageException()
    }

    private fun read(s: EncryptedSettings): GitHubSettings = GitHubSettings(
        username = s.get("gh_username") ?: "",
        repo = s.get("gh_repo") ?: "readersmix-reels",
        branch = s.get("gh_branch") ?: "main",
        token = s.get("gh_token") ?: ""
    )

    @Synchronized
    fun load(): GitHubSettings {
        retryLegacyCleanup()
        return try {
            val settings = execute { read(it) }
            lastError = if (legacyMigrationFailed && settings.token.isBlank()) MIGRATION_ERROR else null
            settings
        } catch (_: Exception) {
            lastError = SecureStorageException.MESSAGE
            GitHubSettings()
        }
    }

    @Synchronized
    fun save(settings: GitHubSettings) {
        retryLegacyCleanup()
        val values = mapOf(
            "gh_username" to settings.username.trim(),
            "gh_repo" to settings.repo.trim(),
            "gh_branch" to settings.branch.trim().ifEmpty { "main" },
            "gh_token" to settings.token.trim()
        )
        try {
            execute { it.putAll(values) }
            legacyMigrationFailed = false
            lastError = null
        } catch (_: Exception) {
            lastError = SecureStorageException.MESSAGE
            throw SecureStorageException()
        }
    }

    private fun migrateLegacy() {
        try {
            if (!backend.legacyExists()) return
            legacyCleanupPending = true
            try {
                val legacy = backend.readLegacy()
                if (legacy.isNotEmpty()) {
                    execute { s ->
                        val encryptedToken = s.get("gh_token").orEmpty()
                        // Keep an existing encrypted token; otherwise move the old settings in.
                        if (encryptedToken.isBlank()) {
                            val values = KEYS.mapNotNull { k -> legacy[k]?.let { k to it } }.toMap()
                            if (values.isNotEmpty()) s.putAll(values)
                        }
                    }
                }
            } catch (_: Exception) {
                // Never retain plaintext credentials, but tell the user to re-enter them.
                legacyMigrationFailed = true
                lastError = MIGRATION_ERROR
            }
        } catch (_: Exception) {
            // Do not crash while starting the app.
        } finally {
            retryLegacyCleanup()
        }
    }

    private fun retryLegacyCleanup() {
        if (!legacyCleanupPending) return
        try {
            backend.deleteLegacy()
            legacyCleanupPending = false
        } catch (_: Exception) {
            // Retried on the next load or save.
        }
    }

    companion object {
        const val MIGRATION_ERROR = "تعذّر نقل إعدادات GitHub القديمة إلى التخزين المشفّر. لن يعتمد التطبيق على التخزين القديم؛ أعد إدخال رمز GitHub واحفظه."
        val KEYS = listOf("gh_username", "gh_repo", "gh_branch", "gh_token")
    }
}

internal class AndroidSecureSettingsBackend(context: Context) : SecureSettingsBackend {
    private val context: Context = context.applicationContext ?: context

    override fun openEncrypted(): EncryptedSettings {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        val prefs = EncryptedSharedPreferences.create(
            context,
            SECURE_PREFS,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
        )
        return object : EncryptedSettings {
            override fun get(key: String): String? = prefs.getString(key, null)

            override fun putAll(values: Map<String, String>) {
                val editor = prefs.edit()
                values.forEach { (key, value) -> editor.putString(key, value) }
                if (!editor.commit()) throw IOException("Encrypted settings write failed")
            }
        }
    }

    override fun resetEncrypted() {
        var failure: Exception? = null
        try {
            deletePrefs(SECURE_PREFS)
        } catch (e: Exception) {
            failure = e
        }
        try {
            val keyStore = KeyStore.getInstance("AndroidKeyStore")
            keyStore.load(null)
            if (keyStore.containsAlias(MasterKey.DEFAULT_MASTER_KEY_ALIAS)) {
                keyStore.deleteEntry(MasterKey.DEFAULT_MASTER_KEY_ALIAS)
            }
        } catch (e: Exception) {
            failure = e
        }
        if (failure != null) throw failure
    }

    private fun prefsDir(): File = File(context.applicationInfo.dataDir, "shared_prefs")

    override fun legacyExists(): Boolean {
        val dir = prefsDir()
        return File(dir, "$LEGACY_PREFS.xml").exists() || File(dir, "$LEGACY_PREFS.xml.bak").exists()
    }

    /** Read-only access to the old unencrypted file, used solely for migration. */
    override fun readLegacy(): Map<String, String> {
        val all = context.getSharedPreferences(LEGACY_PREFS, Context.MODE_PRIVATE).all
        return SecureSettingsController.KEYS.mapNotNull { key ->
            (all[key] as? String)?.let { key to it }
        }.toMap()
    }

    override fun deleteLegacy() = deletePrefs(LEGACY_PREFS)

    private fun deletePrefs(name: String) {
        try {
            context.getSharedPreferences(name, Context.MODE_PRIVATE).edit().clear().commit()
        } catch (_: Exception) {
            // Still try to delete the file itself.
        }
        try {
            context.deleteSharedPreferences(name)
        } catch (_: Exception) {
            // Fall through to direct file deletion.
        }
        val dir = prefsDir()
        for (suffix in listOf(".xml", ".xml.bak")) {
            val file = File(dir, name + suffix)
            if (file.exists() && !file.delete() && file.exists()) {
                throw IOException("Could not delete preferences file")
            }
        }
    }

    companion object {
        const val SECURE_PREFS = "readersmix_secure_prefs"
        const val LEGACY_PREFS = "readersmix_fallback_prefs"
    }
}
