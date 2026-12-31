package com.readersmix.reels

import com.readersmix.reels.data.EncryptedSettings
import com.readersmix.reels.data.SecureSettingsBackend
import com.readersmix.reels.data.SecureSettingsController
import com.readersmix.reels.data.SecureStorageException
import com.readersmix.reels.model.GitHubSettings
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.File

class SecureSettingsControllerTest {

    private class FakeBackend : SecureSettingsBackend {
        val encrypted = mutableMapOf<String, String>()
        var legacy: MutableMap<String, String>? = null
        var failOpens = 0
        var permanentFailure = false
        var failReads = false
        var failWrites = false
        var failReset = false
        var failLegacyDelete = false
        var legacyReadFails = false
        var opens = 0
        var resets = 0
        var legacyDeletes = 0

        override fun openEncrypted(): EncryptedSettings {
            opens++
            if (permanentFailure) throw SecurityException("keystore unavailable")
            if (failOpens > 0) {
                failOpens--
                throw SecurityException("corrupted")
            }
            return object : EncryptedSettings {
                override fun get(key: String): String? {
                    if (failReads) throw SecurityException("cannot decrypt")
                    return encrypted[key]
                }

                override fun putAll(values: Map<String, String>) {
                    if (failWrites) throw SecurityException("cannot encrypt")
                    encrypted.putAll(values)
                }
            }
        }

        override fun resetEncrypted() {
            resets++
            if (failReset) throw SecurityException("reset failed")
            encrypted.clear()
            failReads = false
        }

        override fun legacyExists(): Boolean = legacy != null
        override fun readLegacy(): Map<String, String> {
            if (legacyReadFails) throw IllegalStateException("unreadable legacy file")
            return legacy?.toMap() ?: emptyMap()
        }

        override fun deleteLegacy() {
            legacyDeletes++
            if (failLegacyDelete) throw IllegalStateException("delete failed")
            legacy = null
        }
    }

    private val settings = GitHubSettings(
        username = " owner ",
        repo = "readersmix-reels",
        branch = "",
        token = " test-token "
    )

    @Test fun savesAndLoadsEncryptedSettingsWithoutReset() {
        val b = FakeBackend()
        val c = SecureSettingsController(b)
        c.save(settings)
        val loaded = c.load()
        assertEquals("test-token", loaded.token)
        assertEquals("owner", loaded.username)
        assertEquals("main", loaded.branch)
        assertEquals("test-token", b.encrypted["gh_token"])
        assertEquals(0, b.resets)
        assertNull(b.legacy)
        assertNull(c.lastError)
    }

    @Test fun corruptedStorageIsResetOnceAndRecreated() {
        val b = FakeBackend()
        b.encrypted["gh_token"] = "old"
        b.failOpens = 1
        val c = SecureSettingsController(b)
        val loaded = c.load()
        assertEquals(1, b.resets)
        assertEquals(2, b.opens)
        assertEquals("", loaded.token)
        assertNull(c.lastError)
        c.save(settings)
        assertEquals("test-token", c.load().token)
        assertEquals(1, b.resets)
    }

    @Test fun decryptionFailureRecoversEncryptedStorage() {
        val b = FakeBackend()
        val c = SecureSettingsController(b)
        c.save(settings)
        b.failReads = true
        assertEquals("", c.load().token)
        assertEquals(1, b.resets)
        assertNull(c.lastError)
    }

    @Test fun writeFailureRecoversAndSavesEncrypted() {
        val b = FakeBackend()
        b.failOpens = 1
        val c = SecureSettingsController(b)
        c.save(settings)
        assertEquals(1, b.resets)
        assertEquals("test-token", b.encrypted["gh_token"])
        assertNull(b.legacy)
    }

    @Test fun persistentFailureDoesNotCrashAndSavingReportsArabicError() {
        val b = FakeBackend()
        b.permanentFailure = true
        val c = SecureSettingsController(b)

        val loaded = c.load()
        assertFalse(loaded.isConfigured)
        assertEquals("", loaded.token)
        assertEquals(SecureStorageException.MESSAGE, c.lastError)
        assertEquals(1, b.resets)
        assertEquals(2, b.opens)

        try {
            c.save(settings)
            fail("Saving must fail when encrypted storage is unavailable")
        } catch (e: SecureStorageException) {
            assertEquals(SecureStorageException.MESSAGE, e.message)
            assertTrue(e.message!!.contains("مشفّر"))
            assertTrue(e.message!!.contains("امسح بيانات التطبيق"))
        }
        assertEquals(1, b.resets)
        assertTrue(b.encrypted.isEmpty())
        assertNull(b.legacy)
    }

    @Test fun failedResetMakesSavingFail() {
        val b = FakeBackend()
        b.failOpens = 1
        b.failReset = true
        val c = SecureSettingsController(b)
        try {
            c.save(settings)
            fail("Saving must fail")
        } catch (_: SecureStorageException) {
        }
        assertEquals(1, b.resets)
        assertNull(b.legacy)
        assertTrue(b.encrypted.isEmpty())
    }

    @Test fun savingCanSucceedLaterIfEncryptionBecomesAvailableAgain() {
        val b = FakeBackend()
        b.permanentFailure = true
        val c = SecureSettingsController(b)
        c.load()
        b.permanentFailure = false
        c.save(settings)
        assertNull(c.lastError)
        assertEquals("test-token", c.load().token)
    }

    @Test fun legacyPlaintextSettingsAreMigratedAndDeleted() {
        val b = FakeBackend()
        b.legacy = mutableMapOf(
            "gh_username" to "owner",
            "gh_repo" to "readersmix-reels",
            "gh_branch" to "main",
            "gh_token" to "legacy-token"
        )
        val c = SecureSettingsController(b)
        assertNull(b.legacy)
        assertEquals("legacy-token", b.encrypted["gh_token"])
        assertEquals("owner", c.load().username)
        assertEquals("legacy-token", c.load().token)
    }

    @Test fun legacyTokenIsMigratedAfterEncryptedStorageRecovery() {
        val b = FakeBackend()
        b.failOpens = 1
        b.legacy = mutableMapOf("gh_token" to "legacy-token")
        val c = SecureSettingsController(b)
        assertEquals(1, b.resets)
        assertNull(b.legacy)
        assertEquals("legacy-token", c.load().token)
    }

    @Test fun existingEncryptedTokenIsKeptAndLegacyFileDeleted() {
        val b = FakeBackend()
        b.encrypted["gh_token"] = "encrypted-token"
        b.legacy = mutableMapOf("gh_token" to "legacy-token")
        val c = SecureSettingsController(b)
        assertNull(b.legacy)
        assertEquals("encrypted-token", c.load().token)
    }

    @Test fun legacyFileIsDeletedWhenEncryptionIsUnavailable() {
        val b = FakeBackend()
        b.permanentFailure = true
        b.legacy = mutableMapOf("gh_token" to "legacy-token")
        val c = SecureSettingsController(b)
        assertNull(b.legacy)
        assertTrue(b.encrypted.isEmpty())
        assertEquals("", c.load().token)
    }

    @Test fun unreadableLegacyFileIsDeleted() {
        val b = FakeBackend()
        b.legacy = mutableMapOf("gh_token" to "legacy-token")
        b.legacyReadFails = true
        val c = SecureSettingsController(b)
        assertNull(b.legacy)
        assertEquals("", c.load().token)
    }

    @Test fun failedLegacyMigrationWriteDeletesLegacyWithoutPlaintextFallback() {
        val b = FakeBackend()
        b.failWrites = true
        b.legacy = mutableMapOf("gh_token" to "legacy-token")
        val c = SecureSettingsController(b)
        assertNull(b.legacy)
        assertEquals("", c.load().token)
        try {
            c.save(settings)
            fail("Saving must fail")
        } catch (_: SecureStorageException) {
        }
        assertNull(b.legacy)
    }

    @Test fun migrationFailureRemainsVisibleUntilSuccessfulSave() {
        val b = FakeBackend()
        b.legacy = mutableMapOf("gh_token" to "legacy-token")
        b.failWrites = true
        val c = SecureSettingsController(b)
        assertNull(b.legacy)
        assertEquals("", c.load().token)
        assertEquals(SecureSettingsController.MIGRATION_ERROR, c.lastError)
        c.load()
        assertEquals(SecureSettingsController.MIGRATION_ERROR, c.lastError)
        b.failWrites = false
        c.save(settings)
        assertNull(c.lastError)
        assertEquals("test-token", c.load().token)
    }

    @Test fun failedLegacyDeletionIsRetried() {
        val b = FakeBackend()
        b.legacy = mutableMapOf("gh_token" to "legacy-token")
        b.failLegacyDelete = true
        val c = SecureSettingsController(b)
        assertTrue(b.legacy != null)
        b.failLegacyDelete = false
        assertEquals("legacy-token", c.load().token)
        assertNull(b.legacy)
        assertEquals(2, b.legacyDeletes)
    }

    @Test fun androidBackendWritesCredentialsOnlyThroughEncryptedPreferences() {
        val dir = listOf(
            File("src/main/java/com/readersmix/reels/data"),
            File("app/src/main/java/com/readersmix/reels/data")
        ).first { it.isDirectory }
        val controller = File(dir, "SecureSettingsController.kt").readText()
        val store = File(dir, "SecurePrefsStore.kt").readText()
        assertTrue(controller.contains("EncryptedSharedPreferences.create("))
        assertTrue(controller.contains("deleteEntry(MasterKey.DEFAULT_MASTER_KEY_ALIAS)"))
        assertTrue(controller.contains("deleteSharedPreferences"))
        assertFalse(store.contains("readersmix_fallback_prefs"))
        // The only plain-preference writes in the backend clear a file before deleting it.
        assertFalse(controller.contains(".putString(\"gh_token\""))
        assertFalse(controller.contains("getSharedPreferences(LEGACY_PREFS, Context.MODE_PRIVATE).edit()"))
    }
}
