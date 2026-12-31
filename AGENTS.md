# AGENTS.md — Readers Mix Reels

## للمالك (Readers Mix) — بالعربية

هذا الملف هو دليل أي مساعد برمجي (مثل ChatGPT/Codex) يعمل على هذا المستودع. فيه شرح المحرك والتطبيق، وطريقة تشغيل الاختبارات وبناء التطبيق، والقواعد الثابتة التي لا يجوز كسرها: الشعار الرسمي، ألوان الهوية، عدم اختراع أرقام، صوت واحد لكل فيديو، عدم رفع أي صوت أو سر إلى المستودع العام، والحفاظ على طريقة تسليم الفيديو للتطبيق.

- طريقة العمل: أي تعديل يُفتح في Pull Request ولا يُدمج في `main` مباشرة، ولا يُدمج إلا بعد نجاح الاختبارات ومراجعتك.
- التطبيق موجود في مجلد `android/`. بعد دمجه في `main` يبنيه GitHub ويوقّعه تلقائيًا ويضع ملف APK الجديد في `app/ReadersMix-Reels.apk`، بشرط إضافة أسرار التوقيع الأربعة أولًا.
- إذا طلب منك المساعد تغيير قاعدة من القواعد أدناه، فلا توافق قبل أن تتأكد بنفسك.

---

## 1. What this repository is

`serhem61/readersmix-reels` is a **public** repository with two products:

1. **The reel engine** (Python + HTML/JS rendered by Playwright/Chromium, run on GitHub Actions). It turns an Arabic topic into a vertical 1080x1920 MP4 reel with Arabic narration, then writes a publishing pack (title, caption, hashtags).
2. **The Android app** `Readers Mix Reels` (`android/`, Kotlin + Jetpack Compose, applicationId `com.readersmix.reels`). It sends jobs to the engine and downloads the results.

### Engine flow

```
Android app --(workflow_dispatch, user's GitHub token)--> .github/workflows/render.yml
  -> writer.py        writes the Arabic script + reel config JSON from the topic (Gemini free tier, Groq fallback)
  -> validate.py      validates the config
  -> engine.py        TTS -> timings -> renders templates in Chromium -> ffmpeg encode -> QC
       tts.py         voice selection and whole-video fallback chain (pro = Gemini TTS, clone = owner's cloned voice, edge = Edge-TTS)
       gemini_tts.py, clone_tts.py, voxcpm_*.py, voice.py
       director.py    v4 continuous-world storyboard: validates/normalizes the LLM storyboard, deterministic Arabic fallback
       scene_engine.py, styles.py   scene planning and visual style packs
       media.py       free CC0/CC-BY images; audio.py music/SFX/ducking/loudness; qc.py quality checks
  -> caption_pack.py  after the render, one Gemini call using caption_prompt.txt on the FINAL narration -> TITLE / CAPTION / HASHTAGS
  -> GitHub Release tagged job-{job_id}
```

Templates live in `templates/`: `pro.html` is the main template and loads the v4 continuous world (`v4_world.js`, `v4_world.css`, `v4_metaphors.js`). Others: `explainer.html`, `formats.html`, `physics.html`, `stick.html`, plus shared `brand.css`, `brand.js`, `anim_engine.js`, `motifs.js`. `lib/readersmix-logo.svg` is the official logo.

### How the app and engine connect

- The app calls `POST /repos/{owner}/{repo}/actions/workflows/render.yml/dispatches` with `job_id`, `mode`, `topic`, `voice`, `music`, `style`, etc.
- It authenticates with a GitHub fine-grained token that **the user types into the app's Settings screen**. The token is stored only on the device in EncryptedSharedPreferences. There is no unencrypted fallback: if encryption fails, the app resets the encrypted storage and master key once and retries; if that also fails, saving shows an error in Settings and the token is not saved. Any old plaintext `readersmix_fallback_prefs` file is migrated to encrypted storage (if possible) and deleted. The token needs Actions: Read and write, Contents: Read-only and Metadata: Read-only. No token or API key is embedded in the app.
- It polls the workflow run, then downloads the release `job-{job_id}` assets, and shows the publishing pack from `caption.txt` (TITLE / CAPTION / HASHTAGS) with copy buttons.
- Therefore the render workflow inputs and the release asset names are an API contract with installed apps (see rule 8).

### Repository layout for the app

- `android/` — app source + Gradle wrapper (Gradle 8.7, AGP 8.5.2, Kotlin 1.9.24, JDK 17, compileSdk 34).
- `app/ReadersMix-Reels.apk` — the latest signed APK, fixed filename so the download link stays stable: `https://github.com/serhem61/readersmix-reels/raw/main/app/ReadersMix-Reels.apk`.
- `app/VERSION`, `app/README.md` — updated automatically by the Android workflow.
- `.github/workflows/android.yml` — builds, tests, signs and publishes the app.
- `.github/workflows/tests.yml` — engine tests on every PR and push to main.

## 2. Running the engine tests

```bash
pip install -r requirements.txt
pip install "playwright>=1.45" && python -m playwright install --with-deps chromium   # browser tests
sudo apt-get install -y ffmpeg                                                        # audio/video tests
CI=true python3 -m unittest discover -s . -p 'test_*.py'
```

- `CI=true` makes sure tests that must run in CI (Playwright checks, official-logo silhouette IoU) are not skipped.
- Some tests skip themselves when ffmpeg or Chromium is missing. A green run with skipped tests is not a full pass; say which tests were skipped.
- The official logo test compares `lib/readersmix-logo.svg` against `tests/fixtures/readersmix-logo-official.png` and fails if the fixture is missing.

## 3. Building the Android app

```bash
cd android
./gradlew testDebugUnitTest          # JVM unit tests + Paparazzi screenshot tests
./gradlew assembleRelease            # unsigned (app-release-unsigned.apk) if no signing material is configured
```

Signed release build, either way:

- Environment variables (used by CI): `RMR_KEYSTORE_FILE`, `RMR_KEYSTORE_PASSWORD`, `RMR_KEY_ALIAS`, `RMR_KEY_PASSWORD`.
- Local fallback: `keystore.properties` at `android/keystore/keystore.properties` or `../keystore/keystore.properties` (keys `storeFile`, `storePassword`, `keyAlias`, `keyPassword`). Never commit it.

Verify a signed APK:

```bash
$ANDROID_HOME/build-tools/34.0.0/apksigner verify --verbose --print-certs app/build/outputs/apk/release/app-release.apk
# Signer certificate SHA-256 must be 47003ba3b26d8e0c22a2453807ffa823fa4c9b87367da6ae5faefb485725819c
```

CI behavior (`.github/workflows/android.yml`):

- Pull request touching `android/**` or `.github/workflows/android.yml`: unit tests + unsigned release build, APK uploaded as a workflow artifact. Nothing is committed. Checkout does not persist credentials.
- Push to `main` touching `android/**` or `.github/workflows/android.yml`, or manual run (`workflow_dispatch`) on `main` only: checks the 4 secrets (fails clearly if missing), runs unit tests, builds the signed release, verifies the signature and certificate fingerprint, and validates the version (`versionName` must be `X.Y.Z`, `versionCode` must be numeric). It then updates `app/ReadersMix-Reels.apk`, `app/VERSION` and `app/README.md`, commits them with a `[skip ci]` message using the workflow token explicitly, and creates/updates the GitHub Release `app-v<versionName>` with the APK attached.
- Do not commit APKs yourself; CI publishes them.

## 4. HARD RULES

1. **No secrets, audio or voice data in the repo.** The repository is public. Never commit audio files, voice samples, `VOICE_REF_B64` / `VOICE_REF_TEXT` data, API keys (Gemini, Groq), GitHub tokens, keystores (`*.jks`, `*.keystore`), `keystore.properties`, `local.properties` or `.env`. Secrets live only in GitHub Actions Secrets and are read from environment variables. Do not print secret values in logs, PR descriptions or comments.
2. **Official logo.** The only logo is `lib/readersmix-logo.svg`: flat `#62A939`, one center dot and two open concentric arcs. It must match `tests/fixtures/readersmix-logo-official.png`. Never redraw, recolor, restyle or add shine/effects to it.
3. **Brand palette.** Keep the colors in `templates/brand.css` unchanged:
   - `--brand-green: #7FE35A`, `--brand-green-mid: #5EC93B`, `--brand-green-dark: #4BB42A`
   - `--brand-bg-top: #15311B`, `--brand-bg-mid: #0B1A0E`, `--brand-bg-deep: #050805`
   - `--brand-chalk: #EAF3E6`, `--brand-ink: #07140A`, `--brand-neg: #AEB9AE`, `--brand-dim: #C9D6C9`
   - The logo green `#62A939` is reserved for the logo.
4. **No invented numbers.** Every number, unit, percentage or quantity shown on screen (headlines, labels, stats, counters) or written in the caption/hashtags must come from the final narration. Do not weaken the validation in `director.py` or `caption_pack.py`, and add regression tests when touching it.
5. **No mascot head.** Do not add a mascot or character head to the reels.
6. **One voice per video.** A reel uses exactly one narration voice for its whole length, never mixed. If the chosen voice fails, the whole video falls back to one other voice (see `tts.py`).
7. **Arabic RTL correctness.** Arabic text must render right-to-left with correct letter joining, punctuation and mixed Arabic/Latin/number ordering. Check rendered frames, not just code.
8. **Android release contract.** Keep `.github/workflows/render.yml` inputs and the release format compatible with installed apps: release tag `job-{job_id}` containing the `.mp4`, `caption.txt`, `script.txt`, `config.json`, `meta.json`, `result.json` and `publish.json`. Only add fields; never remove or rename existing ones.
9. **Caption format.** `caption.txt` uses the owner's format from `caption_prompt.txt`: `TITLE:`, `CAPTION:`, `HASHTAGS:` (7-10 hashtags, always including `#ReadersMix`). Do not edit `caption_prompt.txt` without the owner's explicit request.
10. **Free tier only.** No paid services, paid APIs or paid plans. Gemini is used on its free tier.
11. **App versioning and signing.** Any change to the app must bump both `versionCode` (integer, +1) and `versionName` in `android/app/build.gradle.kts`. Keep `applicationId = "com.readersmix.reels"` and the same signing key/certificate, otherwise users cannot install the update over the old app. Keep the GitHub token user-entered and stored only in encrypted storage; never embed credentials in the app.
12. **Workflow.** Work on a branch and open a Pull Request. Never push directly to `main` and never merge your own PR. CI (`Tests`, and `Android app` when `android/**` or `.github/workflows/android.yml` changed) must be green. Describe what changed and how it was verified.

## 5. Pull request checklist

- [ ] Engine tests pass: `CI=true python3 -m unittest discover -s . -p 'test_*.py'`, with Playwright/Chromium and ffmpeg installed.
- [ ] If `android/**` changed: `./gradlew testDebugUnitTest assembleRelease` passes, and versionCode/versionName are bumped.
- [ ] No secrets, audio or voice data added (check `git diff --stat` for binary/audio files).
- [ ] Logo, palette, release contract and caption format unchanged unless the owner asked.
- [ ] PR opened against `main`, not merged.
