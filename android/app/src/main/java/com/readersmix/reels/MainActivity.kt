package com.readersmix.reels

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import com.readersmix.reels.work.ReelNotifications
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AddCircle
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.VideoLibrary
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.unit.dp
import com.readersmix.reels.ui.BgDark
import com.readersmix.reels.ui.BgDeepGreen
import com.readersmix.reels.ui.BrandGreen
import com.readersmix.reels.ui.JobsScreen
import com.readersmix.reels.ui.MainViewModel
import com.readersmix.reels.ui.NewReelScreen
import com.readersmix.reels.ui.ReadersMixLogoMark
import com.readersmix.reels.ui.ReadersMixTheme
import com.readersmix.reels.ui.SettingsScreen
import com.readersmix.reels.ui.SurfaceCard
import com.readersmix.reels.ui.TextSecondary

class MainActivity : ComponentActivity() {
    private val vm: MainViewModel by viewModels()

    private val permissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { }

    fun requestNeededPermissions() {
        val needed = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            needed += Manifest.permission.POST_NOTIFICATIONS
        }
        if (Build.VERSION.SDK_INT <= Build.VERSION_CODES.P &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED
        ) {
            needed += Manifest.permission.WRITE_EXTERNAL_STORAGE
        }
        if (needed.isNotEmpty()) permissionLauncher.launch(needed.toTypedArray())
    }

    private fun handleIntent(intent: Intent?) {
        if (intent == null) return
        if (intent.getBooleanExtra(ReelNotifications.EXTRA_OPEN_JOBS, false)) {
            vm.selectedTab = 1
        }
        intent.getStringExtra(ReelNotifications.EXTRA_PLAY_JOB)?.let { vm.playJobById(it) }
        intent.removeExtra(ReelNotifications.EXTRA_PLAY_JOB)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleIntent(intent)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ReelNotifications.ensureChannels(this)
        handleIntent(intent)
        setContent {
            ReadersMixTheme {
                ReadersMixAppRoot(vm)
            }
        }
    }
}

@Composable
fun ReadersMixAppRoot(vm: MainViewModel) {
    val snackbarHostState = remember { SnackbarHostState() }
    val msg = vm.snackbarMessage
    val tick = vm.permissionPromptTick
    val activity = androidx.compose.ui.platform.LocalContext.current as? MainActivity
    LaunchedEffect(tick) {
        if (tick > 0) activity?.requestNeededPermissions()
    }
    LaunchedEffect(msg) {
        if (msg != null) {
            snackbarHostState.showSnackbar(msg)
            vm.consumeSnackbar()
        }
    }

    Scaffold(
        containerColor = BgDark,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = { BrandTopBar() },
        bottomBar = {
            NavigationBar(containerColor = SurfaceCard) {
                val navColors = NavigationBarItemDefaults.colors(
                    selectedIconColor = BgDark,
                    selectedTextColor = BrandGreen,
                    indicatorColor = BrandGreen,
                    unselectedIconColor = TextSecondary,
                    unselectedTextColor = TextSecondary
                )
                NavigationBarItem(
                    selected = vm.selectedTab == 0,
                    onClick = { vm.selectedTab = 0 },
                    icon = { Icon(Icons.Default.AddCircle, contentDescription = null) },
                    label = { Text("ريلز جديد") },
                    colors = navColors
                )
                NavigationBarItem(
                    selected = vm.selectedTab == 1,
                    onClick = {
                        vm.selectedTab = 1
                        vm.refreshJobs(silent = true)
                    },
                    icon = { Icon(Icons.Default.VideoLibrary, contentDescription = null) },
                    label = { Text("المشاريع") },
                    colors = navColors
                )
                NavigationBarItem(
                    selected = vm.selectedTab == 2,
                    onClick = { vm.selectedTab = 2 },
                    icon = { Icon(Icons.Default.Settings, contentDescription = null) },
                    label = { Text("الإعدادات") },
                    colors = navColors
                )
            }
        }
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(Brush.verticalGradient(listOf(BgDeepGreen, BgDark)))
                .padding(innerPadding)
        ) {
            when (vm.selectedTab) {
                0 -> NewReelScreen(
                    mode = vm.newReelMode,
                    onModeChange = { vm.newReelMode = it; vm.validationErrors = emptyList() },
                    topicDraft = vm.topicDraft,
                    onTopicChange = { vm.topicDraft = it },
                    quickDraft = vm.quickDraft,
                    onQuickChange = { vm.quickDraft = it },
                    advancedDraft = vm.advancedDraft,
                    onAdvancedChange = { vm.advancedDraft = it },
                    onAddScene = vm::addScene,
                    onUpdateScene = vm::updateScene,
                    onRemoveScene = vm::removeScene,
                    validationErrors = vm.validationErrors,
                    isSubmitting = vm.isSubmitting,
                    onSubmit = vm::submitReel
                )
                1 -> JobsScreen(
                    jobs = vm.jobs,
                    isRefreshing = vm.isRefreshing,
                    activeJobActionId = vm.activeJobActionId,
                    playingVideoPath = vm.playingVideoPath,
                    onRefresh = { vm.refreshJobs(silent = false) },
                    onPlay = vm::playJobVideo,
                    onDownload = vm::downloadJobToGallery,
                    onShare = vm::shareJobVideo,
                    onCopyCaption = vm::copyCaption,
                    onCopyScript = vm::copyScript,
                    onClosePlayer = { vm.playingVideoPath = null },
                    onCopyText = vm::copyText,
                    onOpenDetails = { vm.detailsJobId = it.jobId },
                    detailsJob = vm.jobs.firstOrNull { it.jobId == vm.detailsJobId },
                    onCloseDetails = { vm.detailsJobId = null },
                    onShareDetails = vm::shareJobVideo
                )
                else -> SettingsScreen(
                    settings = vm.settings,
                    securityError = vm.secureStorageError,
                    isTesting = vm.isTestingConnection,
                    connectionResult = vm.connectionResult,
                    onSaveAndTest = vm::saveAndTestSettings
                )
            }
        }
    }
}

@Composable
fun BrandTopBar() {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(BgDeepGreen)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Start
    ) {
        ReadersMixLogoMark(modifier = Modifier.size(34.dp))
        Spacer(Modifier.width(10.dp))
        Column {
            Text("Readers Mix Reels", style = MaterialTheme.typography.titleLarge, color = BrandGreen)
            Text("\u200E@readersmix • readersmix.com", style = MaterialTheme.typography.bodySmall, color = TextSecondary)
        }
    }
}
