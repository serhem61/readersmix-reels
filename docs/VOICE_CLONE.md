# دمج صوت Readers Mix المستنسخ مع محرك الريلز

## الملفات
- `voxcpm_say.py` — عميل ديمو OpenBMB VoxCPM2 (مكتبة بايثون القياسية فقط، مقفول على openbmb-voxcpm-demo.hf.space، تقسيم يفهم ؟ ؛ ، ۔).
- `clone_tts.py` — بديل جاهز لـ `tts.synthesize_scenes` بنفس شكل المخرجات (voice_path, scenes, captions, total_dur).
- `test_clone_tts.py` — اختبار بدون إنترنت وبدون صوت حقيقي.

عيّنة الصوت ونصّها **لا تُرفعان للمستودع أبدًا** (المستودع عام). القيمتان تعيشان فقط في GitHub Secrets:
- `VOICE_REF_B64`
- `VOICE_REF_TEXT`

## كيف تختار الصوت المستنسخ
1. في التطبيق أو في تشغيل الـ workflow يدويًا، اختر الصوت `clone` (التسمية في الواجهة: **صوتي (مستنسخ)**).
2. يمكن أيضًا وضع `"voice_tts": "clone"` أو `"voice_tts": {"voice": "clone"}` داخل ملف الإعداد.
3. في وضع `topic` يكتب `writer.py` القيمة `"voice_tts": "clone"` عندما يكون خيار الصوت `clone`.
4. في وضع `config` إذا كان input `voice` يساوي `clone` يضبط المسار الكونفيج على `"voice_tts": "clone"`.

## أسلوب الصوت `voice_style`
عند اختيار الصوت المستنسخ يمكن تحديد الأسلوب في ملف الإعداد:
- `"voice_style": "excited"` — الافتراضي. أداء حماسي وسريع مناسب للريلز (Controllable Cloning + تعليمة إنجليزية + تشكيل ترقيم خفيف + معالجة ffmpeg).
- `"voice_style": "calm"` — أهدأ وأدفأ وأبطأ.
- `"voice_style": "neutral"` — السلوك الأصلي: Ultimate Cloning مع نص العيّنة، بلا تعليمة وبلا معالجة لاحقة.

يمكن أيضًا وضع `"style"` داخل كائن `voice_tts` مثل `{"voice": "clone", "style": "calm"}`.  
`"voice_control"` يستبدل نص التعليمة، و`"voice_cfg"` يضبط قيمة CFG بين 1 و 3.

إذا لم يتوفر فلتر `rubberband` في ffmpeg على runner، ترجع المعالجة إلى `atempo` مع `asetrate`/`aresample` أو تتخطى رفع الطبقة بدل إفشال الفيديو.

## GitHub Secrets
من الهاتف أو المتصفح:
1. افتح المستودع → **Settings → Secrets and variables → Actions**.
2. **New repository secret**:
   - Name: `VOICE_REF_B64` — الصق محتوى ملف العيّنة بترميز base64 (بدون رفع الملف نفسه).
   - Name: `VOICE_REF_TEXT` — الصق النص الحرفي المنطوق في العيّنة.
3. خطوة الرندر في `.github/workflows/render.yml` تمرّر السرّين كمتغيرات بيئة، ولا تطبع قيمتهما في اللوج.

## الرجوع الاحتياطي
إذا فشل ديمو OpenBMB (خطأ، مهلة، 503، طابور ممتلئ) أو كانت الأسرار ناقصة/فارغة، يرجع المحرك لصوت edge-tts الافتراضي `ar-SA-HamedNeural` ويكمل الفيديو، مع سطر تحذير عربي/إنجليزي في اللوج. مهلة مسار الاستنساخ حوالي 7 دقائق حتى لا يعلق GitHub Actions.

## ملاحظات
- VoxCPM لا يعطي توقيت كلمات، فالكابشن موزّع بالتناسب مع طول الكلمات داخل مدة كل مشهد الفعلية.
- العيّنة والنص يُرفعان لديمو عام تابع لطرف ثالث (OpenBMB على Hugging Face). الديمو مجاني وقد يكون مزدحمًا.
