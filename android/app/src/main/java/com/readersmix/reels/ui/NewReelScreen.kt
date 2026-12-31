package com.readersmix.reels.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.MusicNote
import androidx.compose.material.icons.filled.RecordVoiceOver
import androidx.compose.material.icons.filled.Send
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.readersmix.reels.model.ARABIC_VOICES
import com.readersmix.reels.model.VoiceStyleOption
import com.readersmix.reels.model.AdvancedReelDraft
import com.readersmix.reels.model.DurationOption
import com.readersmix.reels.model.MusicOption
import com.readersmix.reels.model.VisualStyle
import com.readersmix.reels.model.NewReelMode
import com.readersmix.reels.model.QuickReelDraft
import com.readersmix.reels.model.SceneDraft
import com.readersmix.reels.model.SceneType
import com.readersmix.reels.model.TopicGoalOption
import com.readersmix.reels.model.TopicReelDraft

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun NewReelScreen(
    mode: NewReelMode,
    onModeChange: (NewReelMode) -> Unit,
    topicDraft: TopicReelDraft,
    onTopicChange: (TopicReelDraft) -> Unit,
    quickDraft: QuickReelDraft,
    onQuickChange: (QuickReelDraft) -> Unit,
    advancedDraft: AdvancedReelDraft,
    onAdvancedChange: (AdvancedReelDraft) -> Unit,
    onAddScene: () -> Unit,
    onUpdateScene: (Int, SceneDraft) -> Unit,
    onRemoveScene: (Int) -> Unit,
    validationErrors: List<String>,
    isSubmitting: Boolean,
    onSubmit: () -> Unit
) {
    var showGoalOptions by remember { mutableStateOf(false) }
    var showManualOptions by remember { mutableStateOf(mode != NewReelMode.TOPIC) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        if (validationErrors.isNotEmpty()) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = Color(0xFF2D1414)),
                border = BorderStroke(1.dp, StatusError.copy(alpha = 0.6f))
            ) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("تحقق من الحقول التالية:", style = MaterialTheme.typography.titleSmall, color = StatusError)
                    validationErrors.forEach { err ->
                        Text("• $err", style = MaterialTheme.typography.bodySmall, color = TextPrimary)
                    }
                }
            }
        }

        if (mode == NewReelMode.TOPIC) {
            // Main Topic-Only Card
            BrandCard {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(Icons.Default.AutoAwesome, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(22.dp))
                    Text("اكتب عنوان الموضوع فقط", style = MaterialTheme.typography.titleMedium, color = BrandGreen)
                }
                Spacer(Modifier.height(4.dp))
                Text(
                    "سيحلّل المحرك هدف الموضوع، ويكتب السيناريو ويخطط للمشاهد والتعليق الصوتي والرسوم تلقائيًا بهوية Readers Mix.",
                    style = MaterialTheme.typography.bodySmall,
                    color = TextSecondary
                )
                Spacer(Modifier.height(12.dp))

                BrandTextField(
                    value = topicDraft.topic,
                    onValueChange = { onTopicChange(topicDraft.copy(topic = it)) },
                    label = "عنوان الموضوع",
                    placeholder = "مثال: لماذا ننسى ما نقرأه وكيف نتذكره؟",
                    singleLine = false,
                    minLines = 3
                )

                Spacer(Modifier.height(12.dp))

                // Optional collapsible Goal / Tone + Duration
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(BgDeepGreen)
                        .clickable { showGoalOptions = !showGoalOptions }
                        .padding(horizontal = 12.dp, vertical = 10.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("هدف الفيديو والمدة (اختياري)", style = MaterialTheme.typography.titleSmall, color = TextPrimary)
                        Text(
                            "الهدف: ${topicDraft.goal.arLabel} • المدة: ${topicDraft.duration.arLabel}",
                            style = MaterialTheme.typography.bodySmall,
                            color = BrandGreen
                        )
                    }
                    Icon(
                        if (showGoalOptions) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                        contentDescription = null,
                        tint = BrandGreen
                    )
                }

                AnimatedVisibility(visible = showGoalOptions) {
                    Column(modifier = Modifier.padding(top = 12.dp)) {
                        Text("هدف / نبرة الفيديو", style = MaterialTheme.typography.labelLarge, color = TextPrimary)
                        Spacer(Modifier.height(6.dp))
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            TopicGoalOption.entries.forEach { g ->
                                FilterChip(
                                    selected = topicDraft.goal == g,
                                    onClick = { onTopicChange(topicDraft.copy(goal = g)) },
                                    label = { Text(g.arLabel, style = MaterialTheme.typography.labelMedium) },
                                    colors = FilterChipDefaults.filterChipColors(
                                        selectedContainerColor = BrandGreen,
                                        selectedLabelColor = BgDark,
                                        containerColor = SurfaceElevated,
                                        labelColor = TextPrimary
                                    )
                                )
                            }
                        }

                        Spacer(Modifier.height(12.dp))
                        Text("مدة الريلز", style = MaterialTheme.typography.labelLarge, color = TextPrimary)
                        Spacer(Modifier.height(6.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            DurationOption.entries.forEach { d ->
                                FilterChip(
                                    selected = topicDraft.duration == d,
                                    onClick = { onTopicChange(topicDraft.copy(duration = d)) },
                                    label = { Text(d.arLabel, style = MaterialTheme.typography.labelMedium) },
                                    colors = FilterChipDefaults.filterChipColors(
                                        selectedContainerColor = BrandGreen,
                                        selectedLabelColor = BgDark,
                                        containerColor = SurfaceElevated,
                                        labelColor = TextPrimary
                                    )
                                )
                            }
                        }
                    }
                }
            }
        } else {
            // Manual modes banner with quick button back to Topic-only mode
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(14.dp))
                    .background(SurfaceCard)
                    .padding(4.dp),
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                ModeTabButton(
                    label = "موضوع فقط",
                    icon = Icons.Default.AutoAwesome,
                    selected = false,
                    modifier = Modifier.weight(1f),
                    onClick = {
                        onModeChange(NewReelMode.TOPIC)
                        showManualOptions = false
                    }
                )
                ModeTabButton(
                    label = "نقاط يدوية",
                    icon = Icons.Default.Tune,
                    selected = mode == NewReelMode.QUICK,
                    modifier = Modifier.weight(1f),
                    onClick = { onModeChange(NewReelMode.QUICK) }
                )
                ModeTabButton(
                    label = "مشاهد",
                    icon = Icons.Default.Tune,
                    selected = mode == NewReelMode.ADVANCED,
                    modifier = Modifier.weight(1f),
                    onClick = { onModeChange(NewReelMode.ADVANCED) }
                )
            }

            if (mode == NewReelMode.QUICK) {
                QuickModeForm(draft = quickDraft, onChange = onQuickChange)
            } else {
                AdvancedModeForm(
                    draft = advancedDraft,
                    onChange = onAdvancedChange,
                    onAddScene = onAddScene,
                    onUpdateScene = onUpdateScene,
                    onRemoveScene = onRemoveScene
                )
            }
        }

        // The workflow contract still sends the existing visual-style keys.
        val currentVisualStyle = when (mode) {
            NewReelMode.TOPIC -> topicDraft.visualStyle
            NewReelMode.QUICK -> quickDraft.visualStyle
            NewReelMode.ADVANCED -> advancedDraft.visualStyle
        }
        val selectVisualStyle: (VisualStyle) -> Unit = { option ->
            onTopicChange(topicDraft.copy(visualStyle = option))
            onQuickChange(quickDraft.copy(visualStyle = option))
            onAdvancedChange(advancedDraft.copy(visualStyle = option))
        }
        BrandCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.AutoAwesome, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(22.dp))
                Text("المخرج البصري", style = MaterialTheme.typography.titleMedium, color = TextPrimary)
            }
            Spacer(Modifier.height(8.dp))
            FilterChip(
                selected = currentVisualStyle == VisualStyle.AUTO,
                onClick = { selectVisualStyle(VisualStyle.AUTO) },
                label = { Text(VisualStyle.AUTO.arLabel) },
                modifier = Modifier.fillMaxWidth(),
                colors = FilterChipDefaults.filterChipColors(
                    selectedContainerColor = BrandGreen,
                    selectedLabelColor = BgDark,
                    containerColor = SurfaceElevated,
                    labelColor = TextPrimary
                )
            )
            Text(
                if (mode == NewReelMode.TOPIC)
                    "يتولى المحرك اختيار الشخصيات والاستعارات والمجسمات والإحصائيات من السرد، حسب الحاجة."
                else
                    "يختار المحرك التمثيل الدلالي حسب النص والمشاهد التي أدخلتها.",
                style = MaterialTheme.typography.bodySmall,
                color = TextSecondary
            )
            Spacer(Modifier.height(12.dp))
            Text("أو اختر طابعًا بصريًا يدويًا", style = MaterialTheme.typography.labelLarge, color = TextPrimary)
            FlowRow(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                VisualStyle.entries.filter { it != VisualStyle.AUTO }.forEach { option ->
                    FilterChip(
                        selected = currentVisualStyle == option,
                        onClick = { selectVisualStyle(option) },
                        label = { Text(option.arLabel, style = MaterialTheme.typography.labelMedium) },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = BrandGreen,
                            selectedLabelColor = BgDark,
                            containerColor = SurfaceElevated,
                            labelColor = TextPrimary
                        )
                    )
                }
            }
            Spacer(Modifier.height(6.dp))
            Text(currentVisualStyle.description, style = MaterialTheme.typography.bodySmall, color = BrandGreen)
        }

        // Voice & Music Card (shared across all modes)
        val currentVoiceId = when (mode) {
            NewReelMode.TOPIC -> topicDraft.voiceId
            NewReelMode.QUICK -> quickDraft.voiceId
            NewReelMode.ADVANCED -> advancedDraft.voiceId
        }
        val currentMusic = when (mode) {
            NewReelMode.TOPIC -> topicDraft.music
            NewReelMode.QUICK -> quickDraft.music
            NewReelMode.ADVANCED -> advancedDraft.music
        }

        BrandCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.RecordVoiceOver, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(20.dp))
                Text("صوت التعليق العربي", style = MaterialTheme.typography.titleMedium)
            }
            Spacer(Modifier.height(8.dp))
            VoiceSelectorDropdown(
                selectedVoiceId = currentVoiceId,
                onSelect = { vid ->
                    when (mode) {
                        NewReelMode.TOPIC -> onTopicChange(topicDraft.copy(voiceId = vid))
                        NewReelMode.QUICK -> onQuickChange(quickDraft.copy(voiceId = vid))
                        NewReelMode.ADVANCED -> onAdvancedChange(advancedDraft.copy(voiceId = vid))
                    }
                }
            )
            if (com.readersmix.reels.model.supportsVoiceStyle(currentVoiceId)) {
                val currentStyle = when (mode) {
                    NewReelMode.TOPIC -> topicDraft.voiceStyle
                    NewReelMode.QUICK -> quickDraft.voiceStyle
                    NewReelMode.ADVANCED -> advancedDraft.voiceStyle
                }
                Spacer(Modifier.height(10.dp))
                Text(if (currentVoiceId == "clone") "نبرة صوتك المستنسخ" else "نبرة الصوت الاحترافي", style = MaterialTheme.typography.labelLarge, color = TextPrimary)
                Spacer(Modifier.height(6.dp))
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    VoiceStyleOption.entries.forEach { st ->
                        FilterChip(
                            selected = currentStyle == st,
                            onClick = {
                                when (mode) {
                                    NewReelMode.TOPIC -> onTopicChange(topicDraft.copy(voiceStyle = st))
                                    NewReelMode.QUICK -> onQuickChange(quickDraft.copy(voiceStyle = st))
                                    NewReelMode.ADVANCED -> onAdvancedChange(advancedDraft.copy(voiceStyle = st))
                                }
                            },
                            label = { Text(st.arLabel, style = MaterialTheme.typography.labelMedium) },
                            colors = FilterChipDefaults.filterChipColors(
                                selectedContainerColor = BrandGreen,
                                selectedLabelColor = BgDark,
                                containerColor = SurfaceElevated,
                                labelColor = TextPrimary
                            )
                        )
                    }
                }
                Spacer(Modifier.height(6.dp))
                if (currentVoiceId == "clone") Text(
                    "يتطلب إضافة VOICE_REF_B64 و VOICE_REF_TEXT في GitHub Secrets، وإذا كان الديمو مزدحمًا يُستخدم صوت احتياطي تلقائيًا لكامل الفيديو",
                    style = MaterialTheme.typography.bodySmall,
                    color = TextSecondary
                )
            }

            Spacer(Modifier.height(14.dp))
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.MusicNote, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(20.dp))
                Text("الموسيقى الخلفية", style = MaterialTheme.typography.titleMedium)
            }
            Spacer(Modifier.height(8.dp))
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                MusicOption.entries.forEach { m ->
                    FilterChip(
                        selected = currentMusic == m,
                        onClick = {
                            when (mode) {
                                NewReelMode.TOPIC -> onTopicChange(topicDraft.copy(music = m))
                                NewReelMode.QUICK -> onQuickChange(quickDraft.copy(music = m))
                                NewReelMode.ADVANCED -> onAdvancedChange(advancedDraft.copy(music = m))
                            }
                        },
                        label = { Text(m.arLabel, style = MaterialTheme.typography.labelMedium) },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = BrandGreen,
                            selectedLabelColor = BgDark,
                            containerColor = SurfaceElevated,
                            labelColor = TextPrimary
                        )
                    )
                }
            }
        }

        // Big Generate Button
        Button(
            onClick = onSubmit,
            enabled = !isSubmitting,
            modifier = Modifier
                .fillMaxWidth()
                .height(56.dp),
            shape = RoundedCornerShape(14.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = BrandGreen,
                contentColor = BgDark
            )
        ) {
            if (isSubmitting) {
                CircularProgressIndicator(modifier = Modifier.size(22.dp), color = BgDark, strokeWidth = 2.5.dp)
                Spacer(Modifier.width(10.dp))
                Text("جاري الإرسال إلى GitHub...", style = MaterialTheme.typography.labelLarge)
            } else {
                Icon(
                    if (mode == NewReelMode.TOPIC) Icons.Default.AutoAwesome else Icons.Default.Send,
                    contentDescription = null,
                    modifier = Modifier.size(20.dp)
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    if (mode == NewReelMode.TOPIC) "اصنع الريلز تلقائيًا" else "إرسال لصناعة الريلز",
                    style = MaterialTheme.typography.labelLarge
                )
            }
        }

        // Out-of-the-way collapsible Advanced / Manual Modes section when in Topic mode
        if (mode == NewReelMode.TOPIC) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = SurfaceCard.copy(alpha = 0.7f)),
                border = BorderStroke(1.dp, BorderSubtle)
            ) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { showManualOptions = !showManualOptions },
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Icon(Icons.Default.Tune, contentDescription = null, tint = TextSecondary, modifier = Modifier.size(18.dp))
                            Text("خيارات متقدمة (كتابة يدوية)", style = MaterialTheme.typography.titleSmall, color = TextSecondary)
                        }
                        Icon(
                            if (showManualOptions) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                            contentDescription = null,
                            tint = TextSecondary
                        )
                    }
                    AnimatedVisibility(visible = showManualOptions) {
                        Column(modifier = Modifier.padding(top = 10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                "إذا أردت كتابة النقاط أو تصميم كل مشهد بنفسك بدل التوليد التلقائي:",
                                style = MaterialTheme.typography.bodySmall,
                                color = TextSecondary
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(
                                    onClick = { onModeChange(NewReelMode.QUICK) },
                                    modifier = Modifier.weight(1f),
                                    border = BorderStroke(1.dp, BorderSubtle),
                                    shape = RoundedCornerShape(10.dp)
                                ) {
                                    Text("نقاط يدوية", color = TextPrimary, style = MaterialTheme.typography.labelMedium)
                                }
                                OutlinedButton(
                                    onClick = { onModeChange(NewReelMode.ADVANCED) },
                                    modifier = Modifier.weight(1f),
                                    border = BorderStroke(1.dp, BorderSubtle),
                                    shape = RoundedCornerShape(10.dp)
                                ) {
                                    Text("تحكم بالمشاهد", color = TextPrimary, style = MaterialTheme.typography.labelMedium)
                                }
                            }
                        }
                    }
                }
            }
        }

        Spacer(Modifier.height(16.dp))
    }
}

@Composable
private fun ModeTabButton(
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    selected: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Row(
        modifier = modifier
            .clip(RoundedCornerShape(11.dp))
            .background(if (selected) BrandGreen else Color.Transparent)
            .clickable(onClick = onClick)
            .padding(vertical = 10.dp, horizontal = 6.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            icon,
            contentDescription = null,
            tint = if (selected) BgDark else TextSecondary,
            modifier = Modifier.size(16.dp)
        )
        Spacer(Modifier.width(4.dp))
        Text(
            label,
            style = MaterialTheme.typography.labelMedium,
            color = if (selected) BgDark else TextSecondary
        )
    }
}

@Composable
private fun QuickModeForm(draft: QuickReelDraft, onChange: (QuickReelDraft) -> Unit) {
    BrandCard {
        Text("اصنع ريلز احترافيًا في ثوانٍ", style = MaterialTheme.typography.titleMedium, color = BrandGreen)
        Text(
            "اكتب العنوان ومن 3 إلى 6 نقاط، وسيبني التطبيق المشاهد والانتقالات والتعليق الصوتي تلقائيًا.",
            style = MaterialTheme.typography.bodySmall
        )
        Spacer(Modifier.height(12.dp))

        BrandTextField(
            value = draft.title,
            onValueChange = { onChange(draft.copy(title = it)) },
            label = "العنوان الافتتاحي (Hook)",
            placeholder = "مثال: 3 عادات صغيرة تغيّر حياتك بالكامل"
        )
        Spacer(Modifier.height(10.dp))
        BrandTextField(
            value = draft.badge,
            onValueChange = { onChange(draft.copy(badge = it)) },
            label = "التصنيف (اختياري)",
            placeholder = "تطوير الذات"
        )
        Spacer(Modifier.height(12.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("النقاط (${draft.points.size}/6)", style = MaterialTheme.typography.titleSmall)
            if (draft.points.size < 6) {
                OutlinedButton(
                    onClick = { onChange(draft.copy(points = draft.points + "")) },
                    border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.6f)),
                    shape = RoundedCornerShape(10.dp)
                ) {
                    Icon(Icons.Default.Add, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("إضافة نقطة", color = BrandGreen, style = MaterialTheme.typography.labelMedium)
                }
            }
        }
        Spacer(Modifier.height(6.dp))

        draft.points.forEachIndexed { idx, pt ->
            Row(
                modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                BrandTextField(
                    value = pt,
                    onValueChange = { txt ->
                        val updated = draft.points.toMutableList()
                        updated[idx] = txt
                        onChange(draft.copy(points = updated))
                    },
                    label = "النقطة ${idx + 1}",
                    placeholder = "اكتب فكرة قصيرة واضحة",
                    modifier = Modifier.weight(1f)
                )
                if (draft.points.size > 3) {
                    IconButton(onClick = {
                        val updated = draft.points.toMutableList()
                        updated.removeAt(idx)
                        onChange(draft.copy(points = updated))
                    }) {
                        Icon(Icons.Default.Delete, contentDescription = "حذف", tint = StatusError)
                    }
                }
            }
        }

        Spacer(Modifier.height(10.dp))
        BrandTextField(
            value = draft.ctaQuestion,
            onValueChange = { onChange(draft.copy(ctaQuestion = it)) },
            label = "سؤال الخاتمة للتفاعل",
            placeholder = "أي نقطة ستبدأ بها اليوم؟"
        )
    }
}

@Composable
private fun AdvancedModeForm(
    draft: AdvancedReelDraft,
    onChange: (AdvancedReelDraft) -> Unit,
    onAddScene: () -> Unit,
    onUpdateScene: (Int, SceneDraft) -> Unit,
    onRemoveScene: (Int) -> Unit
) {
    BrandCard {
        Text("معلومات الريلز", style = MaterialTheme.typography.titleMedium, color = BrandGreen)
        Spacer(Modifier.height(8.dp))
        BrandTextField(
            value = draft.title,
            onValueChange = { onChange(draft.copy(title = it)) },
            label = "عنوان الريلز (للوصف والمتابعة)",
            placeholder = "مثال: كيف تتذكر ما تقرأه"
        )
        Spacer(Modifier.height(8.dp))
        BrandTextField(
            value = draft.question,
            onValueChange = { onChange(draft.copy(question = it)) },
            label = "سؤال الوصف (اختياري)",
            placeholder = "ما طريقتك المفضلة في القراءة؟"
        )
    }

    draft.scenes.forEachIndexed { idx, scene ->
        SceneEditorCard(
            index = idx,
            scene = scene,
            canDelete = draft.scenes.size > 2,
            onChange = { onUpdateScene(idx, it) },
            onDelete = { onRemoveScene(idx) }
        )
    }

    OutlinedButton(
        onClick = onAddScene,
        modifier = Modifier.fillMaxWidth().height(48.dp),
        border = BorderStroke(1.dp, BrandGreen),
        shape = RoundedCornerShape(12.dp)
    ) {
        Icon(Icons.Default.Add, contentDescription = null, tint = BrandGreen)
        Spacer(Modifier.width(6.dp))
        Text("إضافة مشهد جديد", color = BrandGreen, style = MaterialTheme.typography.labelLarge)
    }
}

@Composable
private fun SceneEditorCard(
    index: Int,
    scene: SceneDraft,
    canDelete: Boolean,
    onChange: (SceneDraft) -> Unit,
    onDelete: () -> Unit
) {
    var typeExpanded by remember { mutableStateOf(false) }

    BrandCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("المشهد ${index + 1}", style = MaterialTheme.typography.titleMedium, color = BrandGreen)
            if (canDelete) {
                IconButton(onClick = onDelete) {
                    Icon(Icons.Default.Delete, contentDescription = "حذف المشهد", tint = StatusError)
                }
            }
        }

        // Scene type dropdown
        Box(modifier = Modifier.fillMaxWidth()) {
            OutlinedButton(
                onClick = { typeExpanded = true },
                modifier = Modifier.fillMaxWidth(),
                border = BorderStroke(1.dp, BorderSubtle),
                shape = RoundedCornerShape(10.dp)
            ) {
                Text(
                    "النوع: ${scene.type.arLabel}",
                    color = TextPrimary,
                    style = MaterialTheme.typography.bodyLarge
                )
            }
            DropdownMenu(
                expanded = typeExpanded,
                onDismissRequest = { typeExpanded = false },
                modifier = Modifier.background(SurfaceElevated)
            ) {
                SceneType.entries.forEach { st ->
                    DropdownMenuItem(
                        text = {
                            Column {
                                Text(st.arLabel, color = TextPrimary, fontWeight = FontWeight.Bold)
                                Text(st.hint, style = MaterialTheme.typography.bodySmall, color = TextSecondary)
                            }
                        },
                        onClick = {
                            onChange(scene.copy(type = st))
                            typeExpanded = false
                        }
                    )
                }
            }
        }

        Spacer(Modifier.height(8.dp))

        when (scene.type) {
            SceneType.COMPARE -> {
                BrandTextField(
                    value = scene.bad,
                    onValueChange = { onChange(scene.copy(bad = it)) },
                    label = "الخطأ الشائع (Bad)",
                    placeholder = "البدء بساعتين ثم التوقف سريعًا"
                )
                Spacer(Modifier.height(8.dp))
                BrandTextField(
                    value = scene.good,
                    onValueChange = { onChange(scene.copy(good = it)) },
                    label = "القاعدة الذهبية (Good)",
                    placeholder = "البدء بخمس دقائق يوميًا دون انقطاع"
                )
            }
            SceneType.CHECKLIST -> {
                BrandTextField(
                    value = scene.title,
                    onValueChange = { onChange(scene.copy(title = it)) },
                    label = "عنوان القائمة",
                    placeholder = "ابدأ اليوم بهذه الثلاث"
                )
                Spacer(Modifier.height(8.dp))
                BrandTextField(
                    value = scene.checklistItemsText,
                    onValueChange = { onChange(scene.copy(checklistItemsText = it)) },
                    label = "عناصر القائمة (كل سطر عنصر)",
                    placeholder = "قراءة 10 دقائق\nمهمة واحدة صباحًا\n3 أسطر مراجعة",
                    singleLine = false,
                    minLines = 3
                )
            }
            else -> {
                BrandTextField(
                    value = scene.title,
                    onValueChange = { onChange(scene.copy(title = it)) },
                    label = "النص الرئيسي",
                    placeholder = "اكتب جملة المشهد الأساسية"
                )
                Spacer(Modifier.height(8.dp))
                BrandTextField(
                    value = scene.subtitle,
                    onValueChange = { onChange(scene.copy(subtitle = it)) },
                    label = "نص فرعي (اختياري)",
                    placeholder = "تفصيل قصير تحت العنوان"
                )
            }
        }

        if (scene.type == SceneType.STAT) {
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                BrandTextField(
                    value = scene.statValue,
                    onValueChange = { onChange(scene.copy(statValue = it)) },
                    label = "الرقم",
                    placeholder = "3",
                    modifier = Modifier.weight(1f)
                )
                BrandTextField(
                    value = scene.statSuffix,
                    onValueChange = { onChange(scene.copy(statSuffix = it)) },
                    label = "اللاحقة (% أو ×)",
                    placeholder = "%",
                    modifier = Modifier.weight(1f)
                )
            }
        }

        if (scene.type == SceneType.ICON) {
            Spacer(Modifier.height(8.dp))
            BrandTextField(
                value = scene.iconEmoji,
                onValueChange = { onChange(scene.copy(iconEmoji = it)) },
                label = "الرمز التعبيري (إيموجي)",
                placeholder = "✍️"
            )
        }

        if (scene.type == SceneType.QUOTE) {
            Spacer(Modifier.height(8.dp))
            BrandTextField(
                value = scene.author,
                onValueChange = { onChange(scene.copy(author = it)) },
                label = "القائل",
                placeholder = "Readers Mix"
            )
        }

        if (scene.type == SceneType.CTA) {
            Spacer(Modifier.height(8.dp))
            BrandTextField(
                value = scene.ctaText,
                onValueChange = { onChange(scene.copy(ctaText = it)) },
                label = "نص زر الدعوة",
                placeholder = "تابعنا للمزيد 💚"
            )
        }

        if (scene.type != SceneType.CTA && scene.type != SceneType.CHECKLIST) {
            Spacer(Modifier.height(8.dp))
            BrandTextField(
                value = scene.imageQuery,
                onValueChange = { onChange(scene.copy(imageQuery = it)) },
                label = "كلمة بحث لصورة الخلفية (بالإنجليزية، اختياري)",
                placeholder = "reading book, sunrise mountains..."
            )
        }

        Spacer(Modifier.height(8.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("توليد التعليق الصوتي تلقائيًا من النص", style = MaterialTheme.typography.bodySmall)
            Switch(
                checked = scene.autoNarr,
                onCheckedChange = { onChange(scene.copy(autoNarr = it)) },
                colors = SwitchDefaults.colors(checkedThumbColor = BgDark, checkedTrackColor = BrandGreen)
            )
        }
        if (!scene.autoNarr) {
            BrandTextField(
                value = scene.narr,
                onValueChange = { onChange(scene.copy(narr = it)) },
                label = "نص التعليق الصوتي لهذا المشهد",
                placeholder = "اكتب ما سينطقه المعلّق الصوتي",
                singleLine = false,
                minLines = 2
            )
        }
    }
}

@Composable
private fun VoiceSelectorDropdown(selectedVoiceId: String, onSelect: (String) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    val current = ARABIC_VOICES.firstOrNull { it.id == selectedVoiceId } ?: ARABIC_VOICES.first()

    Box(modifier = Modifier.fillMaxWidth()) {
        OutlinedButton(
            onClick = { expanded = true },
            modifier = Modifier.fillMaxWidth(),
            border = BorderStroke(1.dp, BorderSubtle),
            shape = RoundedCornerShape(10.dp)
        ) {
            Text("${current.arName} — ${current.desc}", color = TextPrimary, style = MaterialTheme.typography.bodyLarge)
        }
        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false },
            modifier = Modifier.background(SurfaceElevated)
        ) {
            ARABIC_VOICES.forEach { v ->
                DropdownMenuItem(
                    text = {
                        Column {
                            Text(v.arName, color = if (v.id == selectedVoiceId) BrandGreen else TextPrimary, fontWeight = FontWeight.Bold)
                            Text(v.desc, style = MaterialTheme.typography.bodySmall, color = TextSecondary)
                        }
                    },
                    onClick = {
                        onSelect(v.id)
                        expanded = false
                    }
                )
            }
        }
    }
}

@Composable
fun BrandCard(content: @Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = SurfaceCard),
        border = BorderStroke(1.dp, BorderSubtle)
    ) {
        Column(modifier = Modifier.padding(14.dp), content = content)
    }
}

@Composable
fun BrandTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    placeholder: String = "",
    modifier: Modifier = Modifier.fillMaxWidth(),
    singleLine: Boolean = true,
    minLines: Int = 1
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text(label, style = MaterialTheme.typography.bodySmall) },
        placeholder = { Text(placeholder, style = MaterialTheme.typography.bodySmall, color = TextSecondary.copy(alpha = 0.6f)) },
        modifier = modifier,
        singleLine = singleLine,
        minLines = minLines,
        shape = RoundedCornerShape(12.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = BrandGreen,
            unfocusedBorderColor = BorderSubtle,
            focusedLabelColor = BrandGreen,
            unfocusedLabelColor = TextSecondary,
            cursorColor = BrandGreen,
            focusedContainerColor = BgDeepGreen,
            unfocusedContainerColor = BgDeepGreen
        )
    )
}
