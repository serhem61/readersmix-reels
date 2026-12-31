package com.readersmix.reels.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.readersmix.reels.model.ReelJob
import com.readersmix.reels.model.postText

/** العنوان / الوصف / الهاشتاغات with individual copy buttons and "نسخ الكل". */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PostTextSection(
    job: ReelJob,
    compact: Boolean,
    onCopy: (label: String, text: String) -> Unit
) {
    val post = remember(job.captionText, job.scriptText, job.postTitle, job.hashtagsText, job.title) { job.postText() }
    if (post.isEmpty) return

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(SurfaceElevated)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        LabeledCopyRow(
            label = "العنوان",
            onCopy = { onCopy("العنوان", post.title) },
            copyEnabled = post.title.isNotBlank()
        ) {
            Text(
                post.title.ifBlank { "—" },
                style = MaterialTheme.typography.titleMedium,
                color = BrandGreen,
                fontWeight = FontWeight.Bold
            )
        }

        if (post.caption.isNotBlank()) {
            LabeledCopyRow(label = "الوصف / الكابشن", onCopy = { onCopy("الكابشن", post.caption) }) {
                Text(
                    post.caption,
                    style = MaterialTheme.typography.bodyMedium,
                    color = TextPrimary,
                    maxLines = if (compact) 4 else Int.MAX_VALUE,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }

        if (post.hashtags.isNotEmpty()) {
            LabeledCopyRow(label = "الهاشتاغات", onCopy = { onCopy("الهاشتاغات", post.hashtagsLine) }) {
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    post.hashtags.forEach { tag ->
                        Text(
                            tag,
                            style = MaterialTheme.typography.labelMedium,
                            color = BrandGreen,
                            modifier = Modifier
                                .clip(RoundedCornerShape(50))
                                .background(BrandGreen.copy(alpha = 0.14f))
                                .padding(horizontal = 10.dp, vertical = 4.dp)
                        )
                    }
                }
            }
        }

        Button(
            onClick = { onCopy("النص كاملًا", post.copyAllText()) },
            modifier = Modifier.fillMaxWidth(),
            colors = ButtonDefaults.buttonColors(containerColor = BrandGreen, contentColor = BgDark),
            shape = RoundedCornerShape(10.dp)
        ) {
            Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(6.dp))
            Text("نسخ الكل (العنوان + الوصف + الهاشتاغات)", fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun LabeledCopyRow(
    label: String,
    onCopy: () -> Unit,
    copyEnabled: Boolean = true,
    content: @Composable () -> Unit
) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(label, style = MaterialTheme.typography.labelLarge, color = TextSecondary)
            OutlinedButton(
                onClick = onCopy,
                enabled = copyEnabled,
                border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.5f)),
                shape = RoundedCornerShape(8.dp),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 10.dp, vertical = 2.dp),
                modifier = Modifier.height(32.dp)
            ) {
                Icon(Icons.Default.ContentCopy, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(14.dp))
                Spacer(Modifier.width(4.dp))
                Text("نسخ", color = BrandGreen, style = MaterialTheme.typography.labelMedium)
            }
        }
        Spacer(Modifier.height(4.dp))
        content()
    }
}
