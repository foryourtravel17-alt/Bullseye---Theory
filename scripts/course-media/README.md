# Bullseye Theory — zero-cost course media draft pipeline

This pipeline produces a first-pass, reviewable video and subtitle draft for each of Lessons 1–11.

## What it does
- Reads the existing lesson HTML pages as the source of truth.
- Creates branded 1920×1080 educational text slides.
- Generates a temporary synthetic English narration locally with eSpeak NG.
- Produces one H.264/AAC MP4, one SRT caption file, and one combined MP3 narration master per lesson.
- Verifies that each MP4 is non-empty and has a readable duration.
- Writes a manifest recording source, duration, codecs, narration master, duration-target status, and approval state.
- Uploads the output folder as a GitHub Actions artifact; no public website upload.

## Run
The GitHub Actions workflow runs on a push to this pipeline branch or via manual workflow dispatch. It installs only free Ubuntu packages and Python libraries. No API key, paid AI service, market feed, customer record, payment, or external storage is used.

For local use:
`python3 -m pip install pillow pypdf python-pptx
sudo apt-get install ffmpeg espeak-ng
python3 scripts/course-media/render_lessons.py`

## Important quality status
These are **technical drafts, not final course videos**. eSpeak NG is a robotic placeholder voice; visuals are source-derived static text slides, not the premium animated chart lessons originally envisioned. The subtitles are generated from the exact narration text and require human timing/readability review. The manifest explicitly keeps every lesson unapproved.

Before student release, separately approve:
1. Narration voice and pronunciation.
2. Accuracy against the full lesson PDF/PPTX and quiz.
3. Chart/animation quality and all illustrative examples.
4. Captions, spelling, timing, and accessibility.
5. Audio mix and mobile playback on Android and Chromebook.

Do not publish these draft artifacts, add them to a public course page, or treat them as completed final lessons. A future pass can replace the draft voice and slide scenes with approved narration and custom chart animations without changing the build contract.


## Duration gate
The renderer now extracts all eligible source text instead of truncating to the first 36 text blocks. It reports each lesson as `PASS` only if the generated audio reaches the minimum duration target (12 minutes for Lessons 1–10; 2 minutes for Lesson 11); otherwise it reports `SHORT_DRAFT`. A short output remains a draft and must not be presented as a complete lesson.
