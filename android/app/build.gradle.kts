import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("app.cash.paparazzi")
}

// ---------------------------------------------------------------------------
// Release signing.
//
// 1. CI / environment variables (preferred on GitHub Actions):
//      RMR_KEYSTORE_FILE      absolute or relative path to the .jks file
//      RMR_KEYSTORE_PASSWORD  keystore password
//      RMR_KEY_ALIAS          key alias
//      RMR_KEY_PASSWORD       key password
// 2. Local fallback: keystore.properties (never committed), looked up at
//      android/keystore/keystore.properties
//      <parent of android>/keystore/keystore.properties   (original local layout)
//    with keys: storeFile, storePassword, keyAlias, keyPassword.
//    A relative storeFile is resolved next to keystore.properties.
//
// If neither source is available the release build stays UNSIGNED
// (app-release-unsigned.apk), which is what pull-request CI builds.
// No password or keystore is stored in this repository.
// ---------------------------------------------------------------------------
fun envValue(name: String): String? = System.getenv(name)?.trim()?.takeIf { it.isNotEmpty() }

val envKeystoreFile = envValue("RMR_KEYSTORE_FILE")
val envKeystorePassword = envValue("RMR_KEYSTORE_PASSWORD")
val envKeyAlias = envValue("RMR_KEY_ALIAS")
val envKeyPassword = envValue("RMR_KEY_PASSWORD")
val envSigningRequested = listOf(envKeystoreFile, envKeystorePassword, envKeyAlias, envKeyPassword).any { it != null }

data class SigningMaterial(
    val storeFile: File,
    val storePassword: String,
    val keyAlias: String,
    val keyPassword: String,
    val source: String,
)

val signingMaterial: SigningMaterial? = if (envSigningRequested) {
    val missing = listOf(
        "RMR_KEYSTORE_FILE" to envKeystoreFile,
        "RMR_KEYSTORE_PASSWORD" to envKeystorePassword,
        "RMR_KEY_ALIAS" to envKeyAlias,
        "RMR_KEY_PASSWORD" to envKeyPassword,
    ).filter { it.second == null }.map { it.first }
    if (missing.isNotEmpty()) {
        throw GradleException("Release signing from environment is incomplete; missing: " + missing.joinToString(", "))
    }
    val f = File(envKeystoreFile!!).let { if (it.isAbsolute) it else rootProject.file(envKeystoreFile) }
    if (!f.isFile) {
        throw GradleException("RMR_KEYSTORE_FILE does not point to an existing file")
    }
    SigningMaterial(f, envKeystorePassword!!, envKeyAlias!!, envKeyPassword!!, "environment")
} else {
    val propsFile = listOf(
        rootProject.file("keystore/keystore.properties"),
        rootProject.file("../keystore/keystore.properties"),
    ).firstOrNull { it.isFile }
    if (propsFile == null) {
        null
    } else {
        val props = Properties().apply { propsFile.inputStream().use { load(it) } }
        val sf = props.getProperty("storeFile")?.trim()?.takeIf { it.isNotEmpty() }
        if (sf == null) {
            null
        } else {
            val f = File(sf).let { if (it.isAbsolute) it else File(propsFile.parentFile, sf) }
            SigningMaterial(
                f,
                props.getProperty("storePassword") ?: "",
                props.getProperty("keyAlias") ?: "",
                props.getProperty("keyPassword") ?: "",
                "keystore.properties",
            )
        }
    }
}

android {
    namespace = "com.readersmix.reels"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.readersmix.reels"
        minSdk = 24
        targetSdk = 34
        versionCode = 10
        versionName = "1.8.0"

        vectorDrawables {
            useSupportLibrary = true
        }
    }

    signingConfigs {
        if (signingMaterial != null) {
            create("release") {
                storeFile = signingMaterial.storeFile
                storePassword = signingMaterial.storePassword
                keyAlias = signingMaterial.keyAlias
                keyPassword = signingMaterial.keyPassword
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            isShrinkResources = false
            signingConfig = if (signingMaterial != null) signingConfigs.getByName("release") else null
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
        debug {
            applicationIdSuffix = ".debug"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.14"
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.4")
    implementation("androidx.activity:activity-compose:1.9.1")

    val composeBom = platform("androidx.compose:compose-bom:2024.06.00")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")

    implementation("androidx.security:security-crypto:1.1.0-alpha06")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
