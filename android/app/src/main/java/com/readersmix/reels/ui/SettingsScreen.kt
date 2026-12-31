package com.readersmix.reels.ui

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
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
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Error
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Key
import androidx.compose.material.icons.filled.OpenInNew
import androidx.compose.material.icons.filled.Security
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import com.readersmix.reels.model.GitHubSettings

@Composable
fun SettingsScreen(
    settings: GitHubSettings,
    isTesting: Boolean,
    connectionResult: Pair<Boolean, String>?,
    securityError: String? = null,
    onSaveAndTest: (GitHubSettings) -> Unit
) {
    val context = LocalContext.current
    var username by remember(settings.username) { mutableStateOf(settings.username) }
    var repo by remember(settings.repo) { mutableStateOf(settings.repo) }
    var branch by remember(settings.branch) { mutableStateOf(settings.branch) }
    var token by remember(settings.token) { mutableStateOf(settings.token) }
    var showToken by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        BrandCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.Security, contentDescription = null, tint = BrandGreen)
                Text("ربط خادم GitHub المجاني", style = MaterialTheme.typography.titleMedium)
            }
            Spacer(Modifier.height(4.dp))
            Text(
                "يُحفظ الرمز مشفّرًا داخل جهازك فقط (EncryptedSharedPreferences) ولا يُرسل إلا إلى GitHub.",
                style = MaterialTheme.typography.bodySmall
            )
            if (securityError != null) {
                Spacer(Modifier.height(10.dp))
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(Color(0xFF2B1212))
                        .padding(10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(Icons.Default.Error, contentDescription = null, tint = StatusError, modifier = Modifier.size(20.dp))
                    Text(securityError, style = MaterialTheme.typography.bodySmall, color = StatusError)
                }
            }
            Spacer(Modifier.height(12.dp))

            BrandTextField(
                value = username,
                onValueChange = { username = it },
                label = "اسم المستخدم على GitHub",
                placeholder = "مثال: readersmix"
            )
            Spacer(Modifier.height(10.dp))
            BrandTextField(
                value = repo,
                onValueChange = { repo = it },
                label = "اسم المستودع (Repository)",
                placeholder = "readersmix-reels"
            )
            Spacer(Modifier.height(10.dp))
            BrandTextField(
                value = branch,
                onValueChange = { branch = it },
                label = "الفرع (Branch)",
                placeholder = "main"
            )
            Spacer(Modifier.height(10.dp))

            OutlinedTextField(
                value = token,
                onValueChange = { token = it },
                label = { Text("رمز الوصول (Fine-Grained Token)", style = MaterialTheme.typography.bodySmall) },
                placeholder = { Text("github_pat_...", style = MaterialTheme.typography.bodySmall) },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                visualTransformation = if (showToken) VisualTransformation.None else PasswordVisualTransformation(),
                trailingIcon = {
                    IconButton(onClick = { showToken = !showToken }) {
                        Icon(
                            if (showToken) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                            contentDescription = "إظهار/إخفاء",
                            tint = TextSecondary
                        )
                    }
                },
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

            Spacer(Modifier.height(14.dp))
            Button(
                onClick = {
                    onSaveAndTest(
                        GitHubSettings(
                            username = username.trim(),
                            repo = repo.trim(),
                            branch = branch.trim().ifEmpty { "main" },
                            token = token.trim()
                        )
                    )
                },
                enabled = !isTesting,
                modifier = Modifier.fillMaxWidth().height(50.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = BrandGreen, contentColor = BgDark)
            ) {
                if (isTesting) {
                    CircularProgressIndicator(modifier = Modifier.size(20.dp), color = BgDark, strokeWidth = 2.dp)
                    Spacer(Modifier.width(8.dp))
                    Text("جاري اختبار الاتصال...")
                } else {
                    Text("حفظ واختبار الاتصال", style = MaterialTheme.typography.labelLarge)
                }
            }

            if (connectionResult != null) {
                Spacer(Modifier.height(10.dp))
                val (ok, msg) = connectionResult
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(if (ok) BrandGreen.copy(alpha = 0.14f) else Color(0xFF2B1212))
                        .padding(10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(
                        if (ok) Icons.Default.CheckCircle else Icons.Default.Error,
                        contentDescription = null,
                        tint = if (ok) BrandGreen else StatusError,
                        modifier = Modifier.size(20.dp)
                    )
                    Text(msg, style = MaterialTheme.typography.bodySmall, color = if (ok) BrandGreen else StatusError)
                }
            }
        }

        // Arabic in-app guide card
        BrandCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.Key, contentDescription = null, tint = BrandGreen)
                Text("كيف تنشئ رمز GitHub من هاتفك؟", style = MaterialTheme.typography.titleMedium)
            }
            Spacer(Modifier.height(8.dp))
            val steps = listOf(
                "1. افتح صفحة إنشاء الرموز في GitHub من الزر بالأسفل.",
                "2. اكتب اسمًا للرمز مثل: ReadersMix-App وحدد مدة الصلاحية.",
                "3. في Repository access اختر: Only select repositories ثم اختر مستودعك فقط (مثل readersmix-reels).",
                "4. افتح Repository permissions وفعّل صلاحيتين فقط:",
                "   • Actions ← اختر Read and write",
                "   • Contents ← اختر Read-only",
                "   • Metadata ← اختر Read-only (تُفعّل تلقائيًا)",
                "5. اضغط Generate token وانسخ الرمز (يبدأ بـ github_pat_) والصقه هنا."
            )
            steps.forEach { s ->
                Text(s, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(vertical = 2.dp))
            }
            Spacer(Modifier.height(10.dp))
            OutlinedButton(
                onClick = {
                    val intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/settings/personal-access-tokens/new"))
                    context.startActivity(intent)
                },
                modifier = Modifier.fillMaxWidth(),
                border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.7f)),
                shape = RoundedCornerShape(10.dp)
            ) {
                Icon(Icons.Default.OpenInNew, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text("فتح صفحة إنشاء الرمز في GitHub", color = BrandGreen)
            }
        }


        // Free AI Writer Setup Card (Gemini / Groq)
        BrandCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.AutoAwesome, contentDescription = null, tint = BrandGreen)
                Text("تفعيل الكتابة التلقائية بالذكاء الاصطناعي (مجانًا)", style = MaterialTheme.typography.titleMedium, color = BrandGreen)
            }
            Spacer(Modifier.height(8.dp))
            Text(
                "لا يحتاج رمز GitHub إلى أي صلاحيات إضافية للكتابة التلقائية. ولأن GitHub أوقفت خدمة GitHub Models نهائيًا في يوليو 2026، يستخدم المحرك مفتاح Google Gemini المجاني (بدون بطاقة بنكية) لكتابة السيناريو تلقائيًا من عنوان الموضوع:",
                style = MaterialTheme.typography.bodySmall,
                color = TextSecondary
            )
            Spacer(Modifier.height(8.dp))
            val aiSteps = listOf(
                "1. افتح Google AI Studio من الزر بالأسفل وأنشئ مفتاح API مجاني.",
                "2. في مستودعك على GitHub افتح: Settings ← Secrets and variables ← Actions.",
                "3. اضغط New repository secret واكتب الاسم: GEMINI_API_KEY ثم الصق المفتاح واحفظه.",
                "4. (اختياري) يمكنك أيضًا إضافة مفتاح Groq المجاني باسم GROQ_API_KEY كبديل احتياطي."
            )
            aiSteps.forEach { s ->
                Text(s, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(vertical = 2.dp))
            }
            Spacer(Modifier.height(10.dp))
            OutlinedButton(
                onClick = {
                    val intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://aistudio.google.com/apikey"))
                    context.startActivity(intent)
                },
                modifier = Modifier.fillMaxWidth(),
                border = BorderStroke(1.dp, BrandGreen.copy(alpha = 0.7f)),
                shape = RoundedCornerShape(10.dp)
            ) {
                Icon(Icons.Default.OpenInNew, contentDescription = null, tint = BrandGreen, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text("الحصول على مفتاح Gemini المجاني", color = BrandGreen)
            }
        }

        Spacer(Modifier.height(16.dp))
    }
}
