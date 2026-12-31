# محرك Readers Mix Reels — الخادم الخلفي على GitHub Actions (v1.1)

هذا المستودع هو الخادم المجاني الذي يشغّل محرك الريلز **v3** لصناعة فيديوهات **Readers Mix** مباشرة من تطبيق الأندرويد **Readers Mix Reels** على هاتفك — الآن **بكتابة عنوان الموضوع فقط**!

- **كتابة تلقائية بالذكاء الاصطناعي (`writer.py`):** تكتب عنوان الموضوع فقط في التطبيق، فيحلّل المحرك هدف الموضوع (نصائح، شرح، خرافة وحقيقة، تحفيز، قصة، مقارنة، ملخص كتاب) ويختار بنية المشاهد المناسبة ويكتب النص المرئي والتعليق الصوتي ووصف المنشور تلقائيًا.
- **تصنيع الفيديو مجانًا عبر GitHub Actions:** مجاني بلا حدود على المستودع العام، أو 2000 دقيقة شهريًا على المستودع الخاص.
- **المخرجات الجاهزة في GitHub Release:** ملف الفيديو (`*.mp4`)، صورة الغلاف (`cover.png`)، نص المنشور (`caption.txt`)، السيناريو الكامل (`script.txt`)، وملف الإعداد (`config.json`).

---

## خطوات الإعداد من الهاتف فقط (دون حاسوب)

### 1. إنشاء مستودع جديد على GitHub
1. افتح [github.com/new](https://github.com/new) من متصفح الهاتف وسجّل الدخول (أو أنشئ حسابًا مجانيًا).
2. اكتب اسم المستودع، مثلًا: `readersmix-reels`.
3. اختر **Public (عام)** لدقائق غير محدودة مجانًا، أو **Private (خاص)** (2000 دقيقة مجانية شهريًا).
4. اضغط **Create repository**.

### 2. رفع ملفات المحرك (`backend.zip`)
- **الطريقة الأسهل (عبر GitHub Codespaces المجاني من المتصفح):**
  1. في صفحة المستودع الجديد، أنشئ ملفًا فارغًا (مثل `README.md`) واضغط *Commit changes*.
  2. اضغط الزر الأخضر **<> Code** ← **Codespaces** ← **Create codespace on main**.
  3. اسحب ملف `backend.zip` إلى نافذة Codespace، ثم في الطرفية اكتب:
     ```bash
     unzip -o backend.zip && rm -f backend.zip
     git add -A && git commit -m "Setup Readers Mix Reels backend v1.1" && git push
     ```
  4. أغلق الـ Codespace بعد انتهاء الرفع.

### 3. تفعيل الكتابة التلقائية بالذكاء الاصطناعي (مجانًا بلا بطاقة بنكية)
> **ملاحظة:** أوقفت GitHub خدمة **GitHub Models** نهائيًا في 30 يوليو 2026، لذا يعتمد كاتب السيناريو (`writer.py`) على **Google Gemini API المجاني** كخيار أساسي (ولا يحتاج بطاقة بنكية)، ويدعم أيضًا **Groq API المجاني** كبديل احتياطي.

1. افتح **[aistudio.google.com/apikey](https://aistudio.google.com/apikey)** وسجّل بحساب Google ثم اضغط **Create API key** وانسخ المفتاح.
2. في مستودعك على GitHub افتح: **Settings → Secrets and variables → Actions**.
3. اضغط **New repository secret**:
   - **Name:** `GEMINI_API_KEY`
   - **Secret:** الصق المفتاح الذي نسخته، ثم اضغط **Add secret**.
4. *(اختياري)* يمكنك إضافة مفتاح مجاني من [console.groq.com/keys](https://console.groq.com/keys) باسم `GROQ_API_KEY` كبديل احتياطي عند الحاجة.

### 4. تفعيل GitHub Actions وإنشاء رمز التطبيق
1. افتح تبويب **Actions** في المستودع وفعّل سير العمل إذا طُلب منك.
2. افتح **[github.com/settings/personal-access-tokens/new](https://github.com/settings/personal-access-tokens/new)**:
   - **Repository access:** اختر `readersmix-reels` فقط.
   - **Repository permissions:** فعّل صلاحيتين فقط (**لا تحتاج أي صلاحية إضافية للذكاء الاصطناعي**):
     - **Actions:** `Read and write`
     - **Contents:** `Read-only`
     - **Metadata:** `Read-only` (يُفعَّل تلقائيًا)
3. اضغط **Generate token** وانسخ الرمز (يبدأ بـ `github_pat_`).

### 5. ربط التطبيق والبدء
1. افتح تطبيق **Readers Mix Reels (v1.1.0)** على هاتفك ← تبويب **الإعدادات**.
2. أدخل اسم المستخدم واسم المستودع والرمز واضغط **حفظ واختبار الاتصال**.
3. من تبويب **ريلز جديد**، اكتب **عنوان الموضوع فقط** واضغط **اصنع الريلز تلقائيًا**!

### 6. الصوت المستنسخ (صوتي)
لاختيار صوت صاحب القناة المستنسخ:
1. أضف سرّين في **Settings → Secrets and variables → Actions → New repository secret** (لا ترفع ملف الصوت ولا قيم base64 إلى المستودع العام):
   - **`VOICE_REF_B64`**: عيّنة الصوت بترميز base64.
   - **`VOICE_REF_TEXT`**: النص الحرفي المنطوق في تلك العيّنة.
2. في التطبيق اختر **صوتي (مستنسخ)** حتى يُرسل المحرك القيمة `clone`.
3. أو من **Actions → Render Readers Mix Reel → Run workflow** اكتب في خانة `voice` القيمة `clone`.
4. إذا تعذّر ديمو الاستنساخ يرجع المحرك تلقائيًا لصوت `ar-SA-HamedNeural` حتى لا يفشل الفيديو.
5. أسلوب الصوت المستنسخ الافتراضي هو `excited` (متحمس). يمكن تغييره في ملف الإعداد عبر `"voice_style": "excited"` أو `"calm"` أو `"neutral"`، أو عبر `"style"` داخل كائن `voice_tts`.

تفاصيل الدمج في [`docs/VOICE_CLONE.md`](docs/VOICE_CLONE.md).

---

## التشغيل اليدوي من المتصفح (اختياري)
من تبويب **Actions → Render Readers Mix Reel → Run workflow**:
- اختر `mode = topic` واكتب `topic` (عنوان الموضوع بالعربية) ليكتب المحرك السيناريو ويصنع الفيديو تلقائيًا.
- أو اختر `mode = config` لتشغيل ملف إعداد JSON جاهز (مثل `configs/pro-habits.json`).
- خانة `voice` تقبل معرّف Edge-TTS (مثل `ar-SA-HamedNeural`) أو `clone` للصوت المستنسخ بعد إضافة السرّين أعلاه.
